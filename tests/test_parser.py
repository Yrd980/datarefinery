from pathlib import Path

from datarefinery.pipeline import parse_inputs, normalize_records


def test_parse_and_normalize_roundtrip(tmp_path: Path) -> None:
    raw = [{"path": str(tmp_path / "a.txt"), "text": "Hello world this is a test"}]
    parsed = list(parse_inputs(raw))
    assert parsed and parsed[0]["id"].startswith("raw-")

    normalized = list(normalize_records(parsed))
    assert normalized[0]["tokens"] >= 5
    assert normalized[0]["hash"]

