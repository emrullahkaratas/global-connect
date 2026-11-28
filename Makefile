.PHONY: install test lint probe check

install:
	pip install -e ".[dev]"

test:
	python -m pytest -q

lint:
	ruff check src tests scripts

probe:
	python scripts/probe.py

# Her gerçek testten önce
check: lint test
