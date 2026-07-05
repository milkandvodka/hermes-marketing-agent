from cwt_marketing.storage import read_json, slugify, write_json, write_markdown


def test_atomic_json_round_trip(tmp_path) -> None:
    path = write_json(tmp_path / "nested" / "output.json", {"hello": "world"})
    assert read_json(path) == {"hello": "world"}


def test_markdown_is_obsidian_compatible(tmp_path) -> None:
    path = write_markdown(
        tmp_path / "Report.md",
        "Report",
        "Body",
        {"type": "report", "tags": ["cwt-marketing", "test"]},
    )
    content = path.read_text(encoding="utf-8")
    assert content.startswith("---\n")
    assert "# Report" in content
    assert "  - cwt-marketing" in content
    assert slugify("CWT: Ad Test!") == "cwt-ad-test"
