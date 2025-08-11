.PHONY: all clean test collect parse normalize tag spec pairs qc

PYTHON = python3
SCRIPTS_DIR = scripts
BUILD_DIR = build
DATA_DIR = data
CARDS_DIR = cards

all: test collect parse normalize tag spec pairs qc

clean:
	rm -rf $(BUILD_DIR)/* $(DATA_DIR)/* $(CARDS_DIR)/* manifest.yaml

test:
	pytest -q tests/

collect:
	$(PYTHON) $(SCRIPTS_DIR)/00_collect.py

parse:
	$(PYTHON) $(SCRIPTS_DIR)/10_parse.py

normalize:
	$(PYTHON) $(SCRIPTS_DIR)/20_normalize.py

tag:
	$(PYTHON) $(SCRIPTS_DIR)/30_tag.py

spec:
	$(PYTHON) $(SCRIPTS_DIR)/40_spec.py

pairs:
	$(PYTHON) $(SCRIPTS_DIR)/50_pairs.py

qc:
	$(PYTHON) $(SCRIPTS_DIR)/60_qc_split_pack.py