# MCF — Modular Curriculum Format

MCF is an open, human-readable source format for portable educational content.
It defines course structure, lessons, activities, questions, assignments,
rubrics, completion intent, reusable packages, and local assets without binding
content to a compiler, learning platform, runtime, or visual design.

This repository is the canonical home of:

- the current MCF 1.1 specification;
- separate machine-readable schemas and canonical materials for 1.0 and 1.1;
- a canonical conformance suite and stable diagnostic codes;
- a comprehensive Calculus I reference course; and
- minimal, feature-focused, and package-kind examples.

## Start here

- [MCF 1.1 specification](spec/MCF.md)
- [MCF 1.1 PDF](spec/MCF.pdf)
- [MCF 1.0 compatibility specification](versions/1.0/spec/MCF.md)
- [MCF 1.2-rc.1 release candidate](versions/1.2-rc.1/spec/MCF.md): interactive
  figures, simulations, worked examples (not stable)
- [Course authoring guide](docs/course-authoring.md)
- [Ecosystem and implementation boundaries](docs/ecosystem.md)
- [Conformance suite](fixtures/README.md)
- [MCF 1.1 schemas](schemas/README.md)
- [Documentation website](https://apv022.github.io/mcf-spec/)

## Version status

| Component | Status |
|---|---|
| MCF 1.1 | Current source-format specification |
| MCF 1.2-rc.1 | Release candidate for implementation and review; 1.1 stays current |
| MCF 1.0 | Required reader/validator compatibility baseline |
| `mcf-npm` | Reference compiler and static reader; 1.1 adoption pending |
| `mcf-python` | Independent compiler and static reader; 1.1 adoption pending |
| Theoria Core | Built browser PWA prototype; 1.1 adoption pending |

Nobody can claim conformance to 1.2 yet. A candidate package declares exactly
`mcf: "1.2-rc.1"`, which a stable 1.2 will not accept.

Implementations must not claim 1.1 conformance until they support the applicable
1.1 conformance class. Every conforming MCF 1.1 implementation must also
validate and read MCF 1.0 according to the 1.0 rules.

## MCF 1.1 capabilities

MCF 1.1 adds:

- formal grammar, schemas, diagnostics, and conformance classes;
- educational metadata and standards-aligned learning outcomes;
- open responses, matching, ordering, richer short-answer and numeric semantics;
- deterministic partial scoring and response-specific feedback;
- assignments, reusable rubrics, and portable completion rules;
- asset attribution, integrity, captions, transcripts, and audio descriptions;
- BCP 47 localization and package relationships;
- course, module, lesson, question-bank, and asset-collection packages;
- reusable question references and standard `.mcf.zip` archives;
- namespaced extensions and implementation capability declarations; and
- archive, URI, active-content, and remote-resource security requirements.

## MCF 1.2 candidate

The candidate adds, as data and without code in packages:

- `mcf-figure`: plots, diagrams, 3D views, flowcharts, timelines, circuits, and
  computed tables, with parameters the learner can change;
- simulations with a fixed, reproducible solver;
- `mcf-steps`: worked examples that open step by step;
- expression, matrix, manipulative, observation, and code questions, and feedback
  for typical errors;
- a required text description, static fallbacks, and requirements for accessible
  interactive readers; and
- a defined conversion back to 1.1.

See [the design notes](docs/design-1.2.md), [the audit of 1.1](docs/audit-1.1.md),
and the [interactive showcase](courses/interactive-showcase).

MCF continues to exclude accounts, stored learner records, gradebooks, analytics,
themes, certificates, synchronization, and compiler output.

## Repository layout

```text
mcf-spec/
├── spec/
│   ├── MCF.md
│   ├── MCF.tex
│   └── MCF.pdf
├── schemas/
│   ├── 1.0/
│   ├── 1.1/
│   └── 1.2/
├── conformance/
│   ├── 1.2/
│   ├── error-codes.yaml
│   ├── diagnostic-cases.yaml
│   ├── question-cases.yaml
│   └── suite.yaml
├── courses/
│   ├── calculus-i/
│   ├── minimal/
│   ├── feature-showcase/
│   └── interactive-showcase/
├── fixtures/
│   ├── 1.2/
│   ├── archives/
│   ├── roundtrip/
│   ├── valid/
│   └── invalid/
├── versions/
│   ├── 1.0/
│   └── 1.2-rc.1/
├── site-src/
├── scripts/
└── docs/
```

## Validate the canonical corpus

Install the small development dependency set and run:

```bash
python3 -m pip install -r requirements-dev.txt
make check
```

Validate one package:

```bash
python3 scripts/check_conformance.py courses/feature-showcase
```

The repository runner checks all schema families, an executable trigger for
every standard diagnostic, all question and activity boundaries, directory and
archive packages, cross-field semantics, 1.0 compatibility, and deterministic
extension-preserving round trips. The normative requirements remain the
specification, schemas, fixtures, and error catalog together.

The current `mcf-npm`, `mcf-python`, and Theoria Core releases have not yet
adopted MCF 1.1. Their migration should be measured against this repository's
suite.

## Reference content

The Calculus I course contains 18 lessons across six chapters. It exercises the
course structure, rich content, assessments, metadata, and asset declarations.

The feature showcase is the compact 1.1 language demonstration. It includes all
nine question types, richer answer semantics, completion rules, a rubric, an
assignment, accessibility-aware assets, math, tables, and code.

## Specification publishing

Markdown is the normative editable source. The TeX and PDF editions are
reproducible publication artifacts:

```bash
./scripts/install-spec-toolchain.sh
export PATH="$PWD/.tools/bin:$PATH"
make spec
```

The exact Pandoc, Tectonic, TeX bundle, and binary checksum are declared in
`tools/spec-toolchain.env`. CI rebuilds both committed artifacts and fails if
they differ.

Build the same documentation site used by GitHub Pages:

```bash
python3 -m pip install -r requirements-site.txt
make site
```

The site build stages `spec/MCF.md` directly. There is no second maintained copy
of the 1.1 specification.

## Licensing

- Specification and authored course content: CC BY 4.0
- Schemas, conformance tooling, and repository utility files: MIT
- External linked media remains under its original owner's terms and is not
  redistributed here.
