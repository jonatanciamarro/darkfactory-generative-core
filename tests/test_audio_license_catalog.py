"""TDD fatia 9 - local audio license catalog + manifest (ADR-027)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.video.audio_license_catalog import (
    append_audio_license_catalog,
    load_license_overrides,
    scan_audio_license_catalog,
)
from src.video.media_manifest import LicenseType, compute_file_sha256


def _write_audio(path: Path, payload: bytes = b"fake-audio") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def _write_overrides(path: Path, rules: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"rules": rules}), encoding="utf-8")
    return path


def test_scan_accepts_only_files_with_matching_license_rule(tmp_path: Path) -> None:
    licensed = _write_audio(
        tmp_path / "data" / "sfx" / "generated_foley" / "whoosh.wav"
    )
    _write_audio(tmp_path / "data" / "sfx" / "unknown_pack" / "mystery.mp3")
    overrides = _write_overrides(
        tmp_path / "license_overrides.json",
        [
            {
                "path_glob": "data/sfx/generated_foley/**",
                "source_name": "darkfactory_generated_foley",
                "source_url": "local://darkfactory/generated_foley",
                "license_type": "cc0",
                "attribution": "DarkFactory procedural foley",
            }
        ],
    )

    report = scan_audio_license_catalog(
        [tmp_path / "data" / "sfx"],
        overrides,
        project_root=tmp_path,
    )

    assert len(report.accepted) == 1
    entry = report.accepted[0]
    assert entry.kind == "sfx"
    assert entry.license.license_type == LicenseType.CC0
    assert entry.license.source_name == "darkfactory_generated_foley"
    assert entry.sha256 == compute_file_sha256(licensed)
    assert entry.local_path.as_posix() == "data/sfx/generated_foley/whoosh.wav"
    assert "local_audio" in entry.tags

    assert len(report.rejected) == 1
    assert report.rejected[0].relative_path == "data/sfx/unknown_pack/mystery.mp3"
    assert report.rejected[0].reason == "missing_license_override"


def test_scan_classifies_music_by_rule_kind(tmp_path: Path) -> None:
    _write_audio(tmp_path / "data" / "music" / "theme.flac", b"theme")
    overrides = _write_overrides(
        tmp_path / "license_overrides.json",
        [
            {
                "path_glob": "data/music/**",
                "kind": "music",
                "source_name": "example_cc_library",
                "source_url": "https://example.org/music/theme",
                "license_type": "cc_by",
                "attribution": "Example Artist",
            }
        ],
    )

    report = scan_audio_license_catalog(
        [tmp_path / "data" / "music"],
        overrides,
        project_root=tmp_path,
    )

    assert len(report.accepted) == 1
    assert report.accepted[0].kind == "music"
    assert report.accepted[0].license.license_type == LicenseType.CC_BY
    assert report.accepted[0].license.attribution == "Example Artist"


def test_first_matching_rule_wins(tmp_path: Path) -> None:
    _write_audio(tmp_path / "data" / "sfx" / "a.wav")
    overrides = _write_overrides(
        tmp_path / "license_overrides.json",
        [
            {
                "path_glob": "data/sfx/**",
                "source_name": "first_source",
                "source_url": "https://example.org/first",
                "license_type": "cc0",
            },
            {
                "path_glob": "data/sfx/**",
                "source_name": "second_source",
                "source_url": "https://example.org/second",
                "license_type": "royalty_free",
            },
        ],
    )

    report = scan_audio_license_catalog(
        [tmp_path / "data" / "sfx"],
        overrides,
        project_root=tmp_path,
    )

    assert report.accepted[0].license.source_name == "first_source"
    assert report.accepted[0].license.license_type == LicenseType.CC0


def test_load_license_overrides_rejects_malformed_inputs(tmp_path: Path) -> None:
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not-json", encoding="utf-8")
    with pytest.raises(ValueError):
        load_license_overrides(bad_json)

    bad_license = _write_overrides(
        tmp_path / "bad_license.json",
        [
            {
                "path_glob": "data/sfx/**",
                "source_name": "someone",
                "source_url": "https://example.org/x",
                "license_type": "all_rights_reserved",
            }
        ],
    )
    with pytest.raises(ValueError):
        load_license_overrides(bad_license)

    insecure = _write_overrides(
        tmp_path / "insecure.json",
        [
            {
                "path_glob": "data/sfx/**",
                "source_name": "someone",
                "source_url": "http://example.org/x",
                "license_type": "cc0",
            }
        ],
    )
    with pytest.raises(ValueError):
        load_license_overrides(insecure)


def test_scan_missing_root_is_safe_noop(tmp_path: Path) -> None:
    overrides = _write_overrides(tmp_path / "license_overrides.json", [])

    report = scan_audio_license_catalog(
        [tmp_path / "data" / "does_not_exist"],
        overrides,
        project_root=tmp_path,
    )

    assert report.accepted == []
    assert report.rejected == []


def test_append_audio_license_catalog_writes_manifest_entries(tmp_path: Path) -> None:
    _write_audio(tmp_path / "data" / "sfx" / "hit.wav", b"hit")
    overrides = _write_overrides(
        tmp_path / "license_overrides.json",
        [
            {
                "path_glob": "data/sfx/**",
                "source_name": "local_pack",
                "source_url": "local://darkfactory/local_pack",
                "license_type": "local_owned",
            }
        ],
    )
    report = scan_audio_license_catalog(
        [tmp_path / "data" / "sfx"],
        overrides,
        project_root=tmp_path,
    )
    manifest_path = tmp_path / "data" / "processed" / "audio_license_manifest.json"

    written = append_audio_license_catalog(report, manifest_path)

    assert written == 1
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data[0]["kind"] == "sfx"
    assert data[0]["license"]["source_name"] == "local_pack"
    assert data[0]["license"]["license_type"] == "local_owned"
    assert data[0]["local_path"] == "data/sfx/hit.wav"
