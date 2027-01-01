"""TDD RED contracts for Zero-Quota production profile (ADR-027)."""

from __future__ import annotations

from src.production_mix import (
    DEFAULT_PRODUCTION_MIX,
    get_production_mix,
    list_production_mix_profiles,
    validate_production_mix,
)


def test_zero_quota_profile_exists_and_is_zero_ai() -> None:
    mix = get_production_mix("zero_quota")
    assert mix["profile"] == "zero_quota"
    assert mix["ai_video_pct"] == 0
    assert mix["motion_pct"] == 60
    assert mix["broll_archive_pct"] == 40
    assert mix["ai_video_pct"] + mix["motion_pct"] + mix["broll_archive_pct"] == 100
    assert mix["fallback_mode"] == "no_ai_shots"


def test_zero_quota_is_listed() -> None:
    assert "zero_quota" in list_production_mix_profiles()


def test_default_profile_unchanged() -> None:
    assert DEFAULT_PRODUCTION_MIX == "hybrid_25_40_35"


def test_zero_ai_mix_is_valid() -> None:
    validated = validate_production_mix(
        {
            "profile": "zero_quota",
            "ai_video_pct": 0,
            "motion_pct": 50,
            "broll_archive_pct": 50,
        }
    )
    assert validated["ai_video_pct"] == 0
