# Conformance system

The conformance system consists of:

- versioned formal schemas;
- stable error and warning codes;
- valid and invalid directory packages;
- valid and invalid `.mcf.zip` archives;
- boundary cases for every question type and the activity evaluation matrix;
- MCF 1.0 compatibility packages; and
- deterministic writer and extension-preservation round trips.

Download the machine-readable catalogs:

- [Suite manifest](conformance-files/suite.yaml)
- [Diagnostic catalog](conformance-files/error-codes.yaml)
- [One executable trigger per diagnostic](conformance-files/diagnostic-cases.yaml)
- [Question boundary cases](conformance-files/question-cases.yaml)
- [Activity evaluation cases](conformance-files/activity-cases.yaml)
- [BCP 47 language cases](conformance-files/language-cases.yaml)
- [Relationship URL and archive-path cases](conformance-files/relationship-cases.yaml)
- [Asset alternate cases](conformance-files/asset-cases.yaml)
- [Restricted YAML profile cases](conformance-files/yaml-cases.yaml)
- [Rich-content YAML serialization cases](conformance-files/rich-content-cases.yaml)
- [Question-bank reference cases](conformance-files/question-reference-cases.yaml)
- [Capability declaration cases](conformance-files/capability-cases.yaml)

From a checkout:

```console
python3 -m pip install -r requirements-dev.txt
make check
```

The normative prose controls if a conflict is discovered between prose, a
schema, or a fixture.
