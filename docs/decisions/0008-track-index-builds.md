# 0008 · Track every index-and-graph build; a registered version carries its corpus

- **Status:** Accepted. Extends the list of differences from the notebook in ADR 0003. Amended 18 Dec 2026 (commit
  `0f2bfab`): runs also record the random split and the BM25 baseline.
- **Date:** 18 Dec 2026
- **Decided by:** project owner

## Context

Session 06 records every training run in MLflow (parameters, metrics, git commit, data and holdout fingerprints),
registers only runs that pass the gate, and serves the version that carries the `champion` alias. The given model
is never trained: BM25 and the knowledge graph are built from the corpus. The notebook's spine names the unit to
track: "MLflow runs per index-and-graph build … index-plus-graph bundle with champion / challenger aliases".

## Decision

- **A run is one build** (`reg-train`): load and check the raw files, build the index and graph, check SHACL, and
  score the build on the frozen holdout with the gate's metric. A run changes inputs only, never the model:
  - `--kaggle-version`: a dataset version listed in `config.yaml` (2, pinned; 3, the 11 Nov 2026 refresh);
  - `--index`: the notebook's own switch, `hd` (heading + text) or `body` (text only, Trap 3's honest variant).
- **Recorded:** parameters (seed, dataset version, snapshot, index, k, holdout start, split sizes, provisions, acts,
  triples), metrics (recall@1, recall@5 and MRR of the pipeline and of plain BM25 on the same index, on the holdout
  and on the random split; a bootstrap interval for each pipeline metric on the holdout; build seconds), tags (git
  commit, uncommitted changes, SHA-256 of each raw file and of the holdout, SHACL result, gate metric, threshold,
  result).
- **The logged model** is an MLflow `pyfunc` (`reg_copilot.bundle.Copilot`) that carries the four raw files it was
  built from (1.8 MB) and the settings that rebuild it. Loading it points the package at those files.
- **Registered** under `reg_copilot` only if the gate passed and the code was committed (`reg-registry register`).

## Options considered

| Option | Why it lost |
|---|---|
| Log only the fingerprints (a recipe), and fetch the data from Kaggle when serving | The API would depend on Kaggle at start-up, and a deleted dataset version could not be served again |
| Pickle the built BM25 index and graph | Large, and tied to the library versions that pickled it; rebuilding from 1.8 MB takes about 2 s |
| Vary the retriever stage between runs (the notebook's ladder) | Every stage below the full pipeline fails the gate (recall@5 0.939 at best), so there would be no second version to roll back to |

## Further differences from the notebook (extends ADR 0003)

| Difference | Why | Effect on the notebook's numbers |
|---|---|---|
| `get_raw` uses a local copy only if its SHA-256 is the pinned one, otherwise fetches the pinned version | A run on version 3 must not read version 2's local files | None |
| The corpus cache is named by the provisions file's fingerprint | Two dataset versions never share a cache | None |
| `use_version()`, `use_raw_dir()` in `data.py` | Switch dataset version for one run; read a registered version's files | None |
| Notebook `lambda` assignments rewritten as `def`, one line with two statements split (Session 05 lint) | ruff rules E731 and E702 | None: same logic; every reproduction test passes |

## Consequences

- Version 3 differs from version 2 only in `eu_acts.parquet` (`retrieved_date`): its runs have a new data
  fingerprint and, so far, identical scores. That is what a refresh with no change in the law should look like.
- MLflow warns that a `pyfunc` saved from a Python object is pickled. The class is pickled by reference to the
  installed package, so the registry is only as trustworthy as whoever can write to it (Session 06, Section 6).
