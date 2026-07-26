.PHONY: check spec

check:
	python3 scripts/check_conformance.py

spec:
	./scripts/build-spec.sh
