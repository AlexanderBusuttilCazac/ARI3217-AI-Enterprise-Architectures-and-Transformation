# 0009 · Serve the champion from the registry; who may move it

- **Status:** Accepted. Supersedes ADR 0004 in part: the API no longer mounts the data folder.
- **Date:** 18 Dec 2026
- **Decided by:** project owner (model owner)

## Context

Until Session 06 the image held the code and the API read the pinned data from a mounted folder. Every answer was
stored with the package version, so a prediction could not be traced to a model build, and going back to an earlier
build meant rebuilding an image. Session 06 Stage 15 takes the model out of the image: the API loads the registered
version that the `champion` alias names, and a rollback is an alias move.

## Decision

- **Serving.** At start-up the API resolves `models:/reg_copilot@champion` to a version number and loads that version,
  with the raw files it carries (ADR 0008). It loads in the background:
  - `/health` answers 200 at once;
  - `/ready` and `/ask` answer 503 until a model is loaded, and the API retries every 5 s while MLflow is down.
- **Lineage.** Every answer returns and stores the registry version that gave it (`reg_copilot/4`). The code's version
  (`APP_VERSION`, from `pyproject.toml`) is reported apart, on `/ready`.
- **Aliases.** `champion` is what production serves. `challenger` is the version it replaced: the rollback target.
- **Who may move the champion:**
  - *promotion* (to a newer version): the project owner only. The version must be registered, so it passed the gate
    from committed code (`reg-registry register` refuses anything else). The owner must also have reviewed which
    date answers change against the current champion (ADR 0010). The reason goes in a tag `reason` on the version
    (its description holds the model card);
  - *rollback* (back to the challenger): the engineer on call, at once, without waiting for the owner, recording why
    in the same tag on the version rolled back from;
  - nothing moves it automatically.
- **Now:** champion is version 4 and challenger is version 3. Both score the same on the holdout (recall@5 0.988).
  Version 4 is champion because it is built on the newest data (Kaggle version 3, the 11 Nov 2026 refresh), not
  because it scores higher.

| Version | Run | Dataset | Index | recall@5 | Alias |
|---|---|---|---|---|---|
| 1 | `ca3aa9fc` (commit `f191757`) | 2 | heading + text | 0.988 | |
| 2 | `5e250603` (commit `f191757`) | 3 | heading + text | 0.988 | |
| 3 | `04726805` (commit `0f2bfab`) | 2 | heading + text | 0.988 | challenger |
| 4 | `ac6616ba` (commit `0f2bfab`) | 3 | heading + text | 0.988 | champion |

Versions 1 and 2 predate the runs that also record the random split and the baseline. They stay registered
(versions never change), but are no longer served.

## Options considered

| Option | Why it lost |
|---|---|
| Keep the model in the image, as in Sessions 03 to 05 | A rollback means rebuilding or finding an old tag, and an answer records only the code's version |
| Ask for a fixed version (`models:/reg_copilot/4`) | Every promotion and every rollback becomes a configuration change and a redeploy |
| Promote automatically when a version passes the gate | The gate scores lookups only. A new dataset can pass it and still change the dates the copilot gives (36 % of AI Act dates changed with the Omnibus), and a person must see those changes before they reach the compliance lead (ADR 0001) |
| Reload the champion without a restart | Not needed at this volume: the API is ready again 6 to 7 s after a restart (measured on 18 Dec 2026) |

## Consequences

- Rollback was tried on 18 Dec 2026: `make champion V=3`, then `V=4`. `/ready` and `/ask` reported `reg_copilot/3`,
  then `reg_copilot/4`, and the `predictions` table recorded rows 3247 to 3249 as versions 4, 3 and 4.
- With MLflow stopped, `/health` answered 200 and `/ready` and `/ask` answered 503. When MLflow came back, the API
  loaded the champion on its own, about 9 s later.
- A registered version carries the data and the settings, not the code: it is served by whatever code the image
  holds. A code change that alters answers is caught by the gate in CI, which scores the current code on the frozen
  holdout. MLflow's warning that the running `reg-copilot` differs from the one a version was logged with says exactly
  this.
- MLflow has no login here, so the rule on who may move the alias is a procedure, not an access control
  (Session 06, Section 6).
