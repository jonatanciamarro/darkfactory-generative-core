"""Contracts for production mix + skeleton-first (no-AI-shots) pipeline mode."""

from __future__ import annotations

import pytest

from src.production_mix import (
    DEFAULT_PRODUCTION_MIX,
    get_production_mix,
    list_production_mix_profiles,
    validate_production_mix,
)


def test_default_mix_is_hybrid_25_40_35() -> None:
    mix = get_production_mix(DEFAULT_PRODUCTION_MIX)
    assert mix["profile"] == "hybrid_25_40_35"
    assert mix["ai_video_pct"] == 25
    assert mix["motion_pct"] == 40
    assert mix["broll_archive_pct"] == 35
    assert mix["ai_video_pct"] + mix["motion_pct"] + mix["broll_archive_pct"] == 100


def test_hybrid_40_30_30_profile_is_available() -> None:
    mix = get_production_mix("hybrid_40_30_30")
    assert mix["ai_video_pct"] == 40
    assert mix["motion_pct"] == 30
    assert mix["broll_archive_pct"] == 30


def test_list_profiles_contains_expected_names() -> None:
    names = list_production_mix_profiles()
    assert "hybrid_25_40_35" in names
    assert "hybrid_40_30_30" in names


def test_validate_mix_rejects_invalid_sum() -> None:
    with pytest.raises(ValueError):
        validate_production_mix(
            {"ai_video_pct": 40, "motion_pct": 40, "broll_archive_pct": 40}
        )


def test_validate_mix_rejects_unknown_profile() -> None:
    with pytest.raises(KeyError):
        get_production_mix("all_ai")


def test_apply_production_mix_flags_removes_flow_when_no_ai_shots() -> None:
    from run_pilot_pipeline import apply_production_mix_flags

    steps = [
        "auth_gate.py",
        "generate_pilot_audio.py",
        "google_flow_bot.py",
        "generate_motion_assets.py",
        "render_pilot_video.py",
    ]
    planned = apply_production_mix_flags(steps, no_ai_shots=True)
    assert "google_flow_bot.py" not in planned
    assert "generate_motion_assets.py" in planned
    assert "render_pilot_video.py" in planned
    assert "generate_pilot_audio.py" in planned


def test_apply_production_mix_flags_keeps_flow_by_default() -> None:
    from run_pilot_pipeline import apply_production_mix_flags

    steps = ["auth_gate.py", "google_flow_bot.py", "generate_motion_assets.py"]
    planned = apply_production_mix_flags(steps, no_ai_shots=False)
    assert planned == steps
