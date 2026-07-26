# MCF conformance fixtures

The canonical suite is declared in `conformance/suite.yaml`.

Valid cases include:

- the minimal and feature-showcase courses;
- the Calculus I reference course; and
- standalone module, lesson, question-bank, and asset-collection packages.

Invalid cases cover version, schema, path, grammar, identifier, answer-reference,
rubric, and extension failures. Each case declares one or more required
diagnostic codes. Implementations may report additional valid diagnostics.

Run the repository smoke runner with:

```bash
python3 scripts/check_conformance.py
```

Schemas catch local data shape. Fixtures also exercise semantic behavior that
cannot be expressed completely in JSON Schema.
