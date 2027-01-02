"""DarkFactory — Agent-Native Surface Contracts (ADR-028, Fatia 1).

Contratos imutáveis para expor as capacidades da fábrica a agentes de IA via
CLI de domínio e MCP. O desenho é *fail-closed*: toda tool declara o seu
``SideEffect`` e apenas tools ``READ_ONLY`` podem ser executadas sem opt-in
explícito de mutação (``allow_mutations=True`` nas Fatias 2/3).

Invariantes garantidas em tempo de validação Pydantic v2:

- ``ToolSpec`` é congelado (``frozen=True``), rejeita campos extras, exige
  ``name`` em snake_case e ``input_schema`` JSON Schema com ``type="object"``.
- ``ToolResult`` nunca é ``ok=True`` com erro nem ``ok=False`` sem erro ou com
  ``data`` preenchido.
- ``ToolError`` não permite ``retryable=True`` para códigos determinísticos
  (``INVALID_INPUT``, ``NOT_ALLOWED``, ``NOT_FOUND``, ``CONFLICT``).
- ``ToolCatalog`` rejeita nomes duplicados e serializa em ordem estável.
"""

from __future__ import annotations

import copy
import re
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0"
TOOL_NAME_PATTERN = r"^[a-z][a-z0-9_]{1,63}$"

_TOOL_NAME_RE = re.compile(TOOL_NAME_PATTERN)


class ToolDomain(str, Enum):
    """Domínios funcionais da fábrica usados para roteamento de tools."""

    PIPELINE = "pipeline"
    RESEARCH = "research"
    SCRIPT = "script"
    MOTION = "motion"
    AUDIO = "audio"
    VIDEO = "video"
    EDITORIAL = "editorial"
    DISTRIBUTION = "distribution"
    TOPICS = "topics"
    SYSTEM = "system"


class SideEffect(str, Enum):
    """Classe de efeito colateral de uma tool (base do gate de mutação)."""

    READ_ONLY = "read_only"
    LOCAL_WRITE = "local_write"
    EXTERNAL_ACTION = "external_action"


class ToolErrorCode(str, Enum):
    """Códigos estáveis de erro para decisões de retry por agentes/CI."""

    INVALID_INPUT = "invalid_input"
    NOT_ALLOWED = "not_allowed"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    TIMEOUT = "timeout"
    UPSTREAM_ERROR = "upstream_error"
    INTERNAL_ERROR = "internal_error"


_NON_RETRYABLE_CODES = frozenset(
    {
        ToolErrorCode.INVALID_INPUT,
        ToolErrorCode.NOT_ALLOWED,
        ToolErrorCode.NOT_FOUND,
        ToolErrorCode.CONFLICT,
    }
)


def _validate_tool_name(value: str) -> str:
    if _TOOL_NAME_RE.fullmatch(value) is None:
        raise ValueError(
            "tool name must match ^[a-z][a-z0-9_]{1,63}$ (snake_case, 2-64 chars)"
        )
    return value


def _validate_description(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("description must not be blank")
    return cleaned


class ToolSpec(BaseModel):
    """Especificação declarativa e imutável de uma tool agent-native."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(max_length=64)
    description: str = Field(min_length=1, max_length=1024)
    domain: ToolDomain
    side_effect: SideEffect
    input_schema: dict[str, Any]

    @field_validator("name")
    @classmethod
    def _check_name(cls, value: str) -> str:
        return _validate_tool_name(value)

    @field_validator("description")
    @classmethod
    def _check_description(cls, value: str) -> str:
        return _validate_description(value)

    @field_validator("input_schema")
    @classmethod
    def _check_input_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        if value.get("type") != "object":
            raise ValueError("input_schema must declare top-level type='object'")
        if not isinstance(value.get("properties"), dict):
            # Pydantic only converts ValueError (not TypeError) into ValidationError.
            raise ValueError("input_schema must declare a 'properties' object")  # noqa: TRY004
        return value

    @property
    def mutating(self) -> bool:
        """``True`` quando a tool altera estado local ou externo."""
        return self.side_effect is not SideEffect.READ_ONLY

    @property
    def needs_mutation_opt_in(self) -> bool:
        """``True`` quando a tool exige ``allow_mutations=True`` para rodar."""
        return self.mutating

    @classmethod
    def from_model(
        cls,
        *,
        name: str,
        description: str,
        domain: ToolDomain,
        side_effect: SideEffect,
        model: type[BaseModel],
    ) -> ToolSpec:
        """Deriva ``input_schema`` do JSON Schema de um modelo Pydantic v2."""
        if not (isinstance(model, type) and issubclass(model, BaseModel)):
            raise TypeError("model must be a pydantic BaseModel subclass")
        return cls(
            name=name,
            description=description,
            domain=domain,
            side_effect=side_effect,
            input_schema=model.model_json_schema(),
        )

    def to_mcp_tool(self) -> dict[str, Any]:
        """Serializa a spec no formato de item de ``tools/list`` do MCP."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": copy.deepcopy(self.input_schema),
            "annotations": {
                "readOnlyHint": not self.mutating,
                "destructiveHint": self.mutating,
                "openWorldHint": self.side_effect is SideEffect.EXTERNAL_ACTION,
            },
        }


