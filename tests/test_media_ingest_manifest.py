"""TDD fatia 7 - allowlist/licenca para ingestao PD/stock (ADR-027)."""

from __future__ import annotations

import pytest

from src.video.media_manifest import (
    LicenseType,
    build_manifest_entry_from_research_asset,
    is_allowlisted_media_url,
)
from src.video.public_domain_research import MediaAssetRef


def test_allowlisted_media_url_accepts_known_pd_and_stock_domains() -> None:
    assert is_allowlisted_media_url("https://commons.wikimedia.org/wiki/File:Petrov.jpg")
    assert is_allowlisted_media_url("https://upload.wikimedia.org/wikipedia/commons/a/a1/x.jpg")
    assert is_allowlisted_media_url("https://archive.org/details/example")
    assert is_allowlisted_media_url("https://images.nasa.gov/details-abc")
    assert is_allowlisted_media_url("https://www.loc.gov/item/123/")
    assert is_allowlisted_media_url("https://catalog.archives.gov/id/1")
    assert is_allowlisted_media_url("https://www.pexels.com/video/1/")
    assert is_allowlisted_media_url("https://pixabay.com/videos/id-1/")
    assert is_allowlisted_media_url("https://mixkit.co/free-stock-video/x/")


def test_allowlisted_media_url_rejects_unknown_or_insecure_urls() -> None:
    assert not is_allowlisted_media_url("http://commons.wikimedia.org/wiki/File:Petrov.jpg")
    assert not is_allowlisted_media_url("https://evil.example.com/file.jpg")
    assert not is_allowlisted_media_url("javascript:alert(1)")
    assert not is_allowlisted_media_url("")


def test_build_manifest_entry_from_research_asset_maps_license() -> None:
    asset = MediaAssetRef(
        url="https://commons.wikimedia.org/wiki/File:Petrov.jpg",
        title="Petrov",
        source="wikimedia_commons",
        license_name="Public domain",
    )
    entry = build_manifest_entry_from_research_asset(asset, asset_id="pd-1")
    assert entry.kind == "image"
    assert entry.license.license_type == LicenseType.PUBLIC_DOMAIN
    assert entry.license.source_name == "wikimedia_commons"
    assert entry.license.attribution == "Petrov"
    assert "metadata_only" in entry.tags
    assert entry.sha256 == "0" * 64


def test_build_manifest_entry_rejects_unlicensed_or_non_allowlisted() -> None:
    bad = MediaAssetRef(
        url="https://evil.example.com/x.jpg",
        title="Bad",
        source="random",
        license_name="Public domain",
    )
    with pytest.raises(ValueError):
        build_manifest_entry_from_research_asset(bad, asset_id="bad-1")

    missing = MediaAssetRef(
        url="https://commons.wikimedia.org/wiki/File:Petrov.jpg",
        title="Petrov",
        source="wikimedia_commons",
        license_name="All rights reserved",
    )
    with pytest.raises(ValueError):
        build_manifest_entry_from_research_asset(missing, asset_id="bad-2")
