# Working in this repository

MCF is a source format. This repository holds its specification, schemas, conformance cases, and example courses. No product code.

## Rules

- `spec/MCF.md` (1.1) and `versions/1.0` are published. Do not change their meaning. Proposals for errata go to `docs/audit-1.1.md`.
- `spec/MCF.tex` and `spec/MCF.pdf` are generated (`make spec`); never edit them.
- The candidate is `versions/1.2-rc.1/spec/MCF.md`. A normative change needs, in one commit: text, schema, a valid and an invalid case, the reference
  checker, and a line in `docs/design-1.2.md` if a decision changed. A new error code needs a case that triggers it.
- The text decides. If the reference checker behaves differently from the text, one of them has a bug: find out which.
- Write for an implementer who has only the text: exact fields, defaults, order, and formulas.
- Example courses must teach. No feature lists dressed up as lessons.
- Read `docs/HANDOFF.md` first; keep it short and current.

## Commands

```bash
python3 -m pip install -r requirements-dev.txt
make check                                                  # 1.0, 1.1, and the candidate suite; about 10 s
python3 scripts/check_conformance.py PATH                   # one package or archive, any version
python3 scripts/build_cases_1_2.py                          # regenerate JSON cases (pip install mpmath)
python3 scripts/generate_archive_fixtures.py                # regenerate ZIP fixtures (byte-reproducible)
python3 scripts/render_fallbacks.py courses/interactive-showcase
make site                                                   # needs requirements-site.txt
```

## Where things are

- `scripts/check_conformance.py`: 1.0/1.1 checker, package and archive walk, entry point.
- `scripts/mcf_expression.py`: the 1.2 expression language. `scripts/mcf12.py`: figures, runs, questions, lessons, features, 1.1 output.
  `scripts/suite12.py`: runs `conformance/1.2/suite.yaml`.
- `scripts/check_spec_1_2.py`: text, schemas, limits, codes, and reserved names agree; the largest limit cases.
- `docs/review-1.2.md`: review of the candidate, with what stands between it and a stable release.
- `conformance/1.2/README.md`: what each case file tests.
