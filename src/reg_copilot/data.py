import hashlib
import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

import pandas as pd
from reg_copilot.config import config

logger = logging.getLogger(__name__)

# Data lives outside the code: DATA_PATH comes from the environment (.env locally, ENV/compose in a container); "data" only if unset.
DATA_DIR = Path(os.environ.get("DATA_PATH", "data"))
RAW = DATA_DIR / "raw" / "ai_regulation"     # raw Kaggle files; checked first by get_raw
PROCESSED = DATA_DIR / "processed"           # cleaned corpus cache written by load_corpus

# Fingerprint of a file: any change to its bytes changes the hash.
def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Finds a raw data file: the copy in RAW if it is the pinned version, otherwise the pinned Kaggle version.
# Either way it refuses the file if its SHA-256 differs from the one recorded in config.yaml.
def get_raw(filename: str) -> Path:
    expected = config["data_sha256"][filename]
    local = RAW / filename
    if local.exists() and _sha256(local) == expected:
        logger.debug("Using local file %s", local)
        return local

    if local.exists():
        logger.warning("%s is not version %s of the dataset, fetching that version from Kaggle", local, config["kaggle_version"])
    else:
        logger.warning("%s not found in %s, fetching version %s from Kaggle", filename, RAW, config["kaggle_version"])
    import kagglehub
    path = Path(kagglehub.dataset_download(f"{config['kaggle_handle']}/versions/{config['kaggle_version']}", path=filename))
    actual = _sha256(path)
    if actual != expected:
        raise ValueError(f"{path} does not match the SHA-256 recorded in config.yaml (expected {expected[:12]}..., got {actual[:12]}...): the dataset has changed")
    return path


# S6. Switches to a later dataset version listed under `refreshes` in config.yaml: its version, retrieval date and
#   fingerprints replace the pinned ones. Call it before anything is loaded (every table is cached once).
def use_version(version: int):
    if version == config["kaggle_version"]:
        return
    refresh = config["refreshes"][version]
    config.update(kaggle_version=version, snapshot=refresh["snapshot"], data_sha256=refresh["data_sha256"])
    logger.info("Using dataset version %s (snapshot %s)", version, refresh["snapshot"])


# S6. Reads the raw files from another folder: the copy a registered model version carries.
def use_raw_dir(path):
    global RAW
    RAW = Path(path)


# EU provisions with their act's metadata, cleaned once and cached as parquet (the US tables
#   are not used here). Additionally creates the `processed` folder only when needed. The cache is named
#   by the raw file's fingerprint, so another dataset version never reads a stale cache.
def load_corpus() -> pd.DataFrame:
    cache = PROCESSED / f"09_eu_provisions_{config['data_sha256']['eu_provisions.parquet'][:12]}.parquet"
    if cache.exists():
        logger.info("Loaded the corpus from the cache %s", cache)
        return pd.read_parquet(cache)
    
    prov = pd.read_parquet(get_raw("eu_provisions.parquet"))
    for c in ["heading", "chapter", "chapter_title", "section", "section_title", "consolidated_celex"]:
        prov[c] = prov[c].fillna("").astype(str)
    prov["heading"] = prov.heading.str.strip(" `'’")  # stray quote marks from the HTML extraction ("Subject matter`")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    prov.to_parquet(cache)
    logger.info("Built the corpus from the raw data and cached it to %s", cache)
    return prov


class Tables(NamedTuple):
    prov: pd.DataFrame       # one row per provision, with the derived columns "act" and "binding"
    acts: pd.DataFrame
    dates: pd.DataFrame
    amend: pd.DataFrame
    short: pd.Series         # celex -> short title


# Loads every table once. Later calls (from any module) return the same object, so treat the 
#   tables as read-only.
@lru_cache(maxsize=None)
def load_tables() -> Tables:
    prov = load_corpus()
    acts = pd.read_parquet(get_raw("eu_acts.parquet"))
    dates = pd.read_parquet(get_raw("eu_act_dates.parquet"))
    amend = pd.read_parquet(get_raw("eu_amendments.parquet"))
    short = acts.set_index("celex").short_title
    prov["act"] = prov.celex.map(short)
    prov["binding"] = prov.provision_type.isin(["article", "annex"])   # recitals explain; only articles and annexes bind

    return Tables(prov, acts, dates, amend, short)
