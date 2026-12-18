# 0005 · The as-of date travels apart from the question

- **Status:** Accepted
- **Date:** November 2026 (recorded 18 Dec 2026), commit `8435169`
- **Decided by:** project owner

## Context

`POST /ask` takes `{question, as_of}`. The first API wrote "As of 18 November 2026:" in front of every question so
the retriever would see the date. The evaluation never does, so BM25 scored date terms it was never scored on:
through the API, recall@1 on article lookups was 0.68, not 0.81 (boilerplate 0.62, not 0.77). Only the
same-preprocessing test caught it; the dashboard stayed green. The "before" numbers come from a one-off script and
cannot be re-run from a commit.

## Decision

The question goes into the retriever exactly as written, as in the evaluation. The as-of date goes in as a separate
argument, `retrieve(question, date=as_of)`, and wins over any date written inside the question.

## Options considered

| Option | Why it lost |
|---|---|
| Keep the prefix and re-score the golden set with it | Changes the given model's evaluation to fit the API |
| Drop `as_of` from the API, and read the date from the question | `as_of` must be mandatory and stated (task C1) |

## Consequences

- `tests/test_serving.py` sends all 272 lookup and as-of questions through `/ask` and requires the same top five as
  the evaluation; `test_field_wins` requires the field to beat a date in the text.
- This is a training-serving skew guard. It belongs in `make ci` from Session 05 on.
