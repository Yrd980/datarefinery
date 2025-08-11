from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List

from jsonschema import Draft202012Validator
import yaml


@dataclass
class RawItem:
    path: str
    text: str


def collect_inputs(input_dir: Path) -> Iterator[dict]:
    for path in sorted(Path(input_dir).rglob("*.txt")):
        text = path.read_text(encoding="utf-8")
        yield {"path": str(path), "text": text}


def parse_inputs(records: Iterable[dict]) -> Iterator[dict]:
    for i, rec in enumerate(records):
        yield {
            "id": f"raw-{i}",
            "vendor": "local",
            "model_hint": "",
            "date": "2024-01-01",
            "source_path": rec.get("path", ""),
            "source_url": None,
            "license": "unknown",
            "system_text": rec.get("text", ""),
            "tokens": max(0, len(rec.get("text", "").split())),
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
            "hash": "",
            "split": "train",
            "task_views": {
                "gen": rec.get("text", ""),
                "rewrite": rec.get("text", ""),
                "critique": "",
            },
        }


def normalize_records(records: Iterable[dict]) -> Iterator[dict]:
    for rec in records:
        text = rec.get("system_text", "").strip()
        rec = {**rec, "system_text": text}
        rec["tokens"] = max(0, len(text.split()))
        rec["flags"]["too_short"] = rec["tokens"] < 3
        rec["flags"]["too_long"] = rec["tokens"] > 4000
        body = json.dumps(rec, sort_keys=True, ensure_ascii=False)
        rec["hash"] = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
        yield rec


def tag_records(records: Iterable[dict]) -> Iterator[dict]:
    for rec in records:
        text = rec.get("system_text", "")
        rec = {**rec}
        rec["flags"]["placeholder_found"] = "TODO" in text or "TBD" in text
        yield rec


def to_spec_records(records: Iterable[dict]) -> Iterator[dict]:
    taxonomy_path = Path("schema/taxonomy.yaml")
    taxonomy = yaml.safe_load(taxonomy_path.read_text(encoding="utf-8"))
    valid_sections: List[str] = taxonomy["sections"]

    for rec in records:
        sections = rec.get("sections", [])
        rec = {**rec}
        rec["sections"] = [s for s in sections if s in valid_sections] or ["ROLE"]
        yield rec


def to_training_pairs(records: Iterable[dict]) -> Iterator[dict]:
    for rec in records:
        yield {
            "input": rec.get("task_views", {}).get("gen", ""),
            "output": rec.get("system_text", ""),
            "meta": {"id": rec.get("id"), "hash": rec.get("hash")},
        }


def pack_dataset(records: Iterable[dict]) -> Iterator[dict]:
    schema_path = Path("schema/dataset.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    for rec in records:
        # Put back into canonical shape before validating
        if "input" in rec and "output" in rec:
            # wrap training pair into canonical minimal record
            rec = {
                "id": rec.get("meta", {}).get("id", "pair"),
                "vendor": "local",
                "model_hint": "",
                "date": "2024-01-01",
                "source_path": "",
                "source_url": None,
                "license": "unknown",
                "system_text": rec.get("output", ""),
                "tokens": max(0, len(rec.get("output", "").split())),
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
                "hash": rec.get("meta", {}).get("hash", ""),
                "split": "train",
                "task_views": {
                    "gen": rec.get("input", ""),
                    "rewrite": rec.get("input", ""),
                    "critique": "",
                },
            }
        errors = sorted(validator.iter_errors(rec), key=lambda e: e.path)
        if errors:
            raise ValueError("Schema validation failed: " + "; ".join(err.message for err in errors))
        yield rec


