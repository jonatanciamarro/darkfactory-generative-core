"""Tests for licensed audio candidate selection (ADR-027 fatia 11)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.video.audio_license_catalog import select_licensed_audio_candidate


def _write_sidecar(path: Path, rules: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"rules": rules}, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def test_selects_first_existing_licensed_candidate(tmp_path: Path) -> None:
    allowed = tmp_path / "data" / "sfx" / "ok.wav"
    allowed.parent.mkdir(parents=True, exist_ok=True)
    allowed.write_bytes(b"RIFF")
    blocked = tmp_path / "data" / "sfx" / "blocked.wav"
    blocked.write_bytes(b"RIFF")
    sidecar = tmp_path / "overrides.json"
    _write_sidecar(
        sidecar,
        [
            {
                "path_glob": "data/sfx/ok.wav",
                "kind": "sfx",
                "source_name": "local",
                "source_url": "local://user-declared/sfx",
                "license_type": "local_owned",
                "attribution": "declared",
            }
        ],
    )

    selected = select_licensed_audio_candidate(
        [blocked, allowed],
        sidecar,
        kind="sfx",
        project_root=tmp_path,
    )

    assert selected == allowed.resolve()


def test_returns_none_when_no_candidate_is_licensed(tmp_path: Path) -> None:
    blocked = tmp_path / "data" / "sfx" / "blocked.wav"
    blocked.parent.mkdir(parents=True, exist_ok=True)
    blocked.write_bytes(b"RIFF")
    sidecar = tmp_path / "overrides.json"
    _write_sidecar(sidecar, [])

    selected = select_licensed_audio_candidate(
        [blocked], sidecar, project_root=tmp_path
    )
    assert selected is None


def test_required_raises_when_no_candidate_is_licensed(tmp_path: Path) -> None:
    blocked = tmp_path / "data" / "sfx" / "blocked.wav"
    blocked.parent.mkdir(parents=True, exist_ok=True)
    blocked.write_bytes(b"RIFF")
    sidecar = tmp_path / "overrides.json"
    _write_sidecar(sidecar, [])

    with pytest.raises(ValueError, match="No licensed audio candidate"):
        select_licensed_audio_candidate(
            [blocked], sidecar, required=True, project_root=tmp_path
        )


def test_required_raises_when_sidecar_missing(tmp_path: Path) -> None:
    candidate = tmp_path / "data" / "sfx" / "ok.wav"
    candidate.parent.mkdir(parents=True, exist_ok=True)
    candidate.write_bytes(b"RIFF")

    with pytest.raises(ValueError, match="Cannot read license overrides"):
        select_licensed_audio_candidate(
            [candidate], tmp_path / "missing.json", required=True, project_root=tmp_path
        )
from src.audio_mixer_master import AudioMixerMaster


def test_discover_stems_prefers_licensed_music_and_sfx(tmp_path: Path) -> None:
    # Arrange fake project-like layout
    raw = tmp_path / "data" / "audio" / "raw"
    raw.mkdir(parents=True)
    licensed_ost = raw / "ost_theme_cold_war.mp3"
    licensed_ost.write_bytes(b"mp3")
    unlicensed_foley = raw / "foley_mmaudio.wav"
    unlicensed_foley.write_bytes(b"wav")
    licensed_foley = raw / "runninghub_sfx.wav"
    licensed_foley.write_bytes(b"wav")
    sidecar = tmp_path / "data" / "audio" / "license_overrides.json"
    _write_sidecar(
        sidecar,
        [
            {
                "path_glob": "data/audio/raw/ost_theme_cold_war.mp3",
                "kind": "music",
                "source_name": "local",
                "source_url": "local://user-declared/music",
                "license_type": "local_owned",
                "attribution": "declared",
            },
            {
                "path_glob": "data/audio/raw/runninghub_sfx.wav",
                "kind": "sfx",
                "source_name": "local",
                "source_url": "local://user-declared/sfx",
                "license_type": "local_owned",
                "attribution": "declared",
            },
        ],
    )

    mixer = AudioMixerMaster.__new__(AudioMixerMaster)
    # Patch module paths used by discover_stems
    import src.audio_mixer_master as mm
    old_raw, old_audio, old_mastered, old_root = mm.RAW_AUDIO_DIR, mm.AUDIO_DIR, mm.MASTERED_DIR, mm.PROJECT_ROOT
    mm.RAW_AUDIO_DIR = raw
    mm.AUDIO_DIR = tmp_path / "data" / "audio"
    mm.MASTERED_DIR = mm.AUDIO_DIR / "mastered"
    mm.PROJECT_ROOT = tmp_path
    try:
        stems = mixer.discover_stems(license_overrides_path=sidecar, require_licensed_audio=False)
    finally:
        mm.RAW_AUDIO_DIR, mm.AUDIO_DIR, mm.MASTERED_DIR, mm.PROJECT_ROOT = old_raw, old_audio, old_mastered, old_root

    assert stems["ost"] == licensed_ost.resolve()
    assert stems["foley"] == licensed_foley.resolve()
