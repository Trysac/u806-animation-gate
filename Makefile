# Root entry point for the repository gate. `make ci` runs the same checks the factory and CI run.
.PHONY: ci

ci:
	uv run python scripts/check.py
