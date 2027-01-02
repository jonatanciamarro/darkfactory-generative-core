"""DarkFactory domain CLI — parser, renderização e códigos de saída (ADR-028 F2).

Uso:
    python -m src.darkfactory_cli [--format json] <grupo> <comando> [opções]

Grupos:
    system doctor
    pipeline steps | run
    qa editorial

A lógica de execução/mutação fica no :class:`CommandRegistry`; este módulo
apenas traduz argparse ↔ parâmetros e ``ToolResult`` ↔ stdout/exit code.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from src.agent_surface import ToolErrorCode, ToolResult
from src.darkfactory_cli.catalog import build_registry
from src.darkfactory_cli.meta import PHASE_CHOICES, STEP_CHOICES

_EXIT_BY_CODE: dict[ToolErrorCode, int] = {
    ToolErrorCode.INVALID_INPUT: 2,
    ToolErrorCode.NOT_ALLOWED: 3,
    ToolErrorCode.NOT_FOUND: 4,
    ToolErrorCode.CONFLICT: 5,
    ToolErrorCode.TIMEOUT: 6,
    ToolErrorCode.UPSTREAM_ERROR: 7,
    ToolErrorCode.INTERNAL_ERROR: 1,
}

_GROUP_DEST_KEYS = (
    "command_group",
    "system_command",
    "pipeline_command",
    "qa_command",
)


def exit_code_for(result: ToolResult) -> int:
    """Mapeia o envelope para exit code estável de CLI."""
    if result.ok:
        return 0
    if result.error is None:
        return 1
    return _EXIT_BY_CODE.get(result.error.code, 1)


def _print_text(result: ToolResult) -> None:
    if result.ok:
        data = result.data or {}
        print(f"OK [{result.tool}]")
        if result.tool == "pipeline_steps":
            print("Steps :", ", ".join(data.get("steps", [])))
            print("Phases:", ", ".join(data.get("phases", [])))
        elif result.tool == "system_doctor":
            print(f"healthy={data.get('healthy')}")
            for key, value in data.get("checks", {}).items():
                print(f"  {key}: {value}")
        elif result.tool == "qa_editorial":
            issues = data.get("issues", [])
            verdict = "PASS" if data.get("passed") else "FAIL"
            print(f"{verdict} — {len(issues)} issue(s)")
            for issue in issues[:50]:
                location = (
                    f" [{issue.get('location')}]" if issue.get("location") else ""
                )
                print(f"  - {issue.get('code')}{location}: {issue.get('message')}")
        elif result.tool == "pipeline_run":
            if data.get("stdout_tail"):
                print(data["stdout_tail"])
        else:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    error = result.error
    code = error.code.value if error else "unknown"
    message = error.message if error else "unknown error"
    print(f"ERROR [{result.tool}] {code}: {message}", file=sys.stderr)
    if error and error.details:
        for key in ("stdout_tail", "stderr_tail"):
            tail = error.details.get(key)
            if tail:
                print(tail, file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    """Constrói a árvore de subcomandos da CLI."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Formato de saída (padrão: text; json emite envelope ToolResult).",
    )

    parser = argparse.ArgumentParser(
        prog="darkfactory",
        description="DarkFactory agent-native domain CLI (ADR-028).",
    )
    groups = parser.add_subparsers(dest="command_group")

    # system ---------------------------------------------------------------
    system_parser = groups.add_parser("system", help="Diagnóstico e ambiente.")
    system_sub = system_parser.add_subparsers(dest="system_command")
    doctor = system_sub.add_parser(
        "doctor", parents=[common], help="Diagnóstico read-only do workspace."
    )
    doctor.set_defaults(tool_name="system_doctor")

    # pipeline -------------------------------------------------------------
    pipeline_parser = groups.add_parser("pipeline", help="Esteira de produção.")
    pipeline_sub = pipeline_parser.add_subparsers(dest="pipeline_command")

    steps = pipeline_sub.add_parser(
        "steps", parents=[common], help="Lista steps/fases canônicos."
    )
    steps.set_defaults(tool_name="pipeline_steps")

    run = pipeline_sub.add_parser(
        "run", parents=[common], help="Executa um step/phase do pipeline legado."
    )
    run.add_argument("--step", choices=list(STEP_CHOICES), default=None)
    run.add_argument("--phase", choices=list(PHASE_CHOICES), default=None)
    run.add_argument("--topic", default=None)
    run.add_argument("--resume", action="store_true")
    run.add_argument("--no-ai-shots", dest="no_ai_shots", action="store_true")
    run.add_argument("--dry-run", dest="dry_run", action="store_true")
    run.add_argument(
        "--allow-mutations",
        dest="allow_mutations",
        action="store_true",
        help="Autoriza execução real (sem dry-run) que grava artefatos/chama provedores.",
    )
    run.set_defaults(tool_name="pipeline_run")

    # qa -------------------------------------------------------------------
    qa_parser = groups.add_parser("qa", help="Portões de qualidade.")
    qa_sub = qa_parser.add_subparsers(dest="qa_command")
    editorial = qa_sub.add_parser(
        "editorial", parents=[common], help="Gate editorial determinístico."
    )
    editorial.add_argument("--shotlist", default="")
    editorial.add_argument("--timeline", default="")
    editorial.set_defaults(tool_name="qa_editorial")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entrypoint programático; retorna exit code (não chama sys.exit)."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    tool_name = getattr(args, "tool_name", None)
    if not tool_name:
        parser.print_help()
        return 0

    params = vars(args)
    params.pop("tool_name", None)
    output_format = params.pop("format", "text")
    allow_mutations = bool(params.pop("allow_mutations", False))
    for key in _GROUP_DEST_KEYS:
        params.pop(key, None)

    registry = build_registry()
    result = registry.execute(tool_name, params, allow_mutations=allow_mutations)

    if output_format == "json":
        print(json.dumps(result.to_envelope(), ensure_ascii=False, indent=2))
    else:
        _print_text(result)

    return exit_code_for(result)
