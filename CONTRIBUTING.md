# Contributing

Normative MCF changes require:

1. a clear rationale and compatibility analysis;
2. updated normative specification text;
3. updated machine-readable schemas;
4. at least one canonical valid example;
5. invalid fixtures for each new rejection rule;
6. stable error-code additions where applicable;
7. implementation notes that do not bind the standard to one compiler; and
8. successful `make check`.

The Markdown specification is normative. Generated TeX and PDF editions must be
rebuilt with `make spec`; do not edit them independently.

MCF 1.1 supports namespaced extensions. Extensions cannot redefine core meaning.
Features with broad interoperable value should still be proposed as future core
fields rather than permanently hidden behind an extension.

Breaking changes require a new major version. A change advertised as additive
must preserve every valid older package accepted by the compatibility rules.
