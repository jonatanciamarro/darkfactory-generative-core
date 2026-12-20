"""Shift-Left TDD contracts for the dashboard operational DTOs (IMP-0013).

RED phase: ``readers`` still returns bare dict/list payloads for visual queues,
audio library, quarantine reports and audio items, and asset operations return
untyped dicts. These tests go GREEN once the frozen Pydantic v2 DTOs exist.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.dashboard import readers, schemas


# ---------------------------------------------------------------------------
# 1. DTO invariants
# ---------------------------------------------------------------------------


def test_operational_dtos_are_frozen_and_closed() -> None:
    item = schemas.AudioStemItem(
        name="a.mp3",
        url="/api/media/audio/a.mp3",
        size_kb=1.5,
        stem_type=schemas.StemType.VOICE,
    )
    with pytest.raises(ValidationError):
        item.stem_type = schemas.StemType.OST  # type: ignore[misc]

    with pytest.raises(ValidationError):
        schemas.AudioStemItem(
            name="a.mp3",
            url="u",
            size_kb=1.0,
            stem_type="voice",
            unexpected_field=1,  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        schemas.AudioStemItem(
            name="a",
            url="u",
            size_kb=1.0,
            stem_type="not-a-stem",  # type: ignore[arg-type]
        )


def test_asset_operation_status_is_closed_enum() -> None:
    assert {status.value for status in schemas.AssetOperationStatus} == {
        "success",
        "error",
        "not_found",
    }


# ---------------------------------------------------------------------------
# 2. Readers return typed payloads
# ---------------------------------------------------------------------------


def test_visual_queues_report_contract() -> None:
    report = readers.get_visual_queues()
    assert isinstance(report, schemas.VisualQueuesReport)
    assert isinstance(report.veo3_4k, schemas.VisualQueue)
    assert isinstance(report.omni_flash, schemas.VisualQueue)
    assert isinstance(report.runninghub_foley, schemas.FoleyQueue)

    payload = report.model_dump(mode="json")
    assert set(payload) == {"veo3_4k", "omni_flash", "runninghub_foley"}
    assert set(payload["veo3_4k"]) == {"total", "engine", "items"}
    assert set(payload["runninghub_foley"]) == {"total", "engine", "mmaudio", "whoosh"}


def test_audio_library_report_contract() -> None:
    report = readers.get_audio_library()
    assert isinstance(report, schemas.AudioLibraryReport)
    for stems in (report.voice, report.ost, report.foley, report.master):
        assert isinstance(stems, list)
        for stem in stems:
            assert isinstance(stem, schemas.AudioStemItem)
            assert isinstance(stem.stem_type, schemas.StemType)
    assert set(report.model_dump(mode="json")) == {"voice", "ost", "foley", "master"}


def test_quarantine_reports_contract() -> None:
    items = readers.get_quarantine_reports()
    assert isinstance(items, list)
    for item in items:
        assert isinstance(item, schemas.QuarantineReportItem)
        assert isinstance(item.data, dict)


def test_audio_items_contract(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(readers, "FINAL_AUDIO_DIR", tmp_path)
    (tmp_path / "narration.wav").write_bytes(b"RIFF")

    items = readers.get_audio_items()
    assert len(items) == 1
    item = items[0]
    assert isinstance(item, schemas.AudioItem)
    assert item.filename == "narration.wav"
    assert item.audio_url == "/api/audio/file/narration.wav"


# ---------------------------------------------------------------------------
# 3. Asset operations return typed results
# ---------------------------------------------------------------------------


def test_delete_episode_result_error_contract() -> None:
    result = readers.delete_episode_data("")
    assert isinstance(result, schemas.DeleteEpisodeResult)
    assert result.status is schemas.AssetOperationStatus.ERROR
    assert result.video_id is None
    assert result.deleted_files == []
    assert result.count == 0
    assert result.message == "video_id cannot be empty"


def test_delete_single_asset_result_contracts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    empty = readers.delete_single_asset("output", "")
    assert isinstance(empty, schemas.DeleteAssetResult)
    assert empty.status is schemas.AssetOperationStatus.ERROR

    invalid = readers.delete_single_asset("bogus", "x")
    assert invalid.status is schemas.AssetOperationStatus.ERROR
    assert "Invalid category" in (invalid.message or "")

    monkeypatch.setattr(readers, "DATA_DIR", tmp_path)
    monkeypatch.setattr(readers, "OUTPUT_DIR", tmp_path / "output")
    (tmp_path / "output").mkdir()

    missing = readers.delete_single_asset("output", "missing.mp4")
    assert missing.status is schemas.AssetOperationStatus.NOT_FOUND

    asset = tmp_path / "output" / "asset.mp4"
    asset.write_bytes(b"x")
    deleted = readers.delete_single_asset("output", "asset.mp4")
    assert deleted.status is schemas.AssetOperationStatus.SUCCESS
    assert deleted.deleted == str(asset)
    assert deleted.is_dir is False
    assert not asset.exists()
