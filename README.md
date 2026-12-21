# ARI3217-AI Enterprise Architectures and Transformation

Task 09, a regulatory obligations copilot: which article of an EU digital act applies, from when, as of which date.
**Not legal advice.** It finds provisions and their dates; a person checks the cited text before acting.

## Data

- **Dataset:** sadiqguru, [*EU AI Act, related EU digital acts and US Federal Register AI
  documents*](https://www.kaggle.com/datasets/sadiqguru/ai-regulation-eu-us) (Kaggle), licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The EU texts are reusable under Commission Decision
  2011/833/EU.
- **Snapshot:** Kaggle version 2, retrieved 13 Oct 2026, by default (`kaggle_version` and `snapshot` in
  `config/config.yaml`). The champion, version 4, is built from version 3, the 11 Nov 2026 refresh.
- The raw files are downloaded at run time and not committed; `golden/holdout.csv` is derived from them.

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
`APP_VERSION` that `/ready` reports follow it. The model's version is separate: it comes from the registry.

## Tracking and the registry (MLflow)

MLflow runs as one more compose service, with its records in a second Postgres database (`mlflow`) and its files in
a volume. Open it at http://localhost:5000. Prometheus and Grafana start only with `--profile monitoring`.

```
docker compose up -d db mlflow                  # on a database volume created before Session 06, first run once:
                                                #   docker compose exec db createdb -U copilot mlflow
docker compose --profile monitoring up -d       # everything
```

A run is one build of the index and the knowledge graph, scored on the frozen holdout (the forward split) and on
the random split, with plain BM25 as the baseline on both, and recorded with its parameters, metrics (and a 95 %
bootstrap interval for each on the holdout), git commit and the SHA-256 of every raw file and of the holdout
([ADR 0008](docs/decisions/0008-track-index-builds.md)):

```
reg-train                          # dataset version 2, heading + text index (config.yaml)
reg-train --index body             # the text-only index (Trap 3)
reg-train --kaggle-version 3       # the 11 Nov 2026 refresh
```

`make register` builds, records and registers that same run as a new version of `reg_copilot`, on two conditions:
it passed the gate, and its code was committed. A failed run stays on record but is never registered.

```
reg-registry show                  # versions, their gate metric, dataset version, index and aliases
reg-registry alias champion 2      # point the champion alias at version 2
reg-registry card 4 docs/model_card.md
```

## Serving the champion, and rolling back

The API serves whichever registered version the `champion` alias names. When it starts it resolves the alias to a
version number and loads that version, with the raw files the version carries, so it needs neither Kaggle nor the
data folder. It loads in the background, so the container is alive at once:

```
curl localhost:8888/health     # 200 as soon as the process runs (liveness)
curl localhost:8888/ready      # 503 until a model is loaded, then {"model_version": "reg_copilot/2", "app_version": "0.8.0"}
```

`/ask` answers 503 until then, and keeps retrying every 5 s if MLflow is down. Every answer returns, and stores in
`predictions`, the registry version that gave it (`reg_copilot/2`), not the code's version.

Rollback is an alias move and a restart; no image is rebuilt. Who may move the alias is in
[ADR 0009](docs/decisions/0009-serve-the-champion.md), and the steps are in the [model card](docs/model_card.md):

```
make champion V=1              # champion -> version 1, restart the API; /ready now says reg_copilot/1
make champion V=2              # and back
```

`MODEL_URI=local` serves the pinned dataset without the registry, for working offline; the tests and the notebook
call `serve("local")` directly.

## Monitoring

`make monitor` computes the monitoring plan's numbers, saves [the figure](docs/figures/drift.png) and records both as
one run in the `reg_copilot_monitoring` experiment. It replays the notebook's Section 7 month by month, August 2024
to December 2028: an index built before the Digital Omnibus and never refreshed answers "does it apply yet?" for
every binding AI Act provision and tier.

- Drift statistic: PSI of that index's own yes/no answer mix, against the month before. It needs no labels.
- Metric: the share of those answers that agree with the law in force on the date.
- Re-index signal: acts amended after the date of the text the dataset holds (the graph's competency question 4).

The alert threshold and the re-index trigger are in [ADR 0010](docs/decisions/0010-monitoring-and-re-index-trigger.md).
