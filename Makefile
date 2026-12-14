PYTHON ?= python3
VENV   ?= .venv
PY     := $(VENV)/bin/python

.PHONY: help venv install check lint format test test-emulator inspect inspect-cli run clean

help:
	@echo "Targets: venv install check format test test-emulator inspect inspect-cli run clean"

venv:
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --upgrade pip

install: venv
	$(PY) -m pip install -e '.[dev]'

lint:
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

check: lint test

format:
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

test:
	$(PY) -m pytest

# Needs a running AAOS emulator (or device) visible to `adb devices`.
test-emulator:
	$(PY) -m pytest --emulator tests/emulator

# MCP Inspector (Node.js needed on the developer machine only; downloads the npm package).
# The --cli form was run with Inspector 2.18.0 on 2026-12-14. The browser UI form
# below uses the same argument order but was not opened in that session (VERIFY).
inspect:
	npx -y @modelcontextprotocol/inspector $(abspath $(PY)) -m aaos_adb_mcp

inspect-cli:
	npx -y @modelcontextprotocol/inspector --cli $(abspath $(PY)) -m aaos_adb_mcp --method tools/list

run:
	$(PY) -m aaos_adb_mcp

clean:
	rm -rf build dist .pytest_cache .ruff_cache src/*.egg-info
