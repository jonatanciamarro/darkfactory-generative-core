"""Smoke/contract tests for zero-quota runbook and local license sidecar (ADR-027)."""

from __future__ import annotations

from pathlib import Path

from run_pilot_pipeline import apply_production_mix_flags, apply_profile_step_args
from src.production_mix import music_mode_for_profile
from src.video.audio_license_catalog import (
    load_license_overrides,
    scan_audio_license_catalog,
)


def test_zero_quota_runbook_documents_operational_commands() -> None:
    runbook = Path("docs/runbook-zero-quota.md").read_text(encoding="utf-8")

    assert "--production-mix zero_quota" in runbook
    assert "--no-ai-shots" in runbook
    assert "run_pilot_pipeline.py" in runbook
    assert "audio_mixer_master.py" in runbook
    assert "data/audio/license_overrides.json" in runbook
    assert "R2/C2" in runbook
    assert "PIXABAY_API_KEY" in runbook


def test_repo_audio_license_sidecar_is_valid_and_covers_local_roots() -> None:
    rules = load_license_overrides(Path("data/audio/license_overrides.json"))
    patterns = [rule.path_glob for rule in rules]
    kinds = {(rule.kind, rule.license_type.value) for rule in rules}

    assert "data/sfx/**" in patterns
    assert "data/music/**" in patterns
    assert ("sfx", "local_owned") in kinds
    assert ("music", "local_owned") in kinds


def test_zero_quota_contract_smoke_blocks_premium_and_wires_local_steps() -> None:
    planned = apply_production_mix_flags(
        [
            "auth_gate.py",
            "google_flow_bot.py",
            "generate_motion_assets.py",
            "render_pilot_video.py",
            "audio_mixer_master.py",
        ],
        no_ai_shots=False,
        profile="zero_quota",
    )
    assert planned == [
        "generate_motion_assets.py",
        "render_pilot_video.py",
        "audio_mixer_master.py",
    ]

    render_args = apply_profile_step_args(
        "render_pilot_video.py", [], profile="zero_quota"
    )
    assert render_args == ["--production-mix", "zero_quota"]
    assert music_mode_for_profile("zero_quota") == "procedural"


def test_sidecar_accepts_generated_foley_when_present() -> None:
    root = Path("data/sfx/generated_foley")
    if not root.exists():
        # Environment without local sfx pack: sidecar validity is covered by previous test.
        return

    report = scan_audio_license_catalog(
        [root], Path("data/audio/license_overrides.json")
    )
    assert len(report.accepted) > 0
    assert all(
        entry.license.license_type.value == "local_owned" for entry in report.accepted
    )
    assert report.rejected == []
