# 0003 · Package the notebook unchanged; the differences and the tolerance

- **Status:** Accepted
- **Date:** November 2026 (recorded 18 Dec 2026), commit `8435169`
- **Decided by:** project owner

## Context

The model is given (task card): it is packaged, not redesigned. Task C2 asks for the notebook's own code in the
Session 02 layout, a stated tolerance, and an ADR recording any difference from the notebook.

## Decision

- The notebook's functions move into `src/reg_copilot/` with the same logic, seed (3217) and sampling. The
  notebook's capitals move to `config/config.yaml`. `notebook.ipynb` is a thin client; the original stays
  untouched in `initial_files/`.
- **Tolerance:** a number reproduces when it is within half a unit of the last digit the notebook prints: 0.005 for
  recall, 0.0005 for the operating point's recall, EUR 0.00005 for cost. Counts must match exactly
  (`tests/test_reproduce.py`).

## Differences from the notebook

| Difference | Why | Effect on the notebook's numbers |
|---|---|---|
| `retrieve()` takes an optional `date`, which wins over a date written in the question | Serving passes the as-of date apart from the question (ADR 0005) | None: with no `date`, the code path is the notebook's |
| `traps.repeated_headings()` and `traps.ambiguous_lookups()` | The unlisted data quirk found for Entry 1 | None: new code, reads only |
| `load_corpus()` caches the cleaned corpus as Parquet in `data/processed/` | Load once per machine | None: the same cleaning |
| The API (`POST /ask`) returns provisions, dates and obligations, with no generated text | The generation step is task S1 | None |

## Options considered

| Option | Why it lost |
|---|---|
| Rewrite the code into cleaner functions | Every change risks the numbers, and the model is not mine to change |
| Match to the full float, no tolerance | The notebook prints two decimals; the printed values are all there is to compare with |
