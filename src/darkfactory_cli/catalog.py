"""Catálogo de comandos agent-native da CLI/MCP (ADR-028).

Este é o **único** lugar onde specs, modelos de entrada e handlers são
amarrados. A CLI (:mod:`src.darkfactory_cli.app`) e o MCP server (Fatia 3)
consomem este mesmo registry, garantindo paridade entre as superfícies.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from src.agent_surface import SideEffect, ToolDomain, ToolSpec
from src.darkfactory_cli import handlers
from src.darkfactory_cli.registry import CommandRegistry


class _EmptyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PipelineRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: str | None = None
    phase: str | None = None
    topic: str | None = None
    resume: bool = False
    no_ai_shots: bool = False
    dry_run: bool = False


class QaEditorialRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shotlist: str = ""
    timeline: str = ""


def _spec(
    *,
    name: str,
    description: str,
    domain: ToolDomain,
    side_effect: SideEffect,
    model: type[BaseModel],
) -> ToolSpec:
    return ToolSpec.from_model(
        name=name,
        description=description,
        domain=domain,
        side_effect=side_effect,
        model=model,
    )


def build_registry() -> CommandRegistry:
    """Constrói o registry padrão com todos os comandos da Fatia 2."""
    registry = CommandRegistry()

    registry.register(
        _spec(
            name="system_doctor",
            description=(
                "Diagnóstico read-only do ambiente DarkFactory: Python, venv, "
                "FFmpeg, branch git e diretórios canônicos."
            ),
            domain=ToolDomain.SYSTEM,
            side_effect=SideEffect.READ_ONLY,
            model=_EmptyRequest,
        ),
        handlers.system_doctor,
        _EmptyRequest,
    )

    registry.register(
        _spec(
            name="pipeline_steps",
            description=(
                "Lista os steps e phases canônicos do orquestrador "
                "run_pilot_pipeline.py (sem executar nada)."
            ),
            domain=ToolDomain.PIPELINE,
            side_effect=SideEffect.READ_ONLY,
            model=_EmptyRequest,
        ),
        handlers.pipeline_steps,
        _EmptyRequest,
    )

    registry.register(
        _spec(
            name="pipeline_run",
            description=(
                "Executa um step/phase do pipeline legado "
                "(run_pilot_pipeline.py). Requer --dry-run ou "
                "--allow-mutations; produção real pode chamar provedores "
                "externos e gravar artefatos."
            ),
            domain=ToolDomain.PIPELINE,
            side_effect=SideEffect.EXTERNAL_ACTION,
            model=PipelineRunRequest,
        ),
        handlers.pipeline_run,
        PipelineRunRequest,
    )

    registry.register(
        _spec(
            name="qa_editorial",
            description=(
                "Roda o gate editorial determinístico (mojibake, timeline "
                "sound-first e regras visuais) em shotlist/timeline do episódio."
            ),
            domain=ToolDomain.EDITORIAL,
            side_effect=SideEffect.READ_ONLY,
            model=QaEditorialRequest,
        ),
        handlers.qa_editorial,
        QaEditorialRequest,
    )

    return registry
