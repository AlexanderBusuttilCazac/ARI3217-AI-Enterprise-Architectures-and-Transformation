# S6. Builds the index and the knowledge graph, scores the build on the frozen holdout (the forward split) and on
#   the random split, with plain BM25 as the baseline on both, and records the run in MLflow: parameters,
#   metrics, the git commit and the fingerprints of the data and the holdout. The model is given, so "training"
#   is the index-and-graph build; a run changes only its inputs (dataset version, index).

import argparse
import contextlib
import logging
import os
import subprocess
import tempfile
import time
from pathlib import Path

import mlflow
import pandas as pd

import reg_copilot.logger  # noqa: F401  side effect: configures logging
from reg_copilot.bundle import Copilot, write_build
from reg_copilot.config import config
from reg_copilot.data import load_tables, use_version
from reg_copilot.gate import METRICS, interval, per_question
from reg_copilot.graph import knowledge_graph, shacl_report
from reg_copilot.holdout import load_holdout, random_split, sha256
from reg_copilot.retrieval import get_index, retrieve

logger = logging.getLogger(__name__)

LAST_RUN = "models/last_run_id"


# MLflow metric names cannot hold "@": recall@5 on the holdout is logged as holdout_recall_at_5.
def metric_key(name, split="holdout"):
    return f"{split}_" + name.replace("@", "_at_")


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


# The commit the code came from, and whether tracked files differ from it. A run from a dirty tree cannot be
#   rebuilt from its commit, so it is recorded as such, and reg-registry refuses to register it.
def git_state():
    try:
        return git("rev-parse", "HEAD"), str(bool(git("status", "--porcelain", "--untracked-files=no"))).lower()
    except (OSError, subprocess.CalledProcessError):
        return "unknown", "unknown"     # outside a git repository, for example inside an image


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the copilot's index and graph and track the run in MLflow.")
    parser.add_argument("--kaggle-version", type=int, default=config["kaggle_version"], help="a version in config.yaml")
    parser.add_argument("--index", choices=["hd", "body"], default=config["index"])
    args = parser.parse_args(argv)
    use_version(args.kaggle_version)
    config["index"] = args.index

    # Where runs are recorded comes from the environment, never from the code (Session 02).
    #   MLFLOW_TRACKING_URI=none builds without tracking.
    uri = os.environ.get("MLFLOW_TRACKING_URI", config["mlflow"]["tracking_uri"])
    if uri.lower() == "none":
        logger.warning("Tracking is off: this run is not recorded")
        run_context = contextlib.nullcontext()
    else:
        mlflow.set_tracking_uri(uri)
        mlflow.set_experiment(config["mlflow"]["experiment"])
        run_context = mlflow.start_run()

    try:
        with run_context as run:
            start = time.perf_counter()
            tables = load_tables()
            get_index()
            graph = knowledge_graph()
            conforms, _ = shacl_report(graph)
            build_seconds = time.perf_counter() - start

            holdout_sha = sha256(config["holdout_path"])
            splits = {"holdout": load_holdout(config["holdout_path"]), "random": random_split()}
            # The full pipeline and plain BM25 on the same index, on both splits (the gate scores the holdout only).
            scored = {split: per_question(lambda q: retrieve(q, index=args.index), questions)
                      for split, questions in splits.items()}
            baseline = {split: per_question(lambda q: retrieve(q, act=False, binding=False, routing=False,
                                                               as_of=False, index=args.index), questions)
                        for split, questions in splits.items()}
            gate_value = scored["holdout"][config["gate_metric"]].mean()
            low, high = interval(scored["holdout"][config["gate_metric"]])
            passed = bool(conforms and holdout_sha == config["holdout_sha256"] and gate_value >= config["gate_threshold"])
            logger.info("%s %.3f on the holdout (%.3f to %.3f), gate %s", config["gate_metric"],
                        gate_value, low, high, "passed" if passed else "failed")
            if run is None:
                return 0

            mlflow.log_params({
                "seed":           config["seed"],
                "kaggle_version": config["kaggle_version"],
                "snapshot":       config["snapshot"],
                "index":          args.index,
                "k":              config["k"],
                "holdout_start":  config["holdout_start"],
                "holdout_size":   len(splits["holdout"]),
                "random_size":    len(splits["random"]),
                "provisions":     len(tables.prov),
                "acts":           len(tables.acts),
                "triples":        len(graph),
            })
            metrics = {"build_seconds": build_seconds}
            for split in splits:
                for name in METRICS:
                    metrics[metric_key(name, split)] = scored[split][name].mean()
                    metrics["baseline_" + metric_key(name, split)] = baseline[split][name].mean()
            for name in METRICS:    # 95 % bootstrap interval of each metric on the holdout
                metrics[metric_key(name) + "_low"], metrics[metric_key(name) + "_high"] = interval(scored["holdout"][name])
            mlflow.log_metrics(metrics)
            commit, dirty = git_state()
            mlflow.set_tags({
                "git_commit":     commit,
                "git_dirty":      dirty,
                **{f"data_sha256.{name}": value for name, value in config["data_sha256"].items()},
                "holdout_sha256": holdout_sha,
                "shacl_conforms": str(conforms).lower(),
                "gate_metric":    config["gate_metric"],
                "gate_threshold": config["gate_threshold"],
                "gate_passed":    str(passed).lower(),
            })
            with tempfile.TemporaryDirectory() as folder:
                write_build(folder, args.index)
                example = pd.DataFrame({"question": ["Which article of the AI Act deals with definitions?"],
                                        "as_of":    [str(config["snapshot"])]})
                signature = mlflow.models.infer_signature(example, [["32024R1689|consolidated|article|3"]])
                logged = mlflow.pyfunc.log_model(name="model", python_model=Copilot(), artifacts={"build": folder},
                                                 signature=signature)
            mlflow.set_tag("model_uri", logged.model_uri)
            Path(LAST_RUN).parent.mkdir(exist_ok=True)
            Path(LAST_RUN).write_text(run.info.run_id)    # so `reg-registry register` registers this run
            logger.info("Run %s recorded in MLflow", run.info.run_id)
            return 0
    except Exception:
        logger.exception("Training failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
