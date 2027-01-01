"""TDD fatia 7 - manifestacao de dossier e fail-safe sem API key (ADR-027)."""

from __future__ import annotations

import json
from pathlib import Path

from src.video.public_domain_research import (
    DossierFactPack,
    FactCitation,
    MediaAssetRef,
    collect_optional_stock_metadata,
    manifest_dossier_media,
)


def test_manifest_dossier_media_writes_only_allowlisted_licensed_assets(tmp_path: Path) -> None:
    dossier = DossierFactPack(
        topic="Petrov",
        slug="petrov",
        facts=[FactCitation("x", "wikipedia", "https://en.wikipedia.org/wiki/Stanislav_Petrov")],
        media_assets=[
            MediaAssetRef(
                title="Petrov",
                url="https://commons.wikimedia.org/wiki/File:Petrov.jpg",
                license_name="Public domain",
                source="wikimedia_commons",
            ),
            MediaAssetRef(
                title="Bad",
                url="https://evil.example.com/x.jpg",
                license_name="Public domain",
                source="random",
            ),
            MediaAssetRef(
                title="No license",
                url="https://commons.wikimedia.org/wiki/File:NoLic.jpg",
                license_name="All rights reserved",
                source="wikimedia_commons",
            ),
        ],
    )
    manifest_path = tmp_path / "media_manifest.json"
    written = manifest_dossier_media(dossier, manifest_path=manifest_path)
    assert len(written) == 1
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert data[0]["license"]["source_name"] == "wikimedia_commons"
    assert data[0]["tags"] == ["metadata_only", "not_downloaded"]


def test_collect_optional_stock_metadata_is_fail_safe_without_keys() -> None:
    assets = collect_optional_stock_metadata("cold war", env={})
    assert assets == []
