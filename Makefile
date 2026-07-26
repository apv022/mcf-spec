.PHONY: check spec site

check:
	python3 scripts/check_conformance.py

spec:
	./scripts/build-spec.sh

site:
	./scripts/build-site.sh
