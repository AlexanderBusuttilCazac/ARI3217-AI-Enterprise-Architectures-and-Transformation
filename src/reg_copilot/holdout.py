# S5

import hashlib
import logging
import sys
from pathlib import Path

import pandas as pd

import reg_copilot.logger  # noqa: F401  side effect: configures logging
from reg_copilot.config import config
from reg_copilot.data import load_tables
from reg_copilot.evaluation import golden_set

logger = logging.getLogger(__name__)

LOOKUPS = ["article lookup", "boilerplate lookup"]
COLUMNS = ["question", "family", "celex", "answer", "relevant"]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# The golden lookups (article and boilerplate), each with its act's publication date. The as-of
#   questions are left out: the graph answers them by construction, so a gate on them cannot fail.
def lookups() -> pd.DataFrame:
    published = load_tables().acts.set_index("celex").oj_publication_date
    gold = golden_set()
    return gold[gold.family.isin(LOOKUPS)].assign(published=lambda d: d.celex.map(published))


# The later window: lookups on acts published on or after holdout_start (the card's forward cut).
def forward_split() -> pd.DataFrame:
    q = lookups()
    return q[q.published >= pd.Timestamp(config["holdout_start"])]


# A random sample of all lookups, old and new acts mixed, the same size as the holdout: the split
#   the gate is compared with (make gate GATE_SPLIT=random).
def random_split() -> pd.DataFrame:
    return lookups().sample(n=len(forward_split()), random_state=config["seed"])


# Holdout rows in the golden set's shape: "relevant" as a set of provision ids, not a ";"-joined string.
def as_sets(df) -> pd.DataFrame:
    return df.assign(relevant=df.relevant.str.split(";").map(set))


def load_holdout(path) -> pd.DataFrame:
    return as_sets(pd.read_csv(path, dtype=str, keep_default_na=False))


# Cuts the holdout once and prints its SHA-256 for config.yaml. Refuses to overwrite: a holdout is
#   never edited, only replaced on purpose, with a new fingerprint and an ADR.
def main():
    path = Path(config["holdout_path"])
    if path.exists():
        logger.error("%s exists: a frozen holdout is never rewritten", path)
        return 1
    df = forward_split()[COLUMNS].assign(relevant=lambda d: d.relevant.map(lambda s: ";".join(sorted(s))))
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")
    logger.info("Wrote %d questions on %d acts to %s", len(df), df.celex.nunique(), path)
    print(f"holdout_sha256: {sha256(path)}")


if __name__ == "__main__":
    sys.exit(main())
