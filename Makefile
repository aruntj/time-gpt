.PHONY setup: do.setup
.PHONY run: do.run

do.setup:
	uv run python -m scripts.setup

do.run:
	uv run python -m main