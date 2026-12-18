# Model card · reg_copilot, version 4

Regulatory obligations copilot: which article of an EU digital act applies, from when, as of which date.

- **Registered version:** `models:/reg_copilot/4`, alias `champion`. Rollback target: version 3, alias `challenger`.
- **Built by:** MLflow run `ac6616bae7d64df9a6f64a9d4a239f0b`, commit `0f2bfab`, 18 Dec 2026.
- **Owner:** the project owner, who alone may promote a version (ADR 0009).
- **Card:** first version, 18 Dec 2026. Peer review: pending.

Not legal advice.

## Intended use

- **For:** the compliance lead and their team. They ask which provisions of 12 EU digital acts bear on an AI system,
  and from when they apply, as of a date they state. Each answer gives the cited provisions, the text version in force
  on that date, the application dates by tier and who bears the obligations. A person reads the cited text and decides
  (ADR 0001).
- **Not for:**
  - a compliance decision, or an entry in the AI register, without a person checking the cited text;
  - acts outside the 12 in the dataset, national law, guidance, delegated acts or case law;
  - deciding which risk tier a system falls in. The data has no tier labels; the copilot only gives the dates for a
    tier the person names;
  - a question without an as-of date. The API refuses it rather than assume today.
- **Its own AI Act position:** transparency obligations under Article 50(1), not high-risk (ADR 0002).

## Data

- **Source:** Kaggle `sadiqguru/ai-regulation-eu-us`, version 3, retrieved 11 Nov 2026, CC BY 4.0. It holds 12 EU
  acts in 2,518 provision rows, including both texts of the AI Act (as published, and as amended by the Digital
  Omnibus). The knowledge graph built from it has 22,620 triples and passes 6 SHACL shapes.
- **Fingerprints (SHA-256, first 12 characters):** `eu_provisions` 0bd0aa49345f, `eu_acts` cc8fc533a67b,
  `eu_act_dates` f051264217cc, `eu_amendments` 45a8a7925845. Version 4 carries these four files (1.8 MB). Version 3
  of the dataset differs from version 2 only in each act's retrieval date.
- **Evaluated on:** the frozen holdout, 82 generated lookup questions on the 5 acts published from 1 Jan 2023 (Data
  Act, AI Act, Product Liability Directive 2024, Cyber Resilience Act, Digital Omnibus), SHA-256 b6031fa2ee02 (ADR 0007).
- **What the data lacks:**
  - texts amended after the dataset's copy. On the snapshot date this is the Cyber Resilience Act (see Monitoring);
  - questions written by people. The golden questions are generated from headings (Trap 3);
  - a sample of dates and amendments checked by counsel.

## Metrics

On the frozen holdout, with a 95 % bootstrap interval (1,000 resamples of the 82 questions):

| Metric | Version 4 | 95 % interval | Plain BM25 (baseline) |
|---|---|---|---|
| **recall@5 (the gate)** | **0.988** | 0.963 to 1.000 | 0.585 |
| recall@1 | 0.805 | 0.720 to 0.878 | 0.317 |
| MRR | 0.879 | 0.822 to 0.929 | 0.423 |

- **Gate:** recall@5 ≥ 0.95, set in ADR 0007 before any version was registered. Version 4 passes it.
- **Random split:** 82 of all 215 lookups, seed 3217. recall@5 0.988, recall@1 0.817, MRR 0.884.
- **Date answers are not in the gate.** The graph answers every as-of question correctly by construction, so a gate
  on them could not fail. Their risk is covered under Monitoring.

## Limitations

- **The right article is not always first.** recall@1 is 0.805, so for about one question in five the right
  provision is second to fifth. The reader must look at all five.
- **The scores lean on the headings.** The generated questions reuse the headings' words, and the index contains
  them. On the text alone, recall@5 is 0.756 (run `204c9136`), below the gate. Questions phrased differently from
  the headings will do worse than the table says.
- **One holdout miss:** "Which article of the Product Liability Directive (2024) deals with transposition?" Article 22
  is not in the top five.
- **Three headings name two articles of one act** (GDPR 52 and 69, DSA 19 and 29, DGA 14 and 24), so for those the
  copilot cannot tell which one is meant.
- **The law moves, the index does not.** Dates are as current as the dataset. An index built before the Omnibus and
  never refreshed was wrong on up to 30 % of "does it apply yet?" answers (ADR 0010).

## Monitoring

- **Re-index trigger (ADR 0010).** Any of these starts a re-index:
  - the graph finds an act amended after the text the dataset holds. It fires today for the Cyber Resilience Act:
    the text held is from 10 Dec 2024 and an amendment was published on 5 Mar 2025, so **CRA answers may rest on a
    text that is no longer the law**;
  - a dataset refresh changes the amendments or the dates;
  - a rebuild on new data changes any date answer.
- **Review alert:** PSI of the answer mix ≥ 0.25 against the month before. In the 2024 to 2028 backtest it fired
  three times, all on planned application dates, and missed the month the Omnibus applied (`make monitor`, run
  `fa4e89fc`).
- **Live (Grafana):** requests per second, latency p50 and p95, and how far the asked as-of dates lie past the
  snapshot (ADR 0006). Every answer is stored with the model version that gave it.

## Rollback

- **Who:** the engineer on call may roll back to the challenger at once. Only the owner promotes (ADR 0009).
- **How:**
  1. `make champion V=3`. This moves the `champion` alias to version 3 and restarts the API.
  2. `curl localhost:8888/ready` must show `"model_version": "reg_copilot/3"` within about 10 s.
  3. New rows in the `predictions` table must say `reg_copilot/3`.
  4. Record why as a tag `reason` on version 4 in MLflow (http://localhost:5000, Models, reg_copilot, Version 4).
     The version's description holds this card.
- **If `/ready` answers 503:** the API is alive but has no model. Check MLflow with `docker compose ps`. The API
  retries every 5 s and becomes ready by itself once MLflow answers.
- **To undo:** `make champion V=4`.
