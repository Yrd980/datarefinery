from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Iterable

from .pipeline import (
    collect_inputs,
    normalize_records,
    parse_inputs,
    tag_records,
    to_spec_records,
    to_training_pairs,
    pack_dataset,
)


def _read_jsonl(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            yield json.loads(line)


def _write_jsonl(path: Path, records: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser("datarefinery")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_collect = sub.add_parser("collect", help="Collect raw files from a directory into jsonl")
    p_collect.add_argument("input_dir", type=Path)

    p_parse = sub.add_parser("parse", help="Parse collected jsonl")
    p_parse.add_argument("input", type=Path)

    p_norm = sub.add_parser("normalize", help="Normalize parsed jsonl")
    p_norm.add_argument("input", type=Path)

    p_tag = sub.add_parser("tag", help="Tag normalized jsonl")
    p_tag.add_argument("input", type=Path)

    p_spec = sub.add_parser("spec", help="Convert tagged to spec records")
    p_spec.add_argument("input", type=Path)

    p_pairs = sub.add_parser("pairs", help="Create training pairs from spec records")
    p_pairs.add_argument("input", type=Path)

    p_pack = sub.add_parser("pack", help="Validate and pack into dataset jsonl")
    p_pack.add_argument("input", type=Path)

    args = parser.parse_args(argv)

    if args.cmd == "collect":
        records = collect_inputs(args.input_dir)
        _write_jsonl(Path("examples/collected.jsonl"), records)
        return 0

    if args.cmd == "parse":
        records = _read_jsonl(args.input)
        _write_jsonl(Path("examples/parsed.jsonl"), parse_inputs(records))
        return 0

    if args.cmd == "normalize":
        records = _read_jsonl(args.input)
        _write_jsonl(Path("examples/normalized.jsonl"), normalize_records(records))
        return 0

    if args.cmd == "tag":
        records = _read_jsonl(args.input)
        _write_jsonl(Path("examples/tagged.jsonl"), tag_records(records))
        return 0

    if args.cmd == "spec":
        records = _read_jsonl(args.input)
        _write_jsonl(Path("examples/spec.jsonl"), to_spec_records(records))
        return 0

    if args.cmd == "pairs":
        records = _read_jsonl(args.input)
        _write_jsonl(Path("examples/pairs.jsonl"), to_training_pairs(records))
        return 0

    if args.cmd == "pack":
        records = _read_jsonl(args.input)
        _write_jsonl(Path("examples/dataset.jsonl"), pack_dataset(records))
        return 0

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())


