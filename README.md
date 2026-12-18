# ARI3217-AI Enterprise Architectures and Transformation

## The pipeline

One command runs every check, in order, and stops at the first failure: `make ci`. Copy `env.example` to `.env`
first; with no data folder, the pinned Kaggle version is downloaded and checked against its SHA-256.

| Target | What it does | Fails when |
|---|---|---|
| `make install` | Installs the pinned requirements and the package with its dev tools | A package cannot be installed |
| `make lint` | ruff checks `src` and `tests` against a pinned rule set | A rule is broken |
| `make test` | pytest runs every test, including the property-based tests in `tests/test_ranges.py` | Any test fails |
| `make validate` | Checks the four raw tables and the frozen holdout against their schemas, the holdout's split, and the knowledge graph against its SHACL shapes | A row, column, split or shape is invalid |
| `make gate` | Scores the full pipeline on the frozen holdout (`golden/holdout.csv`) and compares `gate_metric` with `gate_threshold` | Exit 1: below the threshold; exit 2: the holdout or the raw data changed; exit 3: the holdout is missing |
| `make build` | Builds `regulation-copilot:<version>` and `regulation-copilot:<version>-<commit>`, the version read from `pyproject.toml` | The image does not build |
| `make up` | Starts the services with that version | compose fails |
| `make version` | Prints the version | |
| `make ci` | lint, test, validate, gate, build | Any of them fails |

`make gate GATE_SPLIT=random` scores a random sample of every lookup instead, for comparison with the frozen holdout.
The holdout, the metric and the threshold are recorded in [ADR 0007](docs/decisions/0007-holdout-and-gate-metric.md).

## Continuous integration

`.github/workflows/ci.yml` runs `make ci` on every push and pull request, on a fresh GitHub machine that has only
the repository: it installs the pinned requirements, copies `env.example` to `.env`, and downloads the pinned dataset.
The `main` branch requires the `ci` check to pass before a pull request can be merged.

On a push to `main`, and only if every check passed, the image that was just built and checked is published to
`ghcr.io/alexanderbusuttilcazac/regulation-copilot`, tagged with the version and with `<version>-<commit>`.

To release a new version, change `version` in `pyproject.toml` and push to `main`: the image tag and the
`MODEL_VERSION` that `/ask` logs with every answer follow it.
