.PHONY: dev test lint dry-run

dev:
	pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check .

dry-run:
	python -m jml --feed data/hr_feed.sample.csv --idp memory --dry-run
