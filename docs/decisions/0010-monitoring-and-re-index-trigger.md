# 0010 · Monitoring: the drift statistic, the alert threshold and the re-index trigger

- **Status:** Accepted
- **Date:** 18 Dec 2026
- **Decided by:** project owner (model owner)

## Context

The model never changes; the law does (notebook, Section 7). The Digital Omnibus applied on 27 Jul 2026 and moved the
dates of 36 % of the AI Act's provision-and-tier answers. `reg-monitor` replays that month by month, Aug 2024 to
Dec 2028 (53 months). It takes an index built before the Omnibus and never refreshed, which gives 148 "does it apply
yet?" answers, one for each binding provision and tier. All numbers below are from MLflow run `fa4e89fc`
(experiment `reg_copilot_monitoring`, commit `0f2bfab`) and [the figure](../figures/drift.png).

| Month | Text in force | PSI of the answer mix | 'applies yet?' accuracy | Why |
|---|---|---|---|---|
| Mar 2025 | as published | 0.082 | 1.000 | Chapters I and II apply (2 Feb 2025), as planned |
| Sep 2025 | as published | **0.380** | 1.000 | GPAI and governance apply (2 Aug 2025), as planned |
| Aug 2026 | consolidated | 0.000 | 0.939 | the Omnibus applies (27 Jul 2026) |
| Sep 2026 | consolidated | **1.850** | 0.851 | the 2024 plan's date for Annex III high-risk (2 Aug 2026) passes; the law moved it to 2 Dec 2027 |
| Sep 2027 | consolidated | **0.586** | 0.703 | the 2024 plan's date for Annex I high-risk (2 Aug 2027) passes; the law moved it to 2 Aug 2028 |
| Jan 2028 | consolidated | 0.000 | 0.851 | Annex III high-risk applies (2 Dec 2027) |
| Sep 2028 | consolidated | 0.000 | 1.000 | Annex I high-risk applies (2 Aug 2028) |

All other months: PSI 0.000, accuracy unchanged. From Aug 2026 the stale index gives the wrong "from when?" date for
36 % of answers (accuracy 0.642), and it lacks the 7 provisions the Omnibus inserted.

## Decision

- **Drift statistic:** PSI of the served yes/no answer mix, each month against the month before, with half an answer
  added to each bin. It needs no labels, so production can compute it.
- **Alert threshold: PSI ≥ 0.25**, as a review alert, not a page. The owner checks within a working day whether an
  application date in the text the index holds explains the shift. Any threshold above 0.082 and up to 0.380 fires
  the same three months, so the usual 0.25 is kept.
- **Re-index trigger** (this task's retraining trigger). Any one of these starts a re-index: a build on the latest
  data (`make register`, which must pass the gate), registered as the new challenger:
  - the graph's stale-text check (competency question 4, `reg_copilot.monitoring.stale_texts`) returns an act that was
    amended after the date of the text the dataset holds. On the snapshot date it returns the Cyber Resilience Act:
    the text held is from 10 Dec 2024 and the amendment (`32025R0327`) was published on 5 Mar 2025;
  - a dataset refresh changes `eu_amendments.parquet` or `eu_act_dates.parquet` (their SHA-256 in `config.yaml`);
  - **answer churn above 0**: a build on the latest data changes any "from when?" or "applies yet?" answer of the
    champion. One changed date is one wrong answer to the compliance lead, and the Omnibus changed 36 % of them.
- **Promotion** after a re-index follows ADR 0009: the owner reviews the changed answers, then moves the champion.

## Options considered

| Option | Why it lost |
|---|---|
| PSI against the first month (Aug 2024), as first planned | No provision applies in Aug 2024, so the reference share of "yes" is 0. PSI then climbs to 11.4, a value set by the smoothing constant, not by the data |
| PSI of the true labels (the law in force), not of the served answers | Needs labels, and with labels the accuracy can be measured directly. It is also 0.000 in Sep to Dec 2027, the worst months (accuracy 0.703), and fires in Sep 2028 as accuracy recovers |
| Re-index when PSI crosses the threshold | The worst possible trigger here. The stale index's answers move only on its own plan's dates, so PSI was 0.000 in Aug 2026 when accuracy first fell. Its alerts in Sep 2026 and Sep 2027 line up with accuracy drops only because those plan dates are the ones the Omnibus moved. In Sep 2025 it fired with accuracy at 1.000 |
| Re-index on a fixed schedule (each Kaggle refresh) | Re-indexes when nothing changed (version 3 changes only a retrieval date) and still waits for the refresh after a change. Each refresh is checked by the triggers instead |

## Consequences

- The input-side drift statistic cannot see a change in the law: by construction it measures what the stale index
  already believes. The signals that see it come from the graph and from comparing builds, not from the inputs.
- The Cyber Resilience Act alert stands today. Re-indexing cannot clear it until the dataset carries the amended text,
  so CRA answers come from a text that may no longer be the law; the model card says so.
- The backtest uses the AI Act only, since it is the one act with two texts in the dataset. Its 148 answers are one
  population, so the PSI's two bins move in steps, not gradually.
