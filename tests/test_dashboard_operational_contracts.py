"""Shift-Left TDD contracts for the dashboard operational DTOs (IMP-0013).

RED phase: ``readers`` still returns bare dict/list payloads for visual queues,
audio library, quarantine reports and audio items, and asset operations return
untyped dicts. These tests go GREEN once the frozen Pydantic v2 DTOs exist.
"""

from __future__ import annotations

import os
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
            stem_type="voice",  # type: ignore[arg-type]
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


class TestDeleteEpisodeCharacterization:
    """IMP-0025 slice 8: locks delete_episode_data behavior (exact sweep set
    across all directory groups and both glob patterns, dedup across aliased
    dirs, safety guard, symlink quirks, rmtree-failure appends, and daemon
    matching/saving semantics) before decomposition. All filesystem state
    lives under a monkeypatched DATA_DIR tree in tmp_path."""

    @staticmethod
    def _setup_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
        root = tmp_path / "data"
        for reldir in (
            "output",
            "final/videos",
            "subtitles",
            "processed/algorithm_packages",
            "processed/dispute_kits",
            "broll",
            "audio",
            "audio/mastered",
            "final/audio",
            "quarantine",
        ):
            (root / reldir).mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(readers, "DATA_DIR", root)
        monkeypatch.setattr(readers, "OUTPUT_DIR", root / "output")
        monkeypatch.setattr(readers, "FINAL_VIDEOS_DIR", root / "final" / "videos")
        monkeypatch.setattr(readers, "SUBTITLES_DIR", root / "subtitles")
        monkeypatch.setattr(readers, "ALGORITHM_PACKAGES_DIR", root / "processed" / "algorithm_packages")
        monkeypatch.setattr(readers, "DISPUTE_KITS_DIR", root / "processed" / "dispute_kits")
        monkeypatch.setattr(readers, "BROLL_DIR", root / "broll")
        monkeypatch.setattr(readers, "AUDIO_DIR", root / "audio")
        monkeypatch.setattr(readers, "AUDIO_MASTERED_DIR", root / "audio" / "mastered")
        monkeypatch.setattr(readers, "FINAL_AUDIO_DIR", root / "final" / "audio")
        monkeypatch.setattr(readers, "PROCESSED_DIR", root / "processed")
        monkeypatch.setattr(readers, "QUARANTINE_DIR", root / "quarantine")
        return root

    @staticmethod
    def _touch(path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        return path

    @staticmethod
    def _daemon(monkeypatch: pytest.MonkeyPatch, pending: list, completed: list):
        state = schemas.DaemonState(
            pending_approval_queue=list(pending), completed_episodes=list(completed)
        )
        saved: list = []
        monkeypatch.setattr(readers, "read_daemon_state", lambda: state)
        monkeypatch.setattr(readers, "save_daemon_state", lambda s: saved.append(s))
        return state, saved

    def test_whitespace_video_id_error_contract(self) -> None:
        result = readers.delete_episode_data("   ")
        assert result.status is schemas.AssetOperationStatus.ERROR
        assert result.video_id is None
        assert result.deleted_files == []
        assert result.count == 0
        assert result.message == "video_id cannot be empty"

    def test_full_sweep_exact_deleted_set_and_daemon_matching(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = self._setup_data(tmp_path, monkeypatch)
        files = [
            self._touch(root / "output" / "ep1_master.mp4"),
            self._touch(root / "final" / "videos" / "ep1_final.mp4"),
            self._touch(root / "subtitles" / "ep1.srt"),
            self._touch(root / "subtitles" / "ep1_notes.txt"),
            self._touch(root / "processed" / "algorithm_packages" / "ep1_pkg.json"),
            self._touch(root / "processed" / "algorithm_packages" / "ep1_pkg.txt"),
            self._touch(root / "processed" / "dispute_kits" / "ep1_kit.txt"),
            self._touch(root / "processed" / "dispute_kits" / "ep1_kit.md"),
            self._touch(root / "broll" / "ep1_broll.mp4"),
            self._touch(root / "audio" / "ep1_voice.mp3"),
            self._touch(root / "final" / "audio" / "ep1_ost.mp3"),
            self._touch(root / "audio" / "mastered" / "ep1_master.wav"),
            self._touch(root / "quarantine" / "ep1_bad.mp4"),
        ]
        ep_dir = root / "output" / "ep1_dir"
        ep_dir.mkdir()
        (ep_dir / "inner.txt").write_bytes(b"x")
        keeps = [
            self._touch(root / "output" / "other.mp4"),
            self._touch(root / "subtitles" / "other.srt"),
            self._touch(root / "audio" / "other.mp3"),
        ]
        _state, saved = self._daemon(
            monkeypatch,
            pending=[
                "ep1", "keep",
                {"video_id": "ep1"}, {"id": "ep1"},
                {"video_id": "keep", "id": "ep1"}, {"video_id": "keep"},
                42, None, {"other": 1},
            ],
            completed=[{"id": "ep1"}, "ep2", "ep1", {"video_id": "ep1"}],
        )

        result = readers.delete_episode_data(" ep1 ")

        assert result.status is schemas.AssetOperationStatus.SUCCESS
        assert result.video_id == "ep1"
        expected = {str(p) for p in files} | {str(ep_dir)}
        assert set(result.deleted_files) == expected
        assert len(result.deleted_files) == len(expected)  # aliased dirs dedup via seen
        assert result.count == len(expected)
        for p in files:
            assert not p.exists()
        assert not ep_dir.exists()
        for p in keeps:
            assert p.exists()
        assert len(saved) == 1
        assert saved[0].pending_approval_queue == [
            "keep", {"video_id": "keep"}, 42, None, {"other": 1},
        ]
        assert saved[0].completed_episodes == ["ep2"]

    def test_unsafe_path_outside_data_dir_is_skipped(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._setup_data(tmp_path, monkeypatch)
        outside = tmp_path / "outside"
        outside.mkdir()
        victim = self._touch(outside / "ep1_out.mp4")
        monkeypatch.setattr(readers, "OUTPUT_DIR", outside)
        _state, saved = self._daemon(monkeypatch, pending=["ep1"], completed=[])

        result = readers.delete_episode_data("ep1")

        assert result.status is schemas.AssetOperationStatus.SUCCESS
        assert victim.exists()
        assert result.deleted_files == []
        assert result.count == 0
        assert len(saved) == 1  # daemon cleanup still runs and saves

    def test_broken_symlink_is_never_removed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = self._setup_data(tmp_path, monkeypatch)
        link = root / "output" / "ep1_link.mp4"
        try:
            link.symlink_to(root / "output" / "missing_target.mp4")
        except OSError:
            pytest.skip("symlink creation not permitted on this platform")
        self._daemon(monkeypatch, pending=[], completed=[])

        result = readers.delete_episode_data("ep1")

        assert os.path.lexists(link)  # exists() is False for broken links: _remove returns early
        assert str(link) not in result.deleted_files

    def test_symlink_to_existing_target_unlinks_link_only(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = self._setup_data(tmp_path, monkeypatch)
        target = self._touch(root / "output" / "keep_target.mp4")
        link = root / "output" / "ep1_link.mp4"
        try:
            link.symlink_to(target)
        except OSError:
            pytest.skip("symlink creation not permitted on this platform")
        self._daemon(monkeypatch, pending=[], completed=[])

        result = readers.delete_episode_data("ep1")

        assert not os.path.lexists(link)
        assert target.exists()
        assert str(link) in result.deleted_files

    def test_directory_removal_failure_still_appends_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = self._setup_data(tmp_path, monkeypatch)
        ep_dir = root / "output" / "ep1_dir"
        ep_dir.mkdir()
        (ep_dir / "inner.txt").write_bytes(b"x")
        monkeypatch.setattr(readers.shutil, "rmtree", lambda *a, **k: None)
        self._daemon(monkeypatch, pending=[], completed=[])

        result = readers.delete_episode_data("ep1")

        assert ep_dir.exists()  # rmtree was a no-op: the directory remains...
        assert result.deleted_files == [str(ep_dir)]  # ...yet the path is reported deleted (quirk)
        assert result.count == 1

    def test_daemon_read_failure_is_swallowed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = self._setup_data(tmp_path, monkeypatch)
        victim = self._touch(root / "output" / "ep1_master.mp4")

        def _raise() -> None:
            raise RuntimeError("state corrupt")

        monkeypatch.setattr(readers, "read_daemon_state", _raise)
        saved: list = []
        monkeypatch.setattr(readers, "save_daemon_state", lambda s: saved.append(s))

        result = readers.delete_episode_data("ep1")

        assert result.status is schemas.AssetOperationStatus.SUCCESS
        assert not victim.exists()
        assert saved == []

    def test_daemon_state_saved_even_when_nothing_matches(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._setup_data(tmp_path, monkeypatch)
        _state, saved = self._daemon(monkeypatch, pending=["keep"], completed=["ep2"])

        result = readers.delete_episode_data("ep1")

        assert result.status is schemas.AssetOperationStatus.SUCCESS
        assert result.deleted_files == []
        assert result.count == 0
        assert len(saved) == 1
        assert saved[0].pending_approval_queue == ["keep"]
        assert saved[0].completed_episodes == ["ep2"]
