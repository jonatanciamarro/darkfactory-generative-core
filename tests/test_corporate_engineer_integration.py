"""Shift-Left TDD suite for Corporate Engineer integration inside DarkFactory (DF-CORP-02)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_CORPORATE_ENGINEER = (PROJECT_ROOT / ".." / "corporate engineer").resolve()


@pytest.mark.skipif(
    not LOCAL_CORPORATE_ENGINEER.is_dir(),
    reason="local corporate-engineer checkout not available in this environment",
)
def test_requirements_txt_has_no_broken_corporate_engineer_path() -> None:
    """Ensure requirements.txt does not reference stale '../../Nova pasta/corporate-engineer'."""
    req_path = PROJECT_ROOT / "requirements.txt"
    content = req_path.read_text(encoding="utf-8")
    assert "Nova pasta/corporate-engineer" not in content

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if line.startswith("-e ") and "corporate" in line.lower():
            rel_target = line[3:].strip().strip('"').strip("'")
            resolved = (PROJECT_ROOT / rel_target).resolve()
            assert resolved.is_dir(), (
                f"Editable corporate-engineer path does not exist: {resolved}"
            )


def test_corporate_engineer_package_and_modern_modules_available() -> None:
    """Verify corporate-engineer package and v0.1.0+ modules import cleanly and CLI works."""
    pytest.importorskip("corporate_engineer")
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer
    from corporate_engineer.orchestrator.frontier_advisor import (
        FrontierStaffAdvisorEngine,
    )
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine
    from corporate_engineer.quality.doctor import EnvironmentDoctor

    assert UniversalSysInitEngine is not None
    assert EnvironmentDoctor is not None
    assert FrontierStaffAdvisorEngine is not None
    assert StaffMentorEngine is not None
    assert CorporateEngineerMCPServer is not None

    cli_exe = PROJECT_ROOT / "venv" / "Scripts" / "corporate-engineer.exe"
    if not cli_exe.exists():
        cli_exe = PROJECT_ROOT / "venv" / "bin" / "corporate-engineer"
    assert cli_exe.is_file(), (
        f"corporate-engineer CLI executable missing in venv: {cli_exe}"
    )

    proc = subprocess.run(
        [str(cli_exe), "--help"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    for cmd in ("sysinit", "doctor", "gate-advise", "staff-brief"):
        assert cmd in proc.stdout, f"CLI help missing command: {cmd}"


def test_mcp_plugin_files_and_venv_resolution() -> None:
    """Verify workspace MCP plugin files exist and resolve DarkFactory's venv Python."""
    plugin_dir = PROJECT_ROOT / ".agents" / "plugins" / "corporate-engineer"
    for rel in (
        "plugin.json",
        "mcp_config.json",
        "launch_mcp.mjs",
        "launch_mcp.py",
        "assets/logo.svg",
    ):
        assert (plugin_dir / rel).is_file(), (
            f"Missing MCP plugin asset: {plugin_dir / rel}"
        )

    mjs_text = (plugin_dir / "launch_mcp.mjs").read_text(encoding="utf-8")
    assert '"venv"' in mjs_text or "'venv'" in mjs_text, (
        "launch_mcp.mjs must resolve DarkFactory's venv alongside .venv"
    )

    spec = importlib.util.spec_from_file_location(
        "df_launch_mcp", plugin_dir / "launch_mcp.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    resolved_py = mod._resolve_venv_python(PROJECT_ROOT)
    expected_win = PROJECT_ROOT / "venv" / "Scripts" / "python.exe"
    expected_posix = PROJECT_ROOT / "venv" / "bin" / "python"
    if expected_win.is_file():
        assert resolved_py.resolve() == expected_win.resolve()
    elif expected_posix.is_file():
        assert resolved_py.resolve() == expected_posix.resolve()


def test_opencode_mcp_command_is_portable_venv_python_launcher() -> None:
    """IMP-0019: MCP command must not depend on a machine-specific absolute
    node path or bare PATH lookup; it must launch launch_mcp.py via the
    workspace-relative venv Python and the launcher must run end to end."""
    config_path = PROJECT_ROOT / ".opencode" / "opencode.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    server = config["mcp"]["servers"]["corporate-engineer"]
    command = server["command"]
    exe = command[0]
    assert "node" not in Path(exe).name.lower(), (
        "MCP command must not depend on Node (absent from the service PATH)"
    )
    assert not Path(exe).is_absolute(), (
        "MCP executable must be workspace-relative, not a machine-specific path"
    )
    assert "launch_mcp.py" in command, "MCP command must use the Python launcher"
    cwd = (PROJECT_ROOT / server.get("cwd", ".")).resolve()
    resolved = (cwd / exe).resolve()
    expected_win = PROJECT_ROOT / "venv" / "Scripts" / "python.exe"
    expected_posix = PROJECT_ROOT / "venv" / "bin" / "python"
    if expected_win.is_file() or expected_posix.is_file():
        assert resolved.is_file(), f"Resolved MCP python missing: {resolved}"
        proc = subprocess.run(
            [str(resolved), "launch_mcp.py", "-m", "corporate_engineer.cli", "--help"],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert "sysinit" in proc.stdout or "mcp" in proc.stdout.lower(), proc.stdout


def test_hooks_launcher_and_config_preserve_darkfactory_hooks() -> None:
    """Verify hooks.json uses run_hook.py with venv priority and keeps DarkFactory hooks."""
    hooks_dir = PROJECT_ROOT / ".agents" / "orchestration" / "hooks"
    run_hook_path = hooks_dir / "run_hook.py"
    assert run_hook_path.is_file(), "run_hook.py universal hook launcher must exist"

    spec = importlib.util.spec_from_file_location("df_run_hook", run_hook_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    venv_py = mod.get_venv_python(PROJECT_ROOT)
    expected_win = PROJECT_ROOT / "venv" / "Scripts" / "python.exe"
    if expected_win.is_file():
        assert venv_py is not None and venv_py.resolve() == expected_win.resolve()

    hooks_cfg = json.loads(
        (PROJECT_ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8")
    )
    for key in (
        "corp-pipeline-orchestrator",
        "session-welcome",
        "auto-error-recovery",
        "keep-alive",
    ):
        assert key in hooks_cfg, f"hooks.json must preserve '{key}' entry"

    session_start_cmd = hooks_cfg["corp-pipeline-orchestrator"]["SessionStart"][0][
        "command"
    ]
    assert "run_hook.py session_start" in session_start_cmd
    assert "venv" in session_start_cmd

    # Verify proactive_advisor short-circuits on invocationNum > 1
    proc = subprocess.run(
        [sys.executable, str(run_hook_path), "proactive_advisor"],
        input=json.dumps({"invocationNum": 2, "lastUserInput": "test"}),
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "{}"


def test_session_start_preserves_darkfactory_git_hooks() -> None:
    """Verify SessionStart does not overwrite DarkFactory's git_pre_commit.py branch guard."""
    session_start_text = (
        PROJECT_ROOT / ".agents" / "orchestration" / "hooks" / "session_start.py"
    ).read_text(encoding="utf-8")
    assert "install_git_hooks" not in session_start_text, (
        "DarkFactory session_start.py must not overwrite .git/hooks/pre-commit via install_git_hooks"
    )
    pre_commit = PROJECT_ROOT / ".git" / "hooks" / "pre-commit"
    if pre_commit.is_file():
        assert "git_pre_commit.py" in pre_commit.read_text(encoding="utf-8")


def test_updated_agents_skills_workflows_and_preserved_assets() -> None:
    """Verify updated corp-pipeline ecosystem files and preserved DarkFactory-specific assets."""
    required_files = [
        PROJECT_ROOT
        / ".agents"
        / "skills"
        / "corp-pipeline"
        / "templates"
        / "adr_template.md",
        PROJECT_ROOT / ".agents" / "skills" / "o-que-voce-faria" / "SKILL.md",
        PROJECT_ROOT / ".agents" / "skills" / "staff-mentor" / "SKILL.md",
        PROJECT_ROOT / ".agents" / "agents" / "frontier-staff-advisor.md",
        PROJECT_ROOT / ".agents" / "agents" / "staff-tech-lead-mentor.md",
        PROJECT_ROOT / ".agents" / "agents" / "python-reviewer.md",
        PROJECT_ROOT / ".agents" / "agents" / "rag-pipeline-reviewer.md",
        PROJECT_ROOT / ".agents" / "workflows" / "sysinit.md",
        PROJECT_ROOT / ".agents" / "workflows" / "preflight.md",
        PROJECT_ROOT / ".agents" / "workflows" / "review.md",
        # DarkFactory-specific preserved assets
        PROJECT_ROOT / ".agents" / "skills" / "what-would-you-do" / "SKILL.md",
        PROJECT_ROOT / ".agents" / "skills" / "professor-mode" / "SKILL.md",
        PROJECT_ROOT / ".agents" / "rules" / "darkfactory-production-invariants.md",
        PROJECT_ROOT / ".agents" / "rules" / "corporate-pipeline-rules.md",
    ]
    for path in required_files:
        assert path.is_file(), f"Missing expected ecosystem file: {path}"

    backlog = (
        PROJECT_ROOT / ".agents" / "orchestration" / "improvement-backlog.md"
    ).read_text(encoding="utf-8")
    assert "IMP-0016" in backlog, "DarkFactory improvement-backlog.md must be preserved"

    for reg_name in ("agent-registry.md", "capability-registry.md"):
        reg_text = (PROJECT_ROOT / ".agents" / "orchestration" / reg_name).read_text(
            encoding="utf-8"
        )
        assert "corporate%20engineer" not in reg_text, (
            f"{reg_name} must not contain stale external file:///e:/projcts/corporate%20engineer/ links"
        )
