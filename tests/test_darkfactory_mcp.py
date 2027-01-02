"""IMP-0036 / ADR-028 Fatia 3 — DarkFactory domain MCP server.

The new ``darkfactory`` MCP server exposes the SAME ``CommandRegistry`` used by
the CLI, so CLI and MCP share validation, mutation gating and envelopes.

Contract pinned here:
- JSON-RPC 2.0 handshake / ping / notifications / method-not-found;
- tools/list derives from ToolCatalog and injects ``allow_mutations`` only on
  mutating tools;
- tools/call returns ToolResult JSON envelopes inside MCP text content;
- mutating tools are blocked (not_allowed) without explicit opt-in;
- the shared timeout helper is deterministic and the stdio loop answers.
"""

from __future__ import annotations

import io
import json
import time
from unittest.mock import patch

import pytest

from src.agent_surface.mcp_runtime import run_with_timeout
from src.mcp.darkfactory_server import (
    SERVER_NAME,
    DarkFactoryMCPServer,
    build_tool_definitions,
    handle_jsonrpc_request,
)


def _rpc(method: str, params: dict | None = None, req_id: int = 1) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}


def _call_tool(name: str, arguments: dict | None = None, req_id: int = 3) -> dict:
    resp = handle_jsonrpc_request(
        _rpc("tools/call", {"name": name, "arguments": arguments or {}}, req_id)
    )
    assert resp is not None
    return resp


def _envelope(resp: dict) -> dict:
    result = resp["result"]
    assert result["content"][0]["type"] == "text"
    return json.loads(result["content"][0]["text"])


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


def test_initialize_handshake():
    resp = handle_jsonrpc_request(_rpc("initialize", {"protocolVersion": "2024-11-05"}))
    assert resp is not None
    info = resp["result"]["serverInfo"]
    assert info["name"] == SERVER_NAME
    assert info["version"]
    assert resp["result"]["capabilities"]["tools"] == {"listChanged": False}


def test_initialized_notification_has_no_response():
    assert (
        handle_jsonrpc_request(_rpc("notifications/initialized", req_id=None)) is None
    )


def test_ping():
    resp = handle_jsonrpc_request(_rpc("ping", req_id=7))
    assert resp["result"] == {}
    assert resp["id"] == 7


def test_unknown_method():
    resp = handle_jsonrpc_request(_rpc("nope/method", req_id=9))
    assert resp["error"]["code"] == -32601


# ---------------------------------------------------------------------------
# tools/list
# ---------------------------------------------------------------------------


def test_tools_list_matches_catalog_and_injects_mutation_flag():
    tools = build_tool_definitions()
    names = [tool["name"] for tool in tools]
    assert names == ["pipeline_run", "pipeline_steps", "qa_editorial", "system_doctor"]

    by_name = {tool["name"]: tool for tool in tools}
    for tool in tools:
        assert tool["inputSchema"]["type"] == "object"
        assert "annotations" in tool

    run_schema = by_name["pipeline_run"]["inputSchema"]
    assert "allow_mutations" in run_schema["properties"]
    assert run_schema["properties"]["allow_mutations"]["type"] == "boolean"
    assert by_name["pipeline_run"]["annotations"]["openWorldHint"] is True

    for read_only_name in ("pipeline_steps", "qa_editorial", "system_doctor"):
        schema = by_name[read_only_name]["inputSchema"]
        assert "allow_mutations" not in schema["properties"]


def test_tools_list_jsonrpc():
    resp = handle_jsonrpc_request(_rpc("tools/list", req_id=2))
    assert len(resp["result"]["tools"]) == 4


# ---------------------------------------------------------------------------
# tools/call
# ---------------------------------------------------------------------------


def test_call_pipeline_steps_returns_envelope():
    resp = _call_tool("pipeline_steps")
    assert resp["result"]["isError"] is False
    envelope = _envelope(resp)
    assert envelope["ok"] is True
    assert envelope["tool"] == "pipeline_steps"
    assert envelope["data"]["step_count"] == 17


def test_call_system_doctor():
    resp = _call_tool("system_doctor")
    envelope = _envelope(resp)
    assert envelope["ok"] is True
    assert "checks" in envelope["data"]


def test_call_qa_editorial_on_tracked_shotlist():
    resp = _call_tool(
        "qa_editorial",
        {"shotlist": "data/scripts/ep001_chernobyl_ptbr_shotlist.json"},
    )
    envelope = _envelope(resp)
    assert envelope["ok"] is True
    assert isinstance(envelope["data"]["passed"], bool)


def test_call_pipeline_run_blocked_without_opt_in():
    resp = _call_tool("pipeline_run", {"step": "research"})
    assert resp["result"]["isError"] is True
    envelope = _envelope(resp)
    assert envelope["ok"] is False
    assert envelope["error"]["code"] == "not_allowed"


def test_call_unknown_tool_is_error_result():
    resp = _call_tool("ghost_tool", {})
    assert resp["result"]["isError"] is True
    assert "Unknown tool" in resp["result"]["content"][0]["text"]


def test_invalid_params_return_error_envelope():
    # qa_editorial with a non-string path type -> pydantic validation error
    resp = _call_tool("qa_editorial", {"shotlist": ["not", "a", "path"]})
    envelope = _envelope(resp)
    assert envelope["ok"] is False
    assert envelope["error"]["code"] == "invalid_input"


# ---------------------------------------------------------------------------
# Timeout helper
# ---------------------------------------------------------------------------


def test_run_with_timeout_returns_value_for_fast_call():
    assert run_with_timeout(lambda x: x + 1, 1.0, 41) == 42


def test_run_with_timeout_raises_on_slow_call():
    def _slow():
        time.sleep(5)
        return "never"

    with pytest.raises(TimeoutError):
        run_with_timeout(_slow, 0.2)


def test_run_with_timeout_disabled_at_zero():
    assert run_with_timeout(lambda: "ok", 0) == "ok"


# ---------------------------------------------------------------------------
# stdio loop
# ---------------------------------------------------------------------------


def test_stdio_loop_answers_initialize_and_ping():
    server = DarkFactoryMCPServer()
    stream = (
        json.dumps(_rpc("initialize", {}, 1))
        + "\n"
        + json.dumps(_rpc("ping", {}, 2))
        + "\n"
    )
    fake_in = io.StringIO(stream)
    fake_out = io.StringIO()
    with patch("sys.stdin", fake_in), patch("sys.stdout", fake_out):
        server.run_stdio_loop()

    lines = [line for line in fake_out.getvalue().splitlines() if line.strip()]
    assert len(lines) == 2
    assert json.loads(lines[0])["result"]["serverInfo"]["name"] == SERVER_NAME
    assert json.loads(lines[1])["result"] == {}
