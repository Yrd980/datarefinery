.PHONY: install precommit hooks lint test clean collect parse normalize tag spec pairs pack all

VENV?=.venv
PY?=python

install:
	$(PY) -m venv $(VENV)
	. $(VENV)/bin/activate; pip install -U pip
	. $(VENV)/bin/activate; pip install -e .[dev]
	. $(VENV)/bin/activate; pre-commit install

precommit:
	. $(VENV)/bin/activate; pre-commit run --all-files

hooks: precommit

lint:
	. $(VENV)/bin/activate; ruff check . --fix
	. $(VENV)/bin/activate; isort .
	. $(VENV)/bin/activate; black .

test:
	. $(VENV)/bin/activate; pytest -q

collect:
	. $(VENV)/bin/activate; datarefinery collect examples/input > examples/collected.jsonl

parse:
	. $(VENV)/bin/activate; datarefinery parse examples/collected.jsonl > examples/parsed.jsonl

normalize:
	. $(VENV)/bin/activate; datarefinery normalize examples/parsed.jsonl > examples/normalized.jsonl

tag:
	. $(VENV)/bin/activate; datarefinery tag examples/normalized.jsonl > examples/tagged.jsonl

spec:
	. $(VENV)/bin/activate; datarefinery spec examples/tagged.jsonl > examples/spec.jsonl

pairs:
	. $(VENV)/bin/activate; datarefinery pairs examples/spec.jsonl > examples/pairs.jsonl

pack:
	. $(VENV)/bin/activate; datarefinery pack examples/pairs.jsonl > examples/dataset.jsonl

all: collect parse normalize tag spec pairs pack

clean:
	rm -rf $(VENV) *.egg-info build dist .pytest_cache .ruff_cache .mypy_cache examples/*.jsonl

