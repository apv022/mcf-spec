# Handoff

## State (2026-12-30)

- MCF 1.1 is current and unchanged. Branch `mcf-1.2-candidate` holds the candidate `1.2-rc.1`: specification, schemas, cases, reference checker,
  fixtures, and `courses/interactive-showcase` (16 lessons).
- The candidate was reviewed twice against three independent implementations: `docs/review-1.2.md` has the findings, the answer to every question, and the
  verdict (it stays a candidate). `make check` passes: 1.0, 1.1, 808 candidate cases, and the agreement of text, schemas, limits, and codes.
- mcf-go, mcf-npm, and mcf-python follow `ce1e649` on their branches (`docs/ecosystem.md`) and pass every case that applies to them. No question about the text is open.
- The candidate is not on the website, has no TeX or PDF edition, and no implementation has claimed it.

## Decisions to know about

- Reasons: `docs/design-1.2.md`. Problems found in 1.1: `docs/audit-1.1.md`. Versions and branches of the implementations: `docs/ecosystem.md`.
- Corrections before the first release of the candidate keep the string `1.2-rc.1`; after a release every normative change needs a new one.
- Where implementations agreed and the text was silent, the text now says what they do, unless that did harm (undefined feedback cases, empty test strings).
- Sections 1 to 26 of the candidate keep their 1.1 numbers; 27 to 37 are new. Limits are in `conformance/1.2/limits.yaml`, not in the schemas, so that one fault has one code.
- Expected values in `expression-cases.json` come from mpmath formulas and those in `model-cases.json` from a separate loop, not from the reference evaluator.
- The 1.1 part of the checker keeps its known weaknesses (audit C2, C3, D1, D2, D5), so that 1.1 results do not change.

## Open

- What stands between this and a stable 1.2: last section of `docs/review-1.2.md`.
- Interactive readers (Section 34) are checked by hand; the suite has no browser tests. The CSV size limit has no case.
- Audit B10 (optional unanswered questions in the score) is left open on purpose.
