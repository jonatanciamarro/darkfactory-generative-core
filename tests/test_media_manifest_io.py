"""TDD fatia 3b - manifest append/write helpers (ADR-027)."""

from __future__ import annotations

import json
from pathlib import Path

from src.video.media_manifest import (
    LicenseType,
    MediaAssetManifest,
    MediaLicenseRef,
    append_manifest_entry,
    compute_file_sha256,
)


def test_compute_file_sha256(tmp_path: Path) -> None:
    p = tmp_path / "x.bin"
    p.write_bytes(b"hello")
    h = compute_file_sha256(p)
    assert len(h) == 64
    assert h == compute_file_sha256(p)


def test_append_manifest_entry_creates_and_appends(tmp_path: Path) -> None:
    manifest_path = tmp_path / "media_manifest.json"
    entry = MediaAssetManifest(
        asset_id="asset-001",
        kind="image",
        local_path=Path("data/broll/example.jpg"),
        sha256="b" * 64,
        license=MediaLicenseRef(
            source_name="wikimedia_commons",
            source_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
            license_type=LicenseType.PUBLIC_DOMAIN,
        ),
    )
    append_manifest_entry(manifest_path, entry)
    append_manifest_entry(manifest_path, entry.model_copy(update={"asset_id": "asset-002"}))

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["asset_id"] == "asset-001"
    assert data[1]["asset_id"] == "asset-002"
    assert data[0]["license"]["license_type"] == "public_domain"
