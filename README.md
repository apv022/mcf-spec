# MCF — Modular Curriculum Format

MCF is an open, human-readable source format for portable courses. It defines how course structure, lessons, educational activities, questions, and local assets are represented without binding that content to a particular compiler, learning platform, runtime, or visual design.

This repository is the canonical home of:

- the **MCF 1.0 specification** in Markdown and PDF;
- machine-readable schemas and conformance fixtures;
- a comprehensive **Calculus I** reference course;
- minimal and feature-focused example courses for implementation authors.

## Start here

- [MCF 1.0 specification](spec/MCF-1.0.md)
- [MCF 1.0 PDF](spec/MCF-1.0.pdf)
- [Course authoring quick start](docs/course-authoring.md)
- [MCF ecosystem and implementation boundaries](docs/ecosystem.md)
- [Conformance fixtures](fixtures/README.md)

## Ecosystem

| Project | Role | Status |
|---|---|---|
| `mcf-spec` | Canonical standard, schemas, fixtures, examples, and reference courses | MCF 1.0 current |
| [`mcf-npm`](https://github.com/apv022/mcf-npm) | TypeScript/Node reference compiler and offline static course reader | Implemented |
| [`mcf-python`](https://github.com/apv022/mcf-python) | Independent Python compiler with validation, static compilation, and parity tooling | Implemented |
| Theoria Core | Browser-only React PWA for studying, authoring, importing, validating, compiling, previewing, and exporting MCF courses | In active development |

The specification controls the **source contract**. Implementations control their own rendering, storage, navigation, progress tracking, packaging, and presentation behavior.

Theoria Core is an MCF reader and writer, not part of the MCF standard itself. Its browser storage, PWA behavior, authoring interface, and compiled theme are implementation choices.

## Repository layout

```text
mcf-spec/
├── spec/
│   ├── MCF-1.0.md
│   └── MCF-1.0.pdf
├── schemas/
├── courses/
│   ├── calculus-i/
│   ├── minimal/
│   └── feature-showcase/
├── fixtures/
│   └── invalid/
└── docs/
```

## Validate and compile the courses

Using the Node reference compiler:

```bash
npx mcf-npm validate courses/calculus-i
npx mcf-npm compile courses/calculus-i --output ./compiled-courses
```

During local development of `mcf-npm`:

```bash
node ../mcf-npm/dist/src/cli.js validate courses/calculus-i
node ../mcf-npm/dist/src/cli.js compile courses/calculus-i --output ./compiled-courses
```

The same source courses are also intended to validate and compile through `mcf-python` and to import into Theoria Core. Consult each implementation repository for its current installation and CLI instructions.

## Calculus I reference course

The reference course contains 18 lessons across six chapters:

1. Functions and models
2. Limits and continuity
3. Derivatives
4. Applications of derivatives
5. Integrals
6. Applications and synthesis

It exercises notes, practice, assessments, all six MCF 1.0 question types, essay completion requirements, LaTeX, tables, code blocks, local images, links, and a YouTube provider reference.

## Status and scope

MCF 1.0 is the current stable major version of the source-format standard. Current implementation work does not change the normative format unless the specification, schemas, and conformance fixtures are deliberately revised together.

Labs, simulations, interactive diagrams, coding sandboxes, speech activities, music-specific activities, and a vendor-extension mechanism are intentionally deferred to a future specification version.

## Licensing

- Specification and authored course content: CC BY 4.0
- JSON schemas and repository utility files: MIT
- External linked media remains under its original owner’s terms and is not redistributed here.
