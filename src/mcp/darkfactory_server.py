#!/usr/bin/env python3
"""DarkFactory Agent-Native MCP Server (ADR-028, Fatia 3).

Expõe o :class:`~src.darkfactory_cli.registry.CommandRegistry` da CLI como
ferramentas MCP sobre stdio JSON-RPC 2.0 (MCP 2024-11-05). CLI e MCP
compartilham os mesmos handlers, modelos Pydantic, gate de mutação e envelopes
``ToolResult`` — não há segunda implementação de regras de negócio.

Segurança:
- tools read-only podem ser chamadas livremente;
- tools mutáveis exigem ``allow_mutations: true`` (ou ``dry_run: true`` quando
  suportado);
- timeouts opcionais via ``DARKFACTORY_MCP_TIMEOUT_SEC`` (0 = desabilitado).
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

# ADR-01: Windows UTF-8 stdout/stderr (stdout é reservado para JSON-RPC).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
if hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [DarkFactoryMCP] %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("DarkFactoryMCP")

from src.agent_surface.mcp_runtime import mcp_timeout_seconds, run_with_timeout
from src.darkfactory_cli.catalog import build_registry

SERVER_NAME = "darkfactory-agent-surface"
SERVER_VERSION = "1.0.0"
MCP_PROTOCOL_VERSION = "2024-11-05"
TIMEOUT_ENV_VAR = "DARKFACTORY_MCP_TIMEOUT_SEC"

_REGISTRY = build_registry()


def build_tool_definitions() -> list[dict[str, Any]]:
    """Definições MCP derivadas do ``ToolCatalog`` (ordem alfabética)."""
    definitions: list[dict[str, Any]] = []
    for spec in sorted(_REGISTRY.catalog.tools, key=lambda item: item.name):
        tool = spec.to_mcp_tool()
        if spec.needs_mutation_opt_in:
            properties = tool["inputSchema"].setdefault("properties", {})
            properties["allow_mutations"] = {
                "type": "boolean",
                "default": False,
                "description": (
                    "Opt-in explícito para mutação de estado local/externo. "
                    "Obrigatório em tools mutáveis, a menos que dry_run=true."
                ),
            }
        definitions.append(tool)
    return definitions


def execute_tool(tool_name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    """Executa uma tool do registry e formata o resultado MCP."""
    arguments = dict(arguments or {})

    if _REGISTRY.get(tool_name) is None:
        return {
            "isError": True,
            "content": [{"type": "text", "text": f"Unknown tool: {tool_name}"}],
        }

    allow_mutations = bool(arguments.pop("allow_mutations", False))
    timeout = mcp_timeout_seconds(TIMEOUT_ENV_VAR, 0.0)

    result = run_with_timeout(
        _REGISTRY.execute,
        timeout,
        tool_name,
        arguments,
        allow_mutations=allow_mutations,
    )

    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(result.to_envelope(), ensure_ascii=False),
            }
        ],
        "isError": not result.ok,
    }


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Processa uma requisição JSON-RPC 2.0 do MCP."""
    if not isinstance(req, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {
                "code": -32600,
                "message": "Invalid Request: expected JSON object",
            },
        }

    req_id = req.get("id")
    method = req.get("method")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }

    if method == "notifications/initialized":
        logger.info("MCP client initialized.")
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": build_tool_definitions()},
        }

    if method == "tools/call":
        params = req.get("params", {}) or {}
        tool_name = params.get("name")
        arguments = params.get("arguments", {}) or {}

        if not tool_name:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32602,
                    "message": "Invalid params: 'name' is required",
                },
            }

        try:
            tool_result = execute_tool(tool_name, arguments)
            return {"jsonrpc": "2.0", "id": req_id, "result": tool_result}
        except Exception as exc:  # noqa: BLE001 - fronteira JSON-RPC
            logger.error("Tool %s failed: %s", tool_name, exc)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [
                        {"type": "text", "text": f"Tool execution failed: {exc!s}"}
                    ],
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


class DarkFactoryMCPServer:
    """Servidor MCP DarkFactory sobre stdio."""

    def run_stdio_loop(self) -> None:
        logger.info("Starting %s v%s on stdio...", SERVER_NAME, SERVER_VERSION)
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    req = json.loads(line)
                except json.JSONDecodeError as jde:
                    err = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {jde!s}"},
                    }
                    sys.stdout.write(json.dumps(err) + "\n")
                    sys.stdout.flush()
                    continue

                resp = handle_jsonrpc_request(req)
                if resp is not None:
                    sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                    sys.stdout.flush()
            except (KeyboardInterrupt, BrokenPipeError):
                break
            except Exception as exc:  # noqa: BLE001 - loop não pode morrer
                logger.error("Unhandled error in stdio loop: %s", exc)

        logger.info("MCP stdio loop terminated.")


def main() -> None:
    DarkFactoryMCPServer().run_stdio_loop()


if __name__ == "__main__":
    main()
