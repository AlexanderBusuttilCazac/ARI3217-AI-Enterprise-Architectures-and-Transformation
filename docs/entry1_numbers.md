# Entry 1: numbers

Commit: 8435169

## Headline metric
- recall@1, article lookups (n = 113): 0.81
- recall@5, article lookups: 0.96
- recall@1 / recall@5, boilerplate lookups (n = 102): 0.77 / 0.95
- recall@1 / recall@5, as-of date questions (n = 57): 1.00 / 1.00
- recall@1 / recall@5, plain BM25, article lookups: 0.52 / 0.78
- reproduction tolerance: 0.005

## Training time
- notebook, whole run: 28 s
- package, load data, build index and graph, check SHACL: about 2 s (1.8 to 2.5 s)
- regulation-copilot command: 4.5 s cold, 4.8 s warm

## Data and graph
- provision rows / distinct provisions / acts: 2,518 / 2,015 / 12
- recitals: 1,295 of 2,518 (51.4%)
- golden questions: 405 (113 article, 102 boilerplate, 57 as-of, 133 amendment)
- graph triples: 22,620
- obligation / applicability / amendment nodes: 109 / 304 / 46
- SHACL shapes: 6

## Data check
- top-1 is a recital, plain BM25, article lookups: 29.2%
- obligations read from recitals, naive / strict: 123 / 0
- recall@1, 215 lookups, headings indexed / body only: 0.795 / 0.493
- distinct articles in top 5, plain BM25 / version filter: 4.02 / 5.00
- recall@1, boilerplate, no act filter / act filter: 0.21 / 0.64
- headings shared by two articles of one act: 3 (GDPR 52 and 69, DSA 19 and 29, DGA 14 and 24)
- golden lookups with two right answers: 1 of 215
- recall@1, article lookups, as scored / stated article only: 92/113 = 0.814 / 91/113 = 0.805

## Same preprocessing
- recall@1, article lookups, evaluation / /ask before fix / /ask after fix: 0.81 / 0.68 / 0.81
- recall@1, boilerplate lookups, evaluation / before / after: 0.77 / 0.62 / 0.77
- top 5 identical to evaluation before the fix, article / boilerplate / as-of: 25% / 9% / 4%
- golden questions checked by the test: 272

## Reproducibility
- pinned packages: 51
- dataset: version 2 (13 Oct 2026), 4 files SHA-256 checked
- fresh clone of 8435169: 38 tests passed in 29.7 s, recall@1 0.81, recall@5 0.96
- unit tests: 38

## Load and latency
- requests / rate / duration / failed: 300 / 1 per second / 5 min / 0
- p95: 45 ms
- p50 / p99 / mean: 19.5 ms / 58.3 ms / 23.1 ms
- requests under 50 ms: 296 of 300
- predictions logged under version 0.5: 300
- CPU per request: 17.3 ms
- idle CPU: about 177 s a day

## Cost
- volume (assumed): 2,000 questions a month, about 91 per working day
- per answer (forecast, assumed prices): €0.0128
- per working day, tokens: about €1.16
- per working day, compute (assumed €0.05 per vCPU-hour): about €0.0025

## Patterns
- latency budget (assumed): 1 s
- top-1 misses still in the top five: 79%
- switch threshold, recall@1 on heading-free questions: 0.95

## Service
- image size, regulation-copilot:0.5: 1.02 GB
- image size, rebuilt from 8435169: 1.01 GB
- docker stop, exec form / shell form: 0.84 s / 10.23 s

## Classification
- Article 50 applies from: 2 Aug 2026
