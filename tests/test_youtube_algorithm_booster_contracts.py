"""Shift-Left TDD contracts for the canonical YouTube algorithm booster DTOs (IMP-0013).

RED phase: community post blueprints and Schema.org Key Moments payloads are
returned as bare dicts. These tests go GREEN once the frozen DTOs exist.
"""

from __future__ import annotations

from src.youtube_algorithm_booster import (
    CodecReadinessAudit,
    CommunityPostBlueprint,
    KeyMomentsJsonLd,
    OutroAudit,
    SeriesPlaylistMetadata,
    YouTubeAlgorithmBooster,
)


def test_community_post_blueprint_returns_typed_dto() -> None:
    blueprint = YouTubeAlgorithmBooster().generate_community_post_blueprint(
        "proj_001", "The 1983 Soviet Glitch"
    )

    assert isinstance(blueprint, CommunityPostBlueprint)
    assert blueprint.poll_type == "INTERACTIVE_DEBATE_POLL"
    assert blueprint.target_url_ref == "video://proj_001"
    assert len(blueprint.options) == 4


def test_key_moments_json_ld_returns_typed_dto() -> None:
    chapters = [
        {"time_sec": 0.0, "title_en": "Cold Open"},
        {"time_sec": 60.0, "title_en": "The Alarm"},
    ]
    payload = YouTubeAlgorithmBooster().generate_key_moments_json_ld(
        project_id="vid_001",
        title="The 1983 Soviet Glitch",
        description="Declassified telemetry analysis.",
        duration_sec=120.0,
        chapters=chapters,
    )

    assert isinstance(payload, KeyMomentsJsonLd)
    assert payload.type == "VideoObject"
    assert payload.duration == "PT2M0S"

    dumped = payload.model_dump(by_alias=True)
    assert dumped["@context"] == "https://schema.org"
    assert dumped["@type"] == "VideoObject"
    assert len(dumped["hasPart"]) == 2
    assert dumped["hasPart"][0]["startOffset"] == 0
    assert dumped["hasPart"][0]["endOffset"] == 60


def test_mirrored_audits_return_typed_contracts() -> None:
    booster = YouTubeAlgorithmBooster()

    assert isinstance(
        booster.validate_and_enforce_seamless_outro("In conclusion."), OutroAudit
    )
    assert isinstance(
        booster.generate_official_series_playlist_metadata("s1", "Series"),
        SeriesPlaylistMetadata,
    )
    assert isinstance(booster.verify_youtube_codec_readiness(), CodecReadinessAudit)
