# 0007 · The frozen holdout, and recall@5 at 0.95 as the gate

- **Status:** Accepted
- **Date:** 18 Dec 2026
- **Decided by:** project owner (model owner). A change to the metric or threshold needs a new ADR.

## Context

Session 05 gates every release on a frozen, later holdout. The given model is never trained on questions: BM25 and
the graph are built from the corpus, so "later" cannot mean later training rows. The task card's own forward cut is
`classifier_split` (acts published before 2023 against acts from 2023). The as-of questions cannot gate: the graph
answers them 1.00 by construction (notebook, Section 5).

## Decision

**Holdout.** The 82 golden lookups (44 article, 38 boilerplate) on the five acts published from
`holdout_start` = 2023-01-01: Data Act, AI Act, Product Liability Directive (2024), Cyber Resilience Act, Digital
Omnibus. Cut once by `python -m reg_copilot.holdout` into `golden/holdout.csv`, SHA-256 `b6031fa2…` in
`config.yaml`. The comparison split is a random sample of the same size from all 215 lookups (seed 3217).

**Gate.** `recall@5 >= 0.95` for the full pipeline on the holdout.

Measured on the holdout (95 % bootstrap interval, 1,000 rounds, seed 3217):

| Metric | Full pipeline | Baseline: plain BM25 |
|---|---|---|
| recall@1 | 0.805 (0.720 to 0.878) | 0.317 |
| **recall@5** | **0.988 (0.963 to 1.000)** | 0.585 |
| MRR | 0.879 (0.822 to 0.929) | 0.423 |

## Options considered

| Option | Why it lost |
|---|---|
| recall@1 >= 0.80 | Prefers the pipeline without the as-of graph filter (0.817 against 0.805), whose top five is crowded by duplicate versions (recall@5 0.939) and can cite a superseded text. The interval straddles 0.80, and 0.80 would be chosen after seeing 0.805: tuning on the holdout |
| MRR >= 0.85 | Also lets the variant without the graph filter through (0.864). No outside anchor for 0.85 |
| Gate on the as-of questions | 1.00 by construction: cannot fail |

## Reasons

- The threshold was set by the task notebook's spine ("lookup recall@5 >= 0.95") before any score existed, so
  choosing it is not tuning on the holdout.
- It matches the pattern (ADR 0001): the compliance lead reads the top five, so the right article must be among them.
- It blocks the one regression that matters most for this copilot: dropping the as-of filter.
- The pipeline passes with room: even the lower end of the interval (0.963) is above 0.95.

## Consequences

- One miss in 82: "Which article of the Product Liability Directive (2024) deals with transposition?" (Article 22).
- recall@1 is still printed by every gate run; it is the number the lead feels, and the C1 heading-free questions
  will test it.
- The holdout is lookups only, generated from headings (Trap 3). The counsel-labelled sample (task C4) is not part
  of this gate yet.
- Refreshing the holdout is a deliberate change: a new file, a new fingerprint, and a new ADR.
