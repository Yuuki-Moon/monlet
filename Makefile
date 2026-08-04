# Makefile — the one command you need is `make check`.
#
# Every target uses .venv/bin/python EXPLICITLY rather than whatever `python3`
# happens to be on PATH. Two reasons:
#   1. This distro has PEP 668 active, so system Python refuses installs.
#   2. A target that silently runs the wrong interpreter produces a green
#      result that means nothing.

VENV    := .venv
PY      := $(VENV)/bin/python
PIP     := $(VENV)/bin/pip
RUFF    := $(VENV)/bin/ruff
PYTEST  := $(VENV)/bin/pytest

.PHONY: help check test lint format venv clean recover doctor

help:
	@echo "monlet — development commands"
	@echo ""
	@echo "  make doctor   Check this machine is set up right (new machine? start here)"
	@echo "  make venv     Create/refresh the virtualenv and install everything"
	@echo "  make check    Format, lint, and test. MUST be green before a commit."
	@echo "  make test     Run the tests only"
	@echo "  make lint     Run the linter only"
	@echo "  make format   Reformat the code"
	@echo "  make clean    Remove caches and build artefacts"
	@echo ""
	@echo "  Emergency display recovery:  monlet --recover"

# Create the venv and install the package in editable mode.
#
# `pip install -e .` matters more than it looks: the code lives in src/, so
# without an editable install `import monlet` fails in the tests. This is the
# classic src-layout trap and this line is what avoids it.
$(VENV)/bin/python:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

venv: $(VENV)/bin/python
	@echo "venv ready: $$($(PY) --version)"

# The one command. Format first so the linter doesn't complain about spacing
# the formatter would have fixed anyway.
check: venv
	@echo "=== format ==="
	$(RUFF) format src tests
	@echo "=== lint ==="
	$(RUFF) check src tests
	@echo "=== test ==="
	$(PYTEST)
	@echo ""
	@echo "check: PASSED"

test: venv
	$(PYTEST)

lint: venv
	$(RUFF) check src tests

format: venv
	$(RUFF) format src tests

clean:
	rm -rf .pytest_cache .ruff_cache build dist src/*.egg-info
	find . -type d -name __pycache__ -not -path "./.venv/*" -exec rm -rf {} +
	@echo "cleaned (the venv was left alone — use 'rm -rf .venv' to remove it)"

# Convenience passthrough. Works even if the venv is broken, which is the point.
recover:
	$(PY) -m monlet --recover

# "Is this machine ready?" — the first thing to run on a fresh checkout.
# Deliberately NOT a dependency of `check`: this is for a human onboarding a
# new machine, not for every CI run.
doctor:
	@./scripts/doctor.sh
