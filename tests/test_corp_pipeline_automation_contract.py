"""Contract tests for corp-pipeline automation guarantee (IMP-0032).

These tests enforce that the DarkFactory harness keeps Fase 0 -> Gate 2
automation explicit and executable (workflow/rules/hooks/scripts).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _run(*args: str, cwd: Path = PROJECT_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args),
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )


def test_corp_pipeline_workflow_is_full_phase_and_automated() -> None:
    workflow = (PROJECT_ROOT / ".agents/workflows/corp-pipeline.md").read_text(
        encoding="utf-8"
    )
    lower = workflow.lower()

    # Phase 0 is mandatory and explicit
    assert "fase 0" in lower
    assert "sysinit --format markdown" in lower

    # Scope/alignment phases
    assert "grill-v2" in lower
    assert "plan-v2" in lower
    assert "dialectic" in lower

    # Human gates and advisor/mentor commands
    assert "gate 1" in lower
    assert "gate 2" in lower
    assert "gate-advise" in lower
    assert "staff-brief" in lower

    # Delivery / quality
    assert "shift-left tdd" in lower or "tdd" in lower
    assert "pr_automator.py" in lower
    assert "state.md" in lower

    # Must not regress to the old 5-phase-only framing
    assert "esteira corporativa de engenharia de software em 5 fases" not in lower


def test_corporate_pipeline_rules_reflect_phase_0_to_6() -> None:
    rules = (PROJECT_ROOT / ".agents/rules/corporate-pipeline-rules.md").read_text(
        encoding="utf-8"
    )
    lower = rules.lower()
    assert "phase 0" in lower or "fase 0" in lower
    assert "1.5" in lower and "1.7" in lower
    assert "gate 2" in lower
    assert "mandatory 5-phase" not in lower


def test_session_start_hook_enforces_sysinit_phase0() -> None:
    hook = (PROJECT_ROOT / ".agents/orchestration/hooks/session_start.py").read_text(
        encoding="utf-8"
    )
    lower = hook.lower()
    assert "sysinit" in lower
    assert "fase 0" in lower or "phase 0" in lower


def test_grill_v2_has_cli_help() -> None:
    script = PROJECT_ROOT / ".agents/skills/grill-v2/scripts/grill_analyzer.py"
    res = _run(sys.executable, str(script), "--help")
    out = (res.stdout + res.stderr).lower()
    assert res.returncode == 0, out
    assert "demand" in out
    assert "--out" in out or "output" in out


def test_plan_v2_has_cli_help() -> None:
    script = PROJECT_ROOT / ".agents/skills/plan-v2/scripts/plan_engine.py"
    res = _run(sys.executable, str(script), "--help")
    out = (res.stdout + res.stderr).lower()
    assert res.returncode == 0, out
    assert "slug" in out
    assert "--out" in out or "output" in out


def test_grill_v2_cli_generates_adr_markdown(tmp_path: Path) -> None:
    script = PROJECT_ROOT / ".agents/skills/grill-v2/scripts/grill_analyzer.py"
    out_file = tmp_path / "ADR-999-test.md"
    res = _run(
        sys.executable,
        str(script),
        "--demand",
        "Automatizar fase 0 do corp-pipeline",
        "--adr-number",
        "999",
        "--slug",
        "phase0-auto",
        "--out",
        str(out_file),
    )
    msg = res.stdout + res.stderr
    assert res.returncode == 0, msg
    assert out_file.exists(), msg
    content = out_file.read_text(encoding="utf-8")
    assert "ADR" in content
    assert "phase0-auto" in content.lower() or "automatizar" in content.lower()


def test_plan_v2_cli_generates_plan_markdown(tmp_path: Path) -> None:
    script = PROJECT_ROOT / ".agents/skills/plan-v2/scripts/plan_engine.py"
    out_file = tmp_path / "plan.md"
    res = _run(
        sys.executable,
        str(script),
        "--slug",
        "imp-0032-phase0-auto",
        "--target-files",
        ".agents/workflows/corp-pipeline.md,.agents/orchestration/hooks/session_start.py",
        "--out",
        str(out_file),
    )
    msg = res.stdout + res.stderr
    assert res.returncode == 0, msg
    assert out_file.exists(), msg
    content = out_file.read_text(encoding="utf-8")
    assert "imp-0032-phase0-auto" in content
    assert "Blast Radius" in content or "blast radius" in content.lower()
