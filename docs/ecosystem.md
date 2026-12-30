# MCF ecosystem

MCF 1.1 is the shared source contract at the center of the project. Each
implementation reads or writes that contract while remaining free to choose its
own language, interface, output format, storage model, and visual design.

```text
                              mcf-spec
                      MCF source standard
                                  │
             ┌────────────────────┼────────────────────┐
             │                    │                    │
         mcf-npm             mcf-python          Theoria Core
             │                    │                    │
 TypeScript/Node compiler   Python compiler      Browser-only React PWA
 and static course reader  and static reader    reader, writer, and compiler
```

## Version compatibility

State of 2026-12-30. "Reads" means validates, and for a reader also shows. Nobody claims conformance to the candidate.

| Implementation | Branch, version | 1.0 | 1.1 | 1.2-rc.1 |
|---|---|---|---|---|
| mcf-go (Go library and compiler) | `master`, 0.3.1; `build/compiler`, 0.3.2, follows this text; both unreleased | reads | reads and writes | reads, evaluates, writes 1.1 from it; pages draw figures with the runtime of mcf-npm |
| mcf-npm (TypeScript) | `master`, 1.1.0; `mcf-1.2-candidate`, 1.2.0-rc.1, unreleased | reads | reads | only on the branch: reads, evaluates, interactive figures (its own runtime), writes 1.1 from it |
| mcf-python | `master`, 1.1.0; `mcf-1.2-candidate`, 1.2.0rc1, unreleased | reads | reads | only on the branch: reads, evaluates, pages draw figures with the runtime of mcf-npm, writes 1.1 from it |
| Theoria, hosted | live: `master`, uses mcf-npm 1.1.0; `feature/mcf-1.2`, uses mcf-npm 1.2.0-rc.1, not deployed | no | reads | only on the branch: reads and shows with interactive figures, writes in the Studio |
| Theoria for Sol | `feature/mcf-1.2`; uses mcf-go at `d30cea2` and the runtime of mcf-npm; not released | reads | reads | reads and shows with interactive figures |

The branches of mcf-go, mcf-npm, and mcf-python follow commit `ce1e649` of this repository and pass every case of the suite that applies to them. Theoria's
branch uses builds from just before that commit; they differ from it only in some codes for faulty lessons and in details of 1.1 output,
and mcf-go at `d30cea2` also computes wrongly on ARM64 (0.1 * 0.1 is undefined there), which 0.3.1 of `master` and 0.3.2 correct.

### `mcf-npm`

The TypeScript/Node implementation provides validation, compilation,
a programmatic API, and a generated offline static course reader.
Its emitted HTML, CSS, JavaScript, progress model, and navigation are not
requirements of the standard.

Repository: [apv022/mcf-npm](https://github.com/apv022/mcf-npm)

### `mcf-python`

The independent Python implementation provides validation and compilation,
packaging, tests, and parity tooling. It demonstrates that MCF is
not tied to JavaScript or one compiler codebase.

Repository: [apv022/mcf-python](https://github.com/apv022/mcf-python)

### Theoria Core

Theoria Core is a built, fully client-side React PWA prototype—not merely a
plan. It currently provides:

- bundled-course discovery and study;
- browser-local progress and authored work in IndexedDB;
- visual course and lesson authoring;
- folder, multi-file, and bounded ZIP import;
- browser-side validation and compilation in a Web Worker;
- source and compiled ZIP export;
- offline application-shell and bundled-content caching; and
- production static output with desktop and mobile browser tests.

It has no required server runtime, account system, cloud database, or cloud
persistence. Remote media still requires a network connection, and client-visible
assessment answers are suitable for self-study rather than secure examinations.

Theoria Core has not yet adopted the complete 1.1 contract. Supporting its new
package kinds, questions, rubrics, completion rules, and metadata is separate
implementation work.

Repository: [apv022/theoria-core](https://github.com/apv022/theoria-core)

## Interoperability expectation

A conforming implementation preserves:

- declared package, chapter, lesson, activity, and question ordering;
- stable identifiers and package relationships;
- all core activity, question, scoring, rubric, and completion semantics;
- asset paths, bytes, attribution, and accessibility relationships;
- optional unknown extensions during lossless editing; and
- validation failures and codes required by the conformance materials.

Implementations may differ in:

- generated file layout and visual presentation;
- learner progress and persistence;
- feedback timing and navigation;
- offline and installation behavior;
- accessibility design beyond portable source metadata;
- compilation metadata and output packaging; and
- operational integrations.

## Authority

When implementation behavior conflicts with the applicable normative MCF
specification, the specification and conformance materials take precedence.
Implementation documentation must not silently redefine source meaning.
