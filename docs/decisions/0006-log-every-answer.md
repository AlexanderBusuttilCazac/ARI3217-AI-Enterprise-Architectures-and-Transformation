# 0006 · Log every answer with its model version; what the metrics expose

- **Status:** Accepted
- **Date:** November 2026 (recorded 18 Dec 2026), commit `8435169`
- **Decided by:** project owner (service owner reads the dashboard)

## Context

Session 04: every prediction is logged with its model version, and the service exposes metrics for the request
count, the latency and at least one input feature. The copilot has no numeric feature; its inputs are a question and
an as-of date.

## Decision

- **Log:** each answer goes to the Postgres `predictions` table with the question, as-of date, text version, the
  provision it rests on (`basis`) and the model version.
- **Best effort:** if the database is down, the error is logged and the answer is still returned. The lead needs the
  answer more than the log needs the row.
- **Metrics** at `/metrics`, scraped by Prometheus and shown in Grafana: `predictions` (count),
  `prediction_latency_seconds` (latency, p50 and p95), and `prediction_input`, the days the as-of date lies after the
  data snapshot. That is the input that says the knowledge base is being asked about a future it does not hold.

## Options considered

| Option | Why it lost |
|---|---|
| Refuse to answer when the log fails | Stops the lead's work for a monitoring fault |
| Question length as the input feature | Says nothing about the risk that matters: questions about dates the data does not cover |

## Consequences

- Measured: 300 of 300 answers logged under version 0.5; p95 45 ms.
- The dashboard watches the service, not the answers: it would not have shown the skew in ADR 0005. Answer quality
  needs the gate (Session 05) and the knowledge-drift signals (Session 06 monitoring plan).
- A lost row is possible and is not counted. A counter of failed inserts would make it visible.
