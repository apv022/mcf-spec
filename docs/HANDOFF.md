# Handoff

## State

- MCF 1.1 is current and unchanged. Branch `mcf-1.2-candidate` adds the candidate `1.2-rc.1`: specification, schemas, cases, reference checker,
  fixtures, and `courses/interactive-showcase` (16 lessons). `make check` passes for all versions.
- The candidate is not on the website, has no TeX or PDF edition, and no implementation has claimed it.

## Decisions to know about

- Reasons and differences from the first design: `docs/design-1.2.md`. Problems found in 1.1: `docs/audit-1.1.md`.
- Sections 1 to 26 of the candidate keep their 1.1 numbers; 27 to 37 are new.
- Limits are not in the schemas but in `conformance/1.2/limits.yaml`, so that one fault has one code.
- Expected values in `expression-cases.json` come from mpmath formulas and those in `model-cases.json` from a separate loop, not from the reference evaluator.
- The 1.1 part of the checker keeps its known weaknesses (audit C2, C3, D1, D2), so that 1.1 results do not change.

## Open

- Feedback from the independent implementations. Every question they have to ask is a defect of the text: fix the text and add a case.
- Interactive readers (Section 34) are checked by hand; the suite has no browser tests.
- Not tested by a case: fence, CSV, and dataset-row limits, and blocks per lesson.
- Audit B10 (optional unanswered questions in the score) is left open on purpose.
- Before a stable 1.2: decide the version string, move the text to `spec/`, build TeX and PDF, add it to the website, and remove "candidate" wording.
