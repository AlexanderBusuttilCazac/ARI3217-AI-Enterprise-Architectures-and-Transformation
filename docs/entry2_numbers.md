# Entry 2: numbers

Commit of every run below: `0f2bfab`, with no uncommitted changes. MLflow at http://localhost:5000: experiment
`reg_copilot` holds the builds and `reg_copilot_monitoring` holds the drift run.

## Splits

82 questions each. The forward split is the frozen holdout: lookups on the 5 acts published from 2023-01-01. The
random split is 82 of all 215 lookups, drawn with seed 3217.

| Run | Dataset | Index | Split | recall@1 | recall@5 | MRR | BM25 recall@1 | BM25 recall@5 | BM25 MRR |
|---|---|---|---|---|---|---|---|---|---|
| `047268050be747bc9b81a7e0e08e1b67` | v2 | heading + text | random | 0.817 | 0.988 | 0.884 | 0.390 | 0.598 | 0.470 |
| | | | forward | 0.805 | 0.988 | 0.879 | 0.317 | 0.585 | 0.423 |
| `204c9136c8b749b9b17e99f8edbd2b61` | v2 | text only | random | 0.549 | 0.805 | 0.648 | 0.183 | 0.366 | 0.246 |
| | | | forward | 0.463 | 0.756 | 0.583 | 0.171 | 0.317 | 0.218 |
| `ac6616bae7d64df9a6f64a9d4a239f0b` | v3 | heading + text | random | 0.817 | 0.988 | 0.884 | 0.390 | 0.598 | 0.470 |
| | | | forward | 0.805 | 0.988 | 0.879 | 0.317 | 0.585 | 0.423 |

Random minus forward, recall@1: pipeline +0.012 (heading + text) and +0.086 (text only); BM25 +0.073.

## Gate

- **Metric and threshold:** recall@5 ≥ 0.95 on the frozen holdout (ADR 0007). Holdout SHA-256
  `b6031fa2ee02802ad20612123fefe1f1aeffe4df4d387431fb99d82f29416a33`, start date 2023-01-01.
- **Champion (run `ac6616ba`):** 0.988, 95 % bootstrap interval 0.963 to 1.000; baseline (plain BM25) 0.585.
- **Other metrics on the holdout:** recall@1 0.805 (0.720 to 0.878), MRR 0.879 (0.822 to 0.929).
- **Text-only index (run `204c9136`):** 0.756 (0.659 to 0.841). It failed the gate and the registry refused it.
- **Failing CI run:** https://github.com/AlexanderBusuttilCazac/ARI3217-AI-Enterprise-Architectures-and-Transformation/actions/runs/50341040560
  - PR #1, branch `red-holdout-edit`, commit `c0ecd2b`: one holdout answer edited (Article 46 to 47);
  - lint, test and validate passed, then the gate stopped it with exit 2: "Holdout fingerprint changed: expected
    b6031fa2ee02, found 9f2f8d49c947";
  - the branch rule requires `ci` on `main`, so the merge is blocked.
- **Passing CI run:** https://github.com/AlexanderBusuttilCazac/ARI3217-AI-Enterprise-Architectures-and-Transformation/actions/runs/50345084546
  (commit `0f2bfab`, the commit of every run above).

## Registry

| Version | Run | Commit | Dataset | recall@5 | Alias |
|---|---|---|---|---|---|
| 1 | `ca3aa9fc9a6a4a25b3532ff29de3ce72` | `f191757` | v2 | 0.988 | |
| 2 | `5e25060322644574b204ae10b4a5358c` | `f191757` | v3 | 0.988 | |
| 3 | `047268050be747bc9b81a7e0e08e1b67` | `0f2bfab` | v2 | 0.988 | challenger |
| 4 | `ac6616bae7d64df9a6f64a9d4a239f0b` | `0f2bfab` | v3 | 0.988 | champion |

Rollback, 18 Dec 2026: `make champion V=3`, then `V=4`. `/ready` was back 6 to 7 s after each restart. The
`predictions` table recorded rows 3247, 3248 and 3249 as `reg_copilot/4`, `reg_copilot/3` and `reg_copilot/4`.

## Drift

Run `fa4e89fce4534ed4b5e25a19fbf929f5`. Figure: `docs/figures/drift.png`, also logged to the run. The stale index
(the AI Act as published, never refreshed) gives 148 provision-and-tier answers, scored over 53 months, Aug 2024 to
Dec 2028.

| Month | PSI (answer mix, against the month before) | 'applies yet?' accuracy |
|---|---|---|
| Mar 2025 | 0.082 | 1.000 |
| Sep 2025 | 0.380 (alert) | 1.000 |
| Aug 2026 | 0.000 | 0.939 |
| Sep 2026 | 1.850 (alert) | 0.851 |
| Sep 2027 | 0.586 (alert) | 0.703 |
| Jan 2028 | 0.000 | 0.851 |
| Sep 2028 | 0.000 | 1.000 |

- "From when?" accuracy is 0.642 from Aug 2026: 36 % of the dates changed. The stale index lacks 7 provisions.
- Stale texts on the snapshot date: 1. The Cyber Resilience Act text held is from 2024-12-10; it was amended by
  `32025R0327`, published 2025-03-05.

## Policy

- **Alert:** PSI ≥ 0.25, a review alert. Any threshold above 0.082 and up to 0.380 fires the same three months (ADR 0010).
- **Re-index trigger:** a stale text, a changed amendments or dates file, or answer churn above 0 (ADR 0010).
- **Who may move the champion:** the owner promotes; the engineer on call may roll back to the challenger (ADR 0009).

## Model card

- **Registered version:** http://localhost:5000/#/models/reg_copilot/versions/4. `reg-registry card 4
  docs/model_card.md` attached the card at commit `6d9611f` on 20 Dec 2026.
- **Peer review:** yes for all three readers, but the manager was served worst. The summary gave 81 of 82 in the top
  five; the caveat that the questions are worded like headings (text alone: recall@5 0.756) sat only in Limitations.
- **Change after the review (commit `5d2594b`):** one sentence in "In short": the questions are worded like article
  headings and cover 5 of the 12 acts, and recall@5 on the text alone is 0.756, below the 0.95 gate.
- **Raised, not changed:** the 12 acts are not listed in one place; the card does not say whether the random split
  spans all 12; the CRA warning is not under "Not for"; the rollback section says neither when to roll back nor how
  version 3 differs from version 4.
- **CI on the card commits:** https://github.com/AlexanderBusuttilCazac/ARI3217-AI-Enterprise-Architectures-and-Transformation/actions/runs/50668184378
  (`6d9611f`, passed).
