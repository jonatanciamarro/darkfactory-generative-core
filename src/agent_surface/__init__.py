"""DarkFactory Agent-Native Surface Package (ADR-028).

Contratos canônicos consumidos pela CLI de domínio (Fatia 2) e pelo MCP server
do DarkFactory (Fatia 3). Nenhuma tool de domínio é registrada aqui: este
pacote define apenas o contrato imutável de especificação, erro e resultado.
"""

from src.agent_surface.contracts import (
    SCHEMA_VERSION,
    TOOL_NAME_PATTERN,
    SideEffect,
    ToolCatalog,
    ToolDomain,
    ToolError,
    ToolErrorCode,
    ToolResult,
    ToolSpec,
    tool_error,
    tool_ok,
)

__all__ = [
    "SCHEMA_VERSION",
    "TOOL_NAME_PATTERN",
    "SideEffect",
    "ToolCatalog",
    "ToolDomain",
    "ToolError",
    "ToolErrorCode",
    "ToolResult",
    "ToolSpec",
    "tool_error",
    "tool_ok",
]