class ToolError(BaseModel):
    """Erro tipado e determinístico devolvido dentro de ``ToolResult``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: ToolErrorCode
    message: str = Field(min_length=1, max_length=2000)
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)

    @field_validator("message")
    @classmethod
    def _check_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be blank")
        return cleaned

    @model_validator(mode="after")
    def _check_retry_policy(self) -> ToolError:
        if self.retryable and self.code in _NON_RETRYABLE_CODES:
            raise ValueError(
                f"error code {self.code.value!r} is deterministic and cannot be retryable"
            )
        return self


class ToolResult(BaseModel):
    """Envelope canônico de retorno de uma tool (sucesso ou falha)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    tool: str = Field(max_length=64)
    ok: bool
    data: dict[str, Any] | None = None
    error: ToolError | None = None

    @field_validator("schema_version")
    @classmethod
    def _check_schema_version(cls, value: str) -> str:
        if value != SCHEMA_VERSION:
            raise ValueError(
                f"unsupported schema_version {value!r}; expected {SCHEMA_VERSION!r}"
            )
        return value

    @field_validator("tool")
    @classmethod
    def _check_tool(cls, value: str) -> str:
        return _validate_tool_name(value)

    @model_validator(mode="after")
    def _check_outcome(self) -> ToolResult:
        if self.ok:
            if self.error is not None:
                raise ValueError("ToolResult ok=True must not carry an error")
        else:
            if self.error is None:
                raise ValueError("ToolResult ok=False must carry an error")
            if self.data is not None:
                raise ValueError("ToolResult ok=False must not carry data")
        return self

    def to_envelope(self) -> dict[str, Any]:
        """Retorna o envelope JSON determinístico (ordem de chaves fixa)."""
        payload: dict[str, Any] = {
            "schema_version": self.schema_version,
            "tool": self.tool,
            "ok": self.ok,
        }
        if self.ok:
            if self.data is not None:
                payload["data"] = self.data
        else:
            assert self.error is not None
            payload["error"] = self.error.model_dump(mode="json")
        return payload


class ToolCatalog(BaseModel):
    """Catálogo imutável de ``ToolSpec`` sem duplicatas e em ordem estável."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tools: tuple[ToolSpec, ...] = ()

    @model_validator(mode="after")
    def _check_unique_names(self) -> ToolCatalog:
        seen: set[str] = set()
        for spec in self.tools:
            if spec.name in seen:
                raise ValueError(f"duplicate tool name: {spec.name!r}")
            seen.add(spec.name)
        return self

    def names(self) -> tuple[str, ...]:
        """Nomes das tools em ordem alfabética determinística."""
        return tuple(sorted(spec.name for spec in self.tools))

    def get(self, name: str) -> ToolSpec | None:
        """Retorna a spec pelo nome, ou ``None`` se não estiver no catálogo."""
        for spec in self.tools:
            if spec.name == name:
                return spec
        return None

    def to_mcp_tools(self) -> list[dict[str, Any]]:
        """Payload determinístico para ``tools/list`` do MCP."""
        return [
            spec.to_mcp_tool()
            for spec in sorted(self.tools, key=lambda item: item.name)
        ]

    def __len__(self) -> int:
        return len(self.tools)


def tool_ok(tool: str, data: dict[str, Any] | None = None) -> ToolResult:
    """Constrói um ``ToolResult`` de sucesso."""
    return ToolResult(tool=tool, ok=True, data=data)


def tool_error(
    tool: str,
    code: ToolErrorCode,
    message: str,
    *,
    retryable: bool = False,
    details: dict[str, Any] | None = None,
) -> ToolResult:
    """Constrói um ``ToolResult`` de falha com ``ToolError`` tipado."""
    return ToolResult(
        tool=tool,
        ok=False,
        error=ToolError(
            code=code,
            message=message,
            retryable=retryable,
            details=dict(details) if details else {},
        ),
    )
