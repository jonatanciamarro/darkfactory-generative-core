"""Handlers reais dos comandos da CLI de domínio (ADR-028, Fatia 2).

Cada handler recebe um ``dict`` validado e devolve ``ToolResult``. Nenhum
handler aqui deve imprimir no stdout: a apresentação (texto/JSON) é
responsabilidade de ``app.py``.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from typing import Any

from src.agent_surface import ToolError, ToolErrorCode, ToolResult, tool_ok
from src.agent_surface.paths import PROJECT_ROOT, resolve_workspace_path
from src.darkfactory_cli.meta import PHASE_CHOICES, STEP_CHOICES

_OUTPUT_TAIL_LIMIT = 4000


def _tail(text: str | None) -> str:
    """Mantém apenas o final da saída para o envelope não explodir."""
    if not text:
        return ""
    return text[-_OUTPUT_TAIL_LIMIT:]


def system_doctor(_params: dict[str, Any]) -> ToolResult:
    """Diagnóstico read-only do ambiente e do workspace."""
    git_branch = "unknown"
    try:
        proc = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=PROJECT_ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0:
            git_branch = proc.stdout.strip() or "detached"
    except (OSError, subprocess.SubprocessError):
        git_branch = "unavailable"

    checks: dict[str, Any] = {
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "project_root": str(PROJECT_ROOT),
        "in_virtualenv": sys.prefix != getattr(sys, "base_prefix", sys.prefix),
        "venv_dir_exists": (PROJECT_ROOT / "venv").is_dir(),
        "dot_venv_dir_exists": (PROJECT_ROOT / ".venv").is_dir(),
        "ffmpeg_on_path": shutil.which("ffmpeg") is not None,
        "git_branch": git_branch,
    }
    for relative in ["data", "data/scripts", "data/broll", "tests", "src", "docs/adr"]:
        key = "dir_" + relative.replace("/", "_").replace(".", "")
        checks[key] = (PROJECT_ROOT / relative).exists()

    healthy = (
        checks["python_version"].startswith("3.") and (PROJECT_ROOT / "src").is_dir()
    )
    return tool_ok("system_doctor", {"healthy": healthy, "checks": checks})


def pipeline_steps(_params: dict[str, Any]) -> ToolResult:
    """Catálogo canônico de steps/fases da esteira legada."""
    return tool_ok(
        "pipeline_steps",
        {
            "steps": list(STEP_CHOICES),
            "phases": list(PHASE_CHOICES),
            "step_count": len(STEP_CHOICES),
            "phase_count": len(PHASE_CHOICES),
        },
    )


def pipeline_run(params: dict[str, Any]) -> ToolResult:
    """Executa ``run_pilot_pipeline.py`` como subprocesso (fachada).

    O gate de mutação já foi aplicado pelo executor; aqui a execução é real
    quando ``dry_run=True`` ou ``allow_mutations=True``.
    """
    step = params.get("step")
    phase = params.get("phase")
    if not step and not phase:
        raise ValueError("pipeline run requires --step and/or --phase")
    if step and step not in STEP_CHOICES:
        raise ValueError(f"invalid step {step!r}; use `pipeline steps`")
    if phase and phase not in PHASE_CHOICES:
        raise ValueError(f"invalid phase {phase!r}; use `pipeline steps`")

    script = PROJECT_ROOT / "run_pilot_pipeline.py"
    if not script.is_file():
        raise FileNotFoundError(str(script))

    cmd: list[str] = [sys.executable, str(script)]
    if step:
        cmd += ["--step", step]
    if phase:
        cmd += ["--phase", phase]
    if params.get("topic"):
        cmd += ["--topic", str(params["topic"])]
    if params.get("resume"):
        cmd.append("--resume")
    if params.get("no_ai_shots"):
        cmd.append("--no-ai-shots")
    if params.get("dry_run"):
        cmd.append("--dry-run")

    proc = subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if proc.returncode == 0:
        return tool_ok(
            "pipeline_run",
            {
                "returncode": 0,
                "step": step,
                "phase": phase,
                "dry_run": bool(params.get("dry_run")),
                "stdout_tail": _tail(proc.stdout),
                "stderr_tail": _tail(proc.stderr),
            },
        )

    return ToolResult(
        tool="pipeline_run",
        ok=False,
        error=ToolError(
            code=ToolErrorCode.INTERNAL_ERROR,
            message=f"run_pilot_pipeline.py exited with code {proc.returncode}",
            details={
                "returncode": proc.returncode,
                "step": step,
                "phase": phase,
                "stdout_tail": _tail(proc.stdout),
                "stderr_tail": _tail(proc.stderr),
            },
        ),
    )


def qa_editorial(params: dict[str, Any]) -> ToolResult:
    """Roda o gate editorial determinístico sobre shotlist/timeline."""
    from src.video.editorial_qa import validate_editorial_package

    shotlist = str(params.get("shotlist") or "").strip()
    timeline = str(params.get("timeline") or "").strip()

    if not shotlist and not timeline:
        from src.editorial_qa_gate import _find_default_shotlist

        default = _find_default_shotlist()
        if default is None:
            raise ValueError(
                "forneca --shotlist e/ou --timeline; nenhum shotlist padrao encontrado"
            )
        shotlist = str(default)

    shotlist_path = resolve_workspace_path(shotlist) if shotlist else None
    timeline_path = resolve_workspace_path(timeline) if timeline else None

    if shotlist_path is not None and not shotlist_path.is_file():
        raise FileNotFoundError(f"shotlist not found: {shotlist_path}")
    if timeline_path is not None and not timeline_path.is_file():
        raise FileNotFoundError(f"timeline not found: {timeline_path}")

    report = validate_editorial_package(shotlist_path, timeline_path)
    data = report.to_dict()
    if not isinstance(data, dict):
        data = {"report": data}
    data["shotlist"] = str(shotlist_path) if shotlist_path else None
    data["timeline"] = str(timeline_path) if timeline_path else None

    return tool_ok("qa_editorial", data)
