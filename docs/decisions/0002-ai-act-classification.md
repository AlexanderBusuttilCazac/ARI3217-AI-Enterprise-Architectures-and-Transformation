# 0002 · AI Act position: transparency obligations, Article 50(1)

- **Status:** Accepted, pending counsel's confirmation
- **Date:** November 2026 (recorded 18 Dec 2026), commit `8435169`
- **Decided by:** project owner. My reading of the Act as held in the dataset; not legal advice.

## Context

The copilot is itself an AI system, so it needs its own position under Regulation (EU) 2024/1689 (Session 01,
Section 5). The notebook's spine reads it as "likely within Art. 50(1) (our reading)".

## Decision

- **Tier:** transparency obligations, not high-risk.
- **Provision:** Article 50(1). It applies from 2 August 2026 in both text versions, so it applies today.
- **Provider:** the firm that builds the copilot and puts it into service.
- **Deployer:** the same firm's compliance team, which uses it under its own authority.

## Options considered

| Option | Why it lost |
|---|---|
| High-risk under Annex III | Internal compliance research is in none of Annex III's eight areas |
| High-risk under Annex III point 8(a) | Applies only when a judicial authority uses the system to research and interpret the law. Not this deployer |
| Minimal risk | The copilot interacts directly with a person, which Article 50(1) covers |

## Consequences

- The person must be told they are dealing with an AI system, unless that is obvious. Today's service has no
  interface, so the notice belongs to the interface when it is built.
- Article 50(2), marking generated text, will apply once the generation step (task S1) produces text.
- The tier depends on the deployer's use, not on the model: the same copilot used by a court is high-risk.
