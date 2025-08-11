import json
from pathlib import Path

import jsonschema


def test_dataset_schema_validates_minimal_record(tmp_path: Path) -> None:
    schema = json.loads((Path("schema") / "dataset.schema.json").read_text(encoding="utf-8"))
    record = {
        "id": "x",
        "vendor": "local",
        "model_hint": "",
        "date": "2024-01-01",
        "source_path": "",
        "source_url": None,
        "license": "unknown",
        "system_text": "hello world",
        "tokens": 2,
        "sections": ["ROLE"],
        "capabilities": [],
        "domain": ["coding_assistant"],
        "style": ["terse"],
        "safety": [],
        "formatting": [],
        "flags": {
            "sensitive": False,
            "placeholder_found": False,
            "too_short": False,
            "too_long": False,
        },
        "hash": "abcd",
        "split": "train",
        "task_views": {"gen": "", "rewrite": "", "critique": ""},
    }
    jsonschema.validate(instance=record, schema=schema)

