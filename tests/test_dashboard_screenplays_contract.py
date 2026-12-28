
import json
from pathlib import Path

from src.dashboard import readers, schemas


def test_get_screenplays_returns_typed_items(tmp_path: Path, monkeypatch) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "demo_nolan.json").write_text(json.dumps({
        "title": "T", "logline": "L", "scenes": [{"id":1}], "three_timelines": {"a":1}, "alternative_titles": ["X"]
    }), encoding="utf-8")
    monkeypatch.setattr(readers, "SCRIPTS_DIR", scripts)
    items = readers.get_screenplays()
    assert len(items) == 1
    assert isinstance(items[0], schemas.ScreenplayItem)
    assert items[0].title == "T"
    assert items[0]["filename"] == "demo_nolan.json"
