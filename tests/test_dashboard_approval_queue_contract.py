
from pathlib import Path

from src.dashboard import readers, schemas


def test_get_approval_queue_returns_typed_items(tmp_path: Path, monkeypatch) -> None:
    out = tmp_path / "output"
    out.mkdir()
    (out / "ep1.mp4").write_bytes(b"0" * 1024)
    monkeypatch.setattr(readers, "OUTPUT_DIR", out)
    monkeypatch.setattr(readers, "ALGORITHM_PACKAGES_DIR", tmp_path / "nope")
    monkeypatch.setattr(readers, "DISPUTE_KITS_DIR", tmp_path / "nope2")
    monkeypatch.setattr(readers, "SUBTITLES_DIR", tmp_path / "nope3")
    monkeypatch.setattr(readers, "BROLL_DIR", tmp_path / "nope4")
    items = readers.get_approval_queue()
    assert len(items) == 1
    assert isinstance(items[0], schemas.ApprovalQueueItem)
    assert items[0].video_id == "ep1"
    assert items[0]["status"] == "waiting_approval"
