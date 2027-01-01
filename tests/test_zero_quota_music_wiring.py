"""TDD fatia 6 - music mode selection by production profile (ADR-027)."""

from src.production_mix import music_mode_for_profile


def test_zero_quota_uses_procedural_music_mode() -> None:
    assert music_mode_for_profile("zero_quota") == "procedural"


def test_hybrid_profiles_keep_auto_music_mode() -> None:
    assert music_mode_for_profile("hybrid_25_40_35") == "auto"
    assert music_mode_for_profile("hybrid_40_30_30") == "auto"
