# 0001 · Human-in-the-loop decision support, served online

- **Status:** Accepted
- **Date:** November 2026 (recorded 18 Dec 2026), commit `8435169`
- **Decided by:** project owner. The compliance lead owns each answer they sign.

## Context

The copilot tells the compliance lead which article applies to an AI system, and from when. The task card names
Session 01's human-in-the-loop pattern. A wrong article or date becomes a wrong compliance decision.

Measured at commit `8435169` (`docs/entry1_numbers.md`):

- recall@1 on the 215 golden lookups: 0.795 with headings indexed, 0.493 on the body alone (Trap 3);
- article lookups: recall@1 0.81, recall@5 0.96, so 79% of top-1 misses are still in the top five;
- p95 latency 45 ms over 300 requests at 1 per second;
- cost about EUR 1.16 per working day (forecast for the generation step, not built: 91 answers x EUR 0.0128).

## Decision

Keep the human-in-the-loop pattern: the copilot returns cited provisions and dates, and the compliance lead decides.
Serve it online, through `POST /ask`.

## Options considered

| Option | Why it lost |
|---|---|
| Full automation: answers go straight into the AI register | One first answer in five is wrong, and an error is found only by an audit. Latency and cost do not separate the two; quality does |
| Batch prediction | Questions arrive one at a time and the lead waits for the answer. One worker answers in 23 ms on average, about 43 a second, far above the busiest minute |

## Consequences

- The reviewer's time is a cost I have not measured.
- Two parts the pattern needs are not built: an interface, and a record of the lead's accept or reject. Without the
  second, the override rate cannot be measured.
- Switch to full automation, for one class of question only, when all three hold: recall@1 of at least 0.95 on
  heading-free questions (task C1); the counsel-labelled sample reproduced in full; and a low override rate. The 0.95
  is my judgement: one wrong first answer in twenty.
