# Architecture decision records

One file per decision: the context, the decision, the options that lost and why, and what follows from it.
A decision is never edited away: a later ADR supersedes it and says so.

| ADR | Decision | Session | Status |
|---|---|---|---|
| [0001](0001-human-in-the-loop-online.md) | Human-in-the-loop decision support, served online | 01 | Accepted |
| [0002](0002-ai-act-classification.md) | AI Act position: transparency obligations, Article 50(1) | 01 | Accepted |
| [0003](0003-package-the-notebook-unchanged.md) | Package the notebook unchanged; the differences and the tolerance | 02 | Accepted |
| [0004](0004-pinned-data-outside-the-image.md) | Pinned dataset version, checked by SHA-256, mounted outside the image | 02, 03 | Partly superseded by 0009 |
| [0005](0005-as-of-date-passed-apart.md) | The as-of date travels apart from the question | 03 | Accepted |
| [0006](0006-log-every-answer.md) | Log every answer with its model version; what the metrics expose | 04 | Accepted |
| [0007](0007-holdout-and-gate-metric.md) | The frozen holdout, and recall@5 at 0.95 as the gate | 05 | Accepted |
| [0008](0008-track-index-builds.md) | Track every index-and-graph build; a registered version carries its corpus | 06 | Accepted |
| [0009](0009-serve-the-champion.md) | Serve the champion from the registry; who may move it | 06 | Accepted |
| [0010](0010-monitoring-and-re-index-trigger.md) | Monitoring: the drift statistic, the alert threshold and the re-index trigger | 04 to 06 | Accepted |

ADRs 0001 to 0006 were written down on 18 Dec 2026 for decisions taken in November 2026, during Entry 1 (commit `8435169`).
