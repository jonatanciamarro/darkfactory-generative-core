"""Registry e executor de comandos agent-native (ADR-028).

O :class:`CommandRegistry` é a única ponte entre o parser argparse (Fatia 2),
o futuro MCP server (Fatia 3) e os handlers reais. Ele aplica, em ordem:

1. validação dos parâmetros contra o modelo Pydantic do comando;
2. gate de mutação (``allow_mutations`` / ``dry_run``);
3. execução do handler com tradução de exceções para ``ToolResult``.
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from src.agent_surface import (
    TOOL_NAME_PATTERN,
    SideEffect,
    ToolCatalog,
    ToolDomain,
    ToolErrorCode,
    ToolResult,
    ToolSpec,
    tool_error,
)
from src.agent_surface.paths import PathConfinementError

Handler = Callable[[dict[str, Any]], ToolResult]

_TOOL_NAME_RE = re.compile(TOOL_NAME_PATTERN)
_SAFE_FALLBACK_NAME = "unknown_tool"


@dataclass(frozen=True)
class RegisteredCommand:
    """Liga uma ``ToolSpec`` ao handler e ao modelo de entrada."""

    spec: ToolSpec
    handler: Handler
    request_model: type[BaseModel] | None = None


class CommandRegistry:
    """Catálogo executável de comandos da superfície DarkFactory."""

    def __init__(self) -> None:
        self._commands: dict[str, RegisteredCommand] = {}

    def register(
        self,
        spec: ToolSpec,
        handler: Handler,
        request_model: type[BaseModel] | None = None,
    ) -> None:
        if spec.name in self._commands:
            raise ValueError(f"duplicate command registration: {spec.name}")
        self._commands[spec.name] = RegisteredCommand(spec, handler, request_model)

    def register_raw(
        self,
        name: str,
        handler: Handler,
        *,
        side_effect: SideEffect = SideEffect.READ_ONLY,
        domain: ToolDomain = ToolDomain.SYSTEM,
        description: str = "Comando registrado diretamente no registry.",
    ) -> None:
        """Atalho para registrar handler sem modelo/spec explícitos (testes)."""
        spec = ToolSpec(
            name=name,
            description=description,
            domain=domain,
            side_effect=side_effect,
            input_schema={"type": "object", "properties": {}},
        )
        self.register(spec, handler)

    @property
    def catalog(self) -> ToolCatalog:
        """Catálogo imutável de specs (ordenação determinística no uso)."""
        return ToolCatalog(tools=tuple(item.spec for item in self._commands.values()))

    def get(self, name: str) -> RegisteredCommand | None:
        return self._commands.get(name)

    def execute(
        self,
        name: str,
        params: dict[str, Any] | None,
        *,
        allow_mutations: bool = False,
    ) -> ToolResult:
        """Executa um comando por nome, sempre devolvendo ``ToolResult``."""
        safe_name = (
            name
            if isinstance(name, str) and _TOOL_NAME_RE.fullmatch(name)
            else _SAFE_FALLBACK_NAME
        )
        command = self._commands.get(name) if isinstance(name, str) else None
        if command is None:
            return tool_error(
                safe_name,
                ToolErrorCode.NOT_FOUND,
                f"unknown tool/command: {name!r}",
            )

        payload = params or {}

        if command.request_model is not None:
            try:
                model = command.request_model.model_validate(payload)
            except ValidationError as exc:
                return tool_error(
                    command.spec.name,
                    ToolErrorCode.INVALID_INPUT,
                    "invalid parameters for command",
                    details={
                        "errors": [
                            {
                                "loc": list(err["loc"]),
                                "msg": err["msg"],
                                "type": err["type"],
                            }
                            for err in exc.errors()
                        ]
                    },
                )
            payload = model.model_dump()

        if (
            command.spec.needs_mutation_opt_in
            and not allow_mutations
            and not bool(payload.get("dry_run"))
        ):
            return tool_error(
                command.spec.name,
                ToolErrorCode.NOT_ALLOWED,
                (
                    f"tool {command.spec.name!r} mutates local/external state; "
                    "rerun with --allow-mutations or --dry-run"
                ),
            )

        try:
            result = command.handler(payload)
        except PathConfinementError as exc:
            return tool_error(command.spec.name, ToolErrorCode.NOT_ALLOWED, str(exc))
        except FileNotFoundError as exc:
            return tool_error(command.spec.name, ToolErrorCode.NOT_FOUND, str(exc))
        except subprocess.TimeoutExpired as exc:
            return tool_error(
                command.spec.name,
                ToolErrorCode.TIMEOUT,
                f"command timed out after {exc.timeout}s",
            )
        except ValueError as exc:
            return tool_error(command.spec.name, ToolErrorCode.INVALID_INPUT, str(exc))
        except Exception as exc:  # noqa: BLE001 - fronteira do executor: nunca vazar exceção crua
            return tool_error(
                command.spec.name,
                ToolErrorCode.INTERNAL_ERROR,
                f"{type(exc).__name__}: {exc}",
            )

        if not isinstance(result, ToolResult):
            return tool_error(
                command.spec.name,
                ToolErrorCode.INTERNAL_ERROR,
                "command handler returned a non-ToolResult value",
            )
        return result
