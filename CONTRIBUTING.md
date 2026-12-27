# Contributing

Normative MCF changes require:

1. a clear rationale and compatibility analysis;
2. updated normative specification text;
3. updated machine-readable schemas;
4. at least one canonical valid example;
5. invalid fixtures for each new rejection rule;
6. stable error-code additions where applicable;
7. implementation notes that do not bind the standard to one compiler; and
8. an executable diagnostic trigger for every new diagnostic;
9. successful `make check`; and
10. a clean pinned-toolchain rebuild with `make spec`.

The Markdown specification is normative. Generated TeX and PDF editions must be
rebuilt with the versions in `tools/spec-toolchain.env`; do not edit them
independently. The documentation site stages `spec/MCF.md` during `make site`,
so a second specification copy must not be added under `site-src/`.

Work on the 1.2 candidate changes `versions/1.2-rc.1/spec/MCF.md`, `schemas/1.2`,
`conformance/1.2`, `scripts/mcf12.py`, and `docs/design-1.2.md` together. The 1.1
files stay as they are. Rebuild generated cases with
`python3 scripts/build_cases_1_2.py` (needs `mpmath`).

MCF 1.1 supports namespaced extensions. Extensions cannot redefine core meaning.
Features with broad interoperable value should still be proposed as future core
fields rather than permanently hidden behind an extension.

Breaking changes require a new major version. A change advertised as additive
must preserve every valid older package accepted by the compatibility rules.
