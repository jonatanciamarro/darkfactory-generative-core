"""IMP-0036 / ADR-028 Fatia 2 — agent-native domain CLI.

RED first: the ``src.darkfactory_cli`` package does not exist yet. These tests
pin the CLI contract:

- stable JSON envelopes (``ToolResult``) with deterministic exit codes;
- mutation gate (``--allow-mutations`` / ``--dry-run``) in front of the legacy
  pipeline subprocess;
- workspace path confinement for file parameters;
- zero drift between the CLI step/phase catalog and the argparse choices in
  ``run_pilot_pipeline.py`` (AST-extracted, no duplicated hand-maintained list
  on the legacy side);
- a live ``python -m src.darkfactory_cli`` entrypoint.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.agent_surface import SideEffect, ToolErrorCode
from src.darkfactory_cli.catalog import build_registry
from src.darkfactory_cli.meta import PHASE_CHOICES, STEP_CHOICES

ROOT = Path(__file__).resolve().parent.parent
LEGACY = ROOT / "run_pilot_pipeline.py"


def _run_cli(capsys, *argv: str) -> tuple[int, dict]:
    from src.darkfactory_cli.app import main

    code = main(list(argv))
    captured = capsys.readouterr()
    return code, json.loads(captured.out)


# ---------------------------------------------------------------------------
# Metadata / drift
# ---------------------------------------------------------------------------


def test_step_and_phase_catalogs_match_legacy_parser():
    tree = ast.parse(LEGACY.read_text(encoding="utf-8"))
    literal_choices: dict[str, list[str]] = {}

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not (isinstance(func, ast.Attribute) and func.attr == "add_argument"):
            continue
        if not node.args or not isinstance(node.args[0], ast.Constant):
            continue
        flag = node.args[0].value
        if flag not in {"--step", "--phase"}:
            continue
        for kw in node.keywords:
            if kw.arg == "choices":
                literal_choices[flag] = ast.literal_eval(kw.value)

    assert literal_choices["--step"] == list(STEP_CHOICES)
    assert literal_choices["--phase"] == list(PHASE_CHOICES)
    assert len(STEP_CHOICES) == 17
    assert len(PHASE_CHOICES) == 9


def test_meta_contains_canonical_steps():
    for step in ["research", "motion", "video", "editorial-qa", "publish", "all-local"]:
        assert step in STEP_CHOICES
    for phase in ["script", "visual", "audio", "render", "assembly"]:
        assert phase in PHASE_CHOICES


# ---------------------------------------------------------------------------
# Registry / executor contract
# ---------------------------------------------------------------------------


def test_registry_catalog_is_complete_and_deterministic():
    registry = build_registry()
    catalog = registry.catalog

    assert catalog.names() == (
        "pipeline_run",
        "pipeline_steps",
        "qa_editorial",
        "system_doctor",
    )
    assert len(catalog) == 4

    run_spec = catalog.get("pipeline_run")
    assert run_spec is not None
    assert run_spec.side_effect is SideEffect.EXTERNAL_ACTION
    mcp = run_spec.to_mcp_tool()
    assert mcp["annotations"]["openWorldHint"] is True
    assert mcp["annotations"]["destructiveHint"] is True

    for spec in catalog.tools:
        assert spec.input_schema["type"] == "object"


def test_executor_unknown_tool_returns_not_found():
    registry = build_registry()
    result = registry.execute("missing_tool", {})
    assert result.ok is False
    assert result.error is not None
    assert result.error.code is ToolErrorCode.NOT_FOUND


def test_executor_maps_handler_value_error_to_invalid_input():
    registry = build_registry()

    def _boom(_params):
        raise ValueError("bad value")

    registry.register_raw("test_value_error", _boom, side_effect=SideEffect.READ_ONLY)
    result = registry.execute("test_value_error", {})
    assert result.ok is False
    assert result.error is not None
    assert result.error.code is ToolErrorCode.INVALID_INPUT


def test_executor_maps_unexpected_error_to_internal(monkeypatch):
    registry = build_registry()

    def _boom(_params):
        raise RuntimeError("kaboom")

    registry.register_raw("test_runtime_error", _boom, side_effect=SideEffect.READ_ONLY)
    result = registry.execute("test_runtime_error", {})
    assert result.ok is False
    assert result.error is not None
    assert result.error.code is ToolErrorCode.INTERNAL_ERROR
    assert "kaboom" in result.error.message


def test_executor_mutation_gate_blocks_pipeline_without_opt_in():
    registry = build_registry()
    result = registry.execute("pipeline_run", {"step": "research"})
    assert result.ok is False
    assert result.error is not None
    assert result.error.code is ToolErrorCode.NOT_ALLOWED


# ---------------------------------------------------------------------------
# CLI: discovery / doctor / steps
# ---------------------------------------------------------------------------


def test_cli_help_exits_zero():
    from src.darkfactory_cli.app import main

    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0


def test_cli_no_args_prints_help_and_returns_zero(capsys):
    from src.darkfactory_cli.app import main

    assert main([]) == 0
    out = capsys.readouterr().out
    assert "darkfactory" in out.lower()


def test_cli_pipeline_steps_json(capsys):
    code, envelope = _run_cli(capsys, "pipeline", "steps", "--format", "json")
    assert code == 0
    assert envelope["ok"] is True
    assert envelope["tool"] == "pipeline_steps"
    assert envelope["schema_version"] == "1.0"
    data = envelope["data"]
    assert data["step_count"] == 17
    assert "editorial-qa" in data["steps"]
    assert data["phase_count"] == 9


def test_cli_system_doctor_json(capsys):
    code, envelope = _run_cli(capsys, "system", "doctor", "--format", "json")
    assert code == 0
    assert envelope["ok"] is True
    checks = envelope["data"]["checks"]
    assert Path(checks["project_root"]).is_dir()
    assert checks["python_version"].startswith("3.")
    assert isinstance(checks["ffmpeg_on_path"], bool)
    assert "git_branch" in checks


# ---------------------------------------------------------------------------
# CLI: editorial QA + path confinement
# ---------------------------------------------------------------------------


def test_cli_qa_editorial_on_tracked_shotlist(capsys):
    code, envelope = _run_cli(
        capsys,
        "qa",
        "editorial",
        "--shotlist",
        "data/scripts/ep001_chernobyl_ptbr_shotlist.json",
        "--format",
        "json",
    )
    assert code == 0
    assert envelope["ok"] is True
    data = envelope["data"]
    assert isinstance(data["passed"], bool)
    assert isinstance(data["issues"], list)


def test_cli_qa_editorial_missing_path_is_not_found(capsys):
    code, envelope = _run_cli(
        capsys,
        "qa",
        "editorial",
        "--shotlist",
        "data/scripts/does_not_exist.json",
        "--format",
        "json",
    )
    assert code == 4
    assert envelope["ok"] is False
    assert envelope["error"]["code"] == "not_found"


def test_cli_qa_editorial_blocks_path_traversal(capsys):
    code, envelope = _run_cli(
        capsys,
        "qa",
        "editorial",
        "--shotlist",
        "../definitely_outside_darkfactory.json",
        "--format",
        "json",
    )
    assert code == 3
    assert envelope["ok"] is False
    assert envelope["error"]["code"] == "not_allowed"


# ---------------------------------------------------------------------------
# CLI: pipeline run subprocess boundary
# ---------------------------------------------------------------------------


def test_cli_pipeline_run_blocked_without_flags(capsys, monkeypatch):
    from src.darkfactory_cli import handlers

    def _forbidden(*_args, **_kwargs):
        raise AssertionError("subprocess must not run when mutation is blocked")

    monkeypatch.setattr(handlers.subprocess, "run", _forbidden)

    code, envelope = _run_cli(
        capsys, "pipeline", "run", "--step", "research", "--format", "json"
    )
    assert code == 3
    assert envelope["error"]["code"] == "not_allowed"


def _fake_completed(returncode: int = 0, stderr: str = ""):
    def _run(cmd, **kwargs):
        return subprocess.CompletedProcess(
            args=cmd, returncode=returncode, stdout="[pipeline] ok", stderr=stderr
        )

    return _run


def test_cli_pipeline_run_dry_run_invokes_legacy_script(capsys, monkeypatch):
    from src.darkfactory_cli import handlers

    captured: dict = {}

    def _run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return _fake_completed(0)(cmd, **kwargs)

    monkeypatch.setattr(handlers.subprocess, "run", _run)

    code, envelope = _run_cli(
        capsys,
        "pipeline",
        "run",
        "--step",
        "research",
        "--dry-run",
        "--format",
        "json",
    )
    assert code == 0
    assert envelope["ok"] is True
    cmd = captured["cmd"]
    assert cmd[0] == sys.executable
    assert cmd[1].endswith("run_pilot_pipeline.py")
    assert "--step" in cmd and "research" in cmd
    assert "--dry-run" in cmd
    assert captured["kwargs"]["cwd"] == ROOT


def test_cli_pipeline_run_allow_mutations(capsys, monkeypatch):
    from src.darkfactory_cli import handlers

    captured: dict = {}
    monkeypatch.setattr(
        handlers.subprocess,
        "run",
        lambda cmd, **kw: captured.update(cmd=cmd) or _fake_completed(0)(cmd, **kw),
    )

    code, _envelope = _run_cli(
        capsys,
        "pipeline",
        "run",
        "--step",
        "motion",
        "--allow-mutations",
        "--format",
        "json",
    )
    assert code == 0
    assert "--dry-run" not in captured["cmd"]
    assert "motion" in captured["cmd"]


def test_cli_pipeline_run_failure_returns_internal_error(capsys, monkeypatch):
    from src.darkfactory_cli import handlers

    monkeypatch.setattr(handlers.subprocess, "run", _fake_completed(1, stderr="boom"))

    code, envelope = _run_cli(
        capsys,
        "pipeline",
        "run",
        "--step",
        "research",
        "--dry-run",
        "--format",
        "json",
    )
    assert code == 1
    assert envelope["ok"] is False
    assert envelope["error"]["code"] == "internal_error"
    assert envelope["error"]["details"]["returncode"] == 1
    assert "boom" in envelope["error"]["details"]["stderr_tail"]


# ---------------------------------------------------------------------------
# Live module entrypoint
# ---------------------------------------------------------------------------


def test_python_m_module_entrypoint_emits_json():
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.darkfactory_cli",
            "pipeline",
            "steps",
            "--format",
            "json",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    envelope = json.loads(proc.stdout)
    assert envelope["tool"] == "pipeline_steps"
    assert envelope["ok"] is True
