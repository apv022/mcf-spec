# Changelog

## 1.2-rc.1 - release candidate, unreleased

MCF 1.1 stays the current version; its text, schemas, and suite are unchanged.

- Added the candidate specification `versions/1.2-rc.1/spec/MCF.md` and `schemas/1.2`.
- Added `mcf-figure` with plot, diagram, space, flow, timeline, circuit, and table
  views, datasets, parameters, and simulations with a fixed-step Runge-Kutta method.
- Added `mcf-steps`, worked examples with formative checks.
- Added expression, matrix, manipulative, observation, and code questions,
  `feedback_cases`, and links from questions to figures.
- Added a bounded expression language, response and result values for every question
  type, canonical limits, feature detection, fallback rules, requirements for
  interactive readers, and a normative conversion to 1.1.
- Settled ambiguities of 1.1 (scalars, text counting, normalization, fences) without
  changing valid packages; listed them in `docs/audit-1.1.md`.
- Corrected after three independent implementations and a review (`docs/review-1.2.md`):
  exact decimal tolerances, limits on ticks and feedback cases, security rules for SVG,
  TeX, links, and exports, one code per fault in more places, 90 more cases.
- Settled eleven points on which the text was still open (independent faults of a
  question, observations of definitions, details of the conversion to 1.1); 17 more cases.
- Added a reference evaluator, the suite in `conformance/1.2`, fixtures, and the
  course `courses/interactive-showcase`.

## 1.1 - 2026-07-26

- Defined 1.0 reader/validator compatibility normatively and restored separate
  1.0 schemas, specification artifacts, and canonical compatibility packages.
- Restricted completion expressions to lesson-local activity and question IDs.
- Added and schema-enforced formal question and activity evaluation matrices.
- Added weighted multiple-choice options and completed the normative asset
  alternate, submission, relationship URL, and BCP 47 rules.
- Expanded conformance coverage to every diagnostic, every question type,
  archive safety cases, 1.0 compatibility, and deterministic extension
  round-tripping.
- Pinned Pandoc, Tectonic, and the TeX bundle; CI now rejects generated
  specification drift.
- Added a Material for MkDocs site generated from the normative Markdown source,
  with both specification versions, guides, examples, schemas, conformance
  materials, downloads, and ecosystem links.
- Added formal package, lesson, activity, question, archive, security, and
  conformance rules while preserving MCF 1.0 course meaning.
- Added course, module, lesson, question-bank, and asset-collection packages.
- Added educational metadata, structured learning outcomes, prerequisites,
  levels, durations, and curriculum-framework references.
- Added open-response, matching, and ordering questions.
- Added multiple short answers, deterministic normalization, numeric units,
  absolute and relative tolerance, partial scoring, and response feedback.
- Added assignments, reusable rubrics, evaluation modes, and portable completion
  expressions.
- Added attributed assets, integrity, captions, transcripts, audio descriptions,
  BCP 47 localization, and package relationships.
- Added reusable question-bank references, `.mcf.zip`, namespaced extensions,
  capability declarations, and a security/trust model.
- Added versioned schemas, stable diagnostics, canonical valid and invalid
  packages, and an executable repository conformance runner.
- Updated the ecosystem description to record Theoria Core as a built MCF 1.0
  browser PWA prototype, with MCF 1.1 adoption pending.
- Added a reproducible Markdown-to-TeX-to-PDF publication workflow.

## Repository documentation - 2026-07-20

- Updated canonical repository naming from `mcf` / `MCF-Specification` to `mcf-spec`.
- Updated the ecosystem documentation to reflect the implemented `mcf-python` compiler.
- Replaced the obsolete planned Flask `mcf-web` description with the current browser-only Theoria Core architecture.
- Clarified that MCF 1.0 is the current stable source-format version and that application behavior remains non-normative.
- Made no normative changes to MCF 1.0.

## 1.0 - 2026-07

- Defined package, manifest, chapter, lesson, activity, rich-content, question, identifier, path, validation, and versioning rules.
- Defined `notes`, `practice`, and `assessment` activities.
- Defined `mcf-question` and six core question types.
- Defined essay completion requirements without objective automatic grading.
