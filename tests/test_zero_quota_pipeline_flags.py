"""TDD RED fatia 2 - zero-quota profile blocks premium/cota steps."""

from __future__ import annotations

from run_pilot_pipeline import apply_production_mix_flags
from src.production_mix import get_production_mix


def test_zero_quota_profile_implies_no_ai_shots_steps() -> None:
    steps = [
        "auth_gate.py",
        "generate_pilot_audio.py",
        "google_flow_bot.py",
        "generate_motion_assets.py",
        "render_pilot_video.py",
    ]
    planned = apply_production_mix_flags(steps, no_ai_shots=False, profile="zero_quota")
    assert "google_flow_bot.py" not in planned
    assert "auth_gate.py" not in planned
    assert "generate_pilot_audio.py" in planned
    assert "generate_motion_assets.py" in planned


def test_hybrid_profile_keeps_flow_when_not_no_ai_shots() -> None:
    steps = ["auth_gate.py", "google_flow_bot.py", "generate_motion_assets.py"]
    planned = apply_production_mix_flags(steps, no_ai_shots=False, profile="hybrid_25_40_35")
    assert planned == steps


def test_zero_quota_profile_contract_sets_disabled_ai() -> None:
    mix = get_production_mix("zero_quota")
    assert mix["ai_video_pct"] == 0
    assert mix["fallback_mode"] == "no_ai_shots"
