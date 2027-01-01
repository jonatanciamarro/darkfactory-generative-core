"""TDD fatia 8 - zero-quota video pipeline wiring (ADR-027)."""

from __future__ import annotations

from run_pilot_pipeline import apply_profile_step_args
from src.render_pilot_video import resolve_allow_procedural_fallback


def test_render_step_receives_explicit_production_profile() -> None:
    extra = apply_profile_step_args(
        "render_pilot_video.py",
        ["--script", "shotlist.json"],
        profile="zero_quota",
    )

    assert "--production-mix" in extra
    assert extra[extra.index("--production-mix") + 1] == "zero_quota"
    # The render profile is a production contract, not the render resolution profile.
    assert "--profile" not in extra


def test_motion_step_does_not_receive_unsupported_zero_quota_flags() -> None:
    extra = apply_profile_step_args(
        "generate_motion_assets.py",
        ["--profile", "draft"],
        profile="zero_quota",
    )

    assert extra == ["--profile", "draft"]
    assert "--no-ai-shots" not in extra
    assert "--brief-profile" not in extra
    assert "--production-mix" not in extra


def test_hybrid_render_keeps_explicit_procedural_fallback() -> None:
    extra = apply_profile_step_args(
        "render_pilot_video.py",
        [],
        profile="hybrid_25_40_35",
        allow_procedural_fallback=True,
    )

    assert "--production-mix" in extra
    assert extra[extra.index("--production-mix") + 1] == "hybrid_25_40_35"
    assert "--allow-procedural-fallback" in extra


def test_zero_quota_render_enables_local_fallback_without_test_flag() -> None:
    assert resolve_allow_procedural_fallback(
        explicit=False,
        dry_run=False,
        production_mix="zero_quota",
    )


def test_hybrid_render_remains_fail_closed_without_fallback() -> None:
    assert not resolve_allow_procedural_fallback(
        explicit=False,
        dry_run=False,
        production_mix="hybrid_25_40_35",
    )
    assert resolve_allow_procedural_fallback(
        explicit=True,
        dry_run=False,
        production_mix="hybrid_25_40_35",
    )
    assert resolve_allow_procedural_fallback(
        explicit=False,
        dry_run=True,
        production_mix="hybrid_25_40_35",
    )
