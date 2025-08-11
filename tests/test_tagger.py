from datarefinery.pipeline import tag_records, to_spec_records


def test_tag_and_spec_filters_sections() -> None:
    rec = {
        "system_text": "Some text with TODO",
        "flags": {
            "sensitive": False,
            "placeholder_found": False,
            "too_short": False,
            "too_long": False,
        },
        "sections": ["ROLE", "UNKNOWN"],
    }
    tagged = list(tag_records([rec]))
    assert tagged[0]["flags"]["placeholder_found"] is True

    spec = list(to_spec_records(tagged))
    assert spec[0]["sections"] == ["ROLE"]

