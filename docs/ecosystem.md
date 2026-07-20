# MCF ecosystem

MCF 1.0 is the shared source contract at the center of the project. Each implementation reads or writes that contract while remaining free to choose its own language, interface, output format, storage model, and visual design.

```text
                              mcf-spec
                      MCF 1.0 source standard
                                  │
             ┌────────────────────┼────────────────────┐
             │                    │                    │
         mcf-npm             mcf-python          Theoria Core
             │                    │                    │
 TypeScript/Node compiler   Python compiler      Browser-only React PWA
 and static course reader  and static reader    reader, writer, and compiler
```

## Current implementations

### `mcf-npm`

The TypeScript/Node reference implementation provides validation, compilation, a programmatic API, and a generated offline static course reader. It is one implementation of MCF semantics; its emitted HTML, CSS, JavaScript, progress model, and navigation are not requirements of the standard.

Repository: [apv022/mcf-npm](https://github.com/apv022/mcf-npm)

### `mcf-python`

The independent Python implementation provides its own validation and compilation pipeline, packaging, tests, and parity tooling. Its purpose is to demonstrate that MCF is not tied to JavaScript or to one compiler codebase.

Repository: [apv022/mcf-python](https://github.com/apv022/mcf-python)

### Theoria Core

Theoria Core is a browser-only React application under active development. Its intended workflow includes:

- browsing and taking bundled MCF courses;
- storing learner progress locally in IndexedDB;
- visually authoring valid MCF courses;
- importing course folders and ZIP archives;
- validating and compiling through a browser-compatible MCF semantic layer;
- previewing and exporting MCF source and compiled course ZIPs;
- installation as a static PWA.

Theoria Core has no required server runtime, account system, cloud database, or cloud persistence. Those choices describe the current application architecture, not MCF itself.

The earlier `mcf-web` Flask plan has been superseded by Theoria Core for the current project.

## Interoperability expectation

The Calculus I source in this repository is intended to be processed by every conforming implementation. Visual differences are expected and desirable; semantic differences are not.

A conforming implementation should preserve:

- declared course, chapter, lesson, activity, and question ordering;
- stable identifiers;
- the meaning of all MCF 1.0 activity and question types;
- local asset paths and bytes;
- validation failures required by the specification.

Implementations may differ in:

- generated file layout;
- visual presentation;
- learner progress and persistence;
- offline behavior;
- navigation and accessibility patterns;
- installation and deployment model;
- compilation metadata and packaging.

## Authority

When implementation behavior conflicts with the normative MCF 1.0 specification, the specification and its conformance materials take precedence. Implementation documentation must not silently redefine the source format.
