# S5. The quality gate.
#   Exit codes of reg-gate: 0 pass, 1 below the threshold, 2 the frozen holdout or the raw data has
#   changed, 3 the holdout file is missing.
#   Run as `reg-gate` (frozen holdout) or `reg-gate --split random` (the random split, for comparison).

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import reg_copilot.logger  # noqa: F401  side effect: configures logging
from reg_copilot.config import config
from reg_copilot.holdout import load_holdout, random_split, sha256
from reg_copilot.retrieval import RETRIEVERS, get_index

logger = logging.getLogger(__name__)

PIPELINE = "… + as-of version (graph filter)"   # the full pipeline: what /ask serves
BASELINE = "BM25"                               # plain BM25: the notebook's first retriever, no filters
METRICS = ["recall@1", f"recall@{config['k']}", "MRR"]


# One row per question, with the same definitions as evaluation.score, so the bootstrap can
#   resample questions.
def per_question(fn, questions, k=config["k"]) -> pd.DataFrame:
    ix = get_index()
    rows = []
    for g in questions.itertuples():
        hits = [ix.pid[i] in g.relevant for i in fn(g.question)[:k]]
        rows.append({"recall@1":      hits[0],
                     f"recall@{k}":   any(hits),
                     "MRR":           next((1 / (j + 1) for j, h in enumerate(hits) if h), 0.0)})
    return pd.DataFrame(rows).astype(float)


# A 95 % bootstrap interval for one metric: how far the score could move on another sample of
#   this many questions.
def interval(values, seed=config["seed"], rounds=config["bootstrap_rounds"]):
    values = np.asarray(values)
    rng = np.random.default_rng(seed)
    means = [values[rng.integers(0, len(values), len(values))].mean() for _ in range(rounds)]
    return np.percentile(means, [2.5, 97.5])


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score the copilot and apply the quality gate.")
    parser.add_argument("--split", choices=["holdout", "random"], default="holdout")
    parser.add_argument("--holdout", default=config["holdout_path"], help="the frozen holdout file")
    args = parser.parse_args(argv)

    # 0. A missing file is neither a weak model nor a moved goalpost: say so, with a code of its own.
    if not Path(args.holdout).exists():
        logger.error("Cannot run the gate: %s not found", args.holdout)
        return 3

    # 1. The goalposts: refuse to run if the frozen holdout or the raw data has changed.
    expected, actual = config["holdout_sha256"], sha256(args.holdout)
    if actual != expected:
        logger.error("Holdout fingerprint changed: expected %s, found %s", str(expected)[:12], actual[:12])
        return 2
    try:
        get_index()
    except ValueError as err:       # get_raw refuses a raw file whose SHA-256 differs from config.yaml
        logger.error("%s", err)
        return 2

    # 2. The questions: the frozen holdout, or a random sample of every lookup.
    if args.split == "holdout":
        questions = load_holdout(args.holdout)
        label = f"frozen holdout, acts published from {config['holdout_start']} ({len(questions)} questions)"
    else:
        questions = random_split()
        label = f"random sample of every lookup ({len(questions)} questions)"

    # 3. Score the full pipeline and the baseline on the same questions.
    model = per_question(RETRIEVERS[PIPELINE], questions)
    base = per_question(RETRIEVERS[BASELINE], questions)
    name, threshold = config["gate_metric"], config["gate_threshold"]
    low, high = interval(model[name])

    print(f"Scored on the {label}")
    print(f"  {'':10} {'pipeline':>9} {'baseline':>9}")
    for metric in METRICS:
        print(f"  {metric:10} {model[metric].mean():9.3f} {base[metric].mean():9.3f}")
    print(f"  interval   {low:.3f} to {high:.3f}   95 % bootstrap interval for {name}")

    # 4. The gate.
    value = model[name].mean()
    if value < threshold:
        print(f"GATE FAIL: {name} {value:.3f} is below {threshold:.2f}")
        return 1
    print(f"GATE PASS: {name} {value:.3f} meets {threshold:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
