.PHONY: check spec site

check:
	python3 scripts/check_conformance.py
	python3 scripts/check_spec_1_2.py

spec:
	./scripts/build-spec.sh

site:
	./scripts/build-site.sh
