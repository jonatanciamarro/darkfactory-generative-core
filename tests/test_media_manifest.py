"""TDD RED fatia 3 - media license manifest contracts (ADR-027)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.video.media_manifest import (
    LicenseType,
    MediaAssetManifest,
    MediaLicenseRef,
    ZeroQuotaProfile,
)


def test_license_ref_requires_explicit_license() -> None:
    ref = MediaLicenseRef(
        source_name="wikimedia_commons",
        source_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
        license_type=LicenseType.PUBLIC_DOMAIN,
        attribution="Example Author",
    )
    assert ref.license_type == LicenseType.PUBLIC_DOMAIN
    assert ref.source_name == "wikimedia_commons"


def test_license_ref_rejects_unknown_license() -> None:
    with pytest.raises(ValidationError):
        MediaLicenseRef(
            source_name="random_site",
            source_url="https://example.com/x.jpg",
            license_type="not_a_license",  # type: ignore[arg-type]
        )


def test_media_asset_manifest_requires_license_and_hash() -> None:
    manifest = MediaAssetManifest(
        asset_id="asset-001",
        kind="image",
        local_path=Path("data/broll/example.jpg"),
        sha256="a" * 64,
        license=MediaLicenseRef(
            source_name="pexels",
            source_url="https://www.pexels.com/photo/1/",
            license_type=LicenseType.ROYALTY_FREE,
            attribution="Pexels",
        ),
    )
    assert manifest.kind == "image"
    assert manifest.license.license_type == LicenseType.ROYALTY_FREE


def test_manifest_rejects_empty_sha256() -> None:
    with pytest.raises(ValidationError):
        MediaAssetManifest(
            asset_id="asset-002",
            kind="video",
            local_path=Path("data/broll/v.mp4"),
            sha256="",
            license=MediaLicenseRef(
                source_name="archive_org",
                source_url="https://archive.org/details/x",
                license_type=LicenseType.PUBLIC_DOMAIN,
            ),
        )


def test_zero_quota_profile_contract_blocks_premium() -> None:
    profile = ZeroQuotaProfile()
    assert profile.profile.value == "zero_quota"
    assert profile.allow_ai_video is False
    assert profile.allow_flow_music is False
    assert profile.allow_suno is False
    assert profile.allow_runninghub is False
    assert profile.allow_kaggle_hero is True
    assert profile.require_license_manifest is True
