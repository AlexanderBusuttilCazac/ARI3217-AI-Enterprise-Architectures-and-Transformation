# Model card · reg_copilot, version 4

Which article of an EU digital act applies, from when, as of which date. Not legal advice.

**In short:** on 82 test questions the right article was among the five shown for 81, and first for 66. Those questions
are worded like article headings and cover 5 of the 12 acts; questions worded otherwise will do worse (recall@5 on the
text alone is 0.756, below the 0.95 gate). Use it to find provisions and their dates; a person checks the cited text
before acting. Do not rely on its Cyber Resilience Act answers until the dataset holds the amended text.

- **Version:** `models:/reg_copilot/4` (`champion`), run `ac6616bae7d64df9a6f64a9d4a239f0b`, commit `0f2bfab`.
  Rollback target: version 3 (`challenger`).
- **Owner:** the project owner; only they promote a version (ADR 0009). Card of 20 Dec 2026, revised after peer review.

## Intended use

- **For:** the compliance lead and their team. They ask which provisions of 12 EU digital acts bear on an AI system,
  and from when, as of a date they state. Answers cite the provisions, the text version in force, the dates by tier
  and who bears the obligations. A person reads the cited text and decides (ADR 0001).
- **Not for:**
  - a compliance decision made without that check;
  - other acts, national law, guidance or case law;
  - deciding a system's risk tier: the data has no tier labels;
  - questions without an as-of date, which the API refuses.
- **Its own AI Act position:** transparency obligations under Article 50(1), not high-risk (ADR 0002).

## Data

- **Source:** Kaggle `sadiqguru/ai-regulation-eu-us`, version 3 (11 Nov 2026), CC BY 4.0. It holds 12 EU acts in
  2,518 provision rows, including both texts of the AI Act. The graph has 22,620 triples and passes 6 SHACL shapes.
- **Fingerprints (SHA-256):** `eu_provisions` 0bd0aa49345f, `eu_acts` cc8fc533a67b, `eu_act_dates` f051264217cc,
  `eu_amendments` 45a8a7925845. The version carries these four files.
- **Holdout:** 82 generated lookups on the 5 acts published from 2023 (Data Act, AI Act, PLD 2024, CRA, Omnibus),
  SHA-256 b6031fa2ee02 (ADR 0007).
- **Lacks:**
  - texts amended after the dataset's copy (the CRA; see Monitoring);
  - questions written by people: the golden questions come from headings;
  - dates checked by counsel.

## Metrics

On the frozen holdout, with a 95 % bootstrap interval (1,000 resamples):

| Metric | Version 4 | 95 % interval | BM25 baseline |
|---|---|---|---|
| **recall@5 (gate ≥ 0.95, ADR 0007)** | **0.988** | 0.963 to 1.000 | 0.585 |
| recall@1 | 0.805 | 0.720 to 0.878 | 0.317 |
| MRR | 0.879 | 0.822 to 0.929 | 0.423 |

- **Random split** (82 of the 215 lookups, seed 3217): recall@5 0.988, recall@1 0.817, MRR 0.884.
- **Date answers are not gated.** The graph answers them correctly by construction, so a gate on them could not fail.

## Limitations

- **The right article is not always first:** for about one answer in five it is second to fifth (recall@1 0.805).
  Read all five.
- **The scores lean on the headings:** on the text alone, recall@5 is 0.756 (run `204c9136`), below the gate.
  Questions not phrased like headings will do worse.
- **One holdout miss:** the PLD 2024 article on transposition (Article 22).
- **Three headings name two articles of one act:** GDPR 52 and 69, DSA 19 and 29, DGA 14 and 24.
- **The law moves, the index does not:** an index built before the Omnibus was wrong on up to 30 % of "does it apply
  yet?" answers (ADR 0010).

## Monitoring

- **Re-index trigger (ADR 0010).** Any one of these starts a re-index:
  - the graph finds an act amended after the text the dataset holds. This fires today: the CRA text is from
    10 Dec 2024 and was amended on 5 Mar 2025, so **CRA answers may rest on an outdated text**;
  - a refresh changes the amendments or dates file;
  - a rebuild on new data changes any date answer.
- **Review alert:** PSI of the answer mix ≥ 0.25 against the month before. In the 2024 to 2028 backtest it fired
  only on planned dates, and missed the month the Omnibus applied (run `fa4e89fc`).
- **Live (Grafana):** requests per second, latency p50 and p95, and how far as-of dates lie past the snapshot
  (ADR 0006). Every answer stores its model version.

## Rollback

- **Who:** the engineer on call may roll back to the challenger at once (ADR 0009).
- **How:**
  1. `make champion V=3`. This moves the alias and restarts the API.
  2. `curl localhost:8888/ready` must show `"model_version": "reg_copilot/3"` within about 10 s.
  3. New `predictions` rows must say `reg_copilot/3`.
  4. Record why as a tag `reason` on version 4 in MLflow (http://localhost:5000).
- **If `/ready` answers 503:** there is no model yet. Check MLflow (`docker compose ps`); the API retries every 5 s.
- **To undo:** `make champion V=4`.
