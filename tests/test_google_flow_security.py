"""IMP-0036 / ADR-028 Fatia 3 — security hardening of the Google Flow MCP.

Pins the fail-closed contract added to ``google_flow_server.py``:

- mutating tools require ``allow_mutations=true`` (``dry_run=true`` remains
  safe for scene generation);
- write directories are confined to workspace/temp/allow-list roots;
- the JSON-RPC dispatch enforces an optional timeout.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from src.agent_surface.paths import PathConfinementError
from src.mcp import google_flow_server as gfs
from src.mcp.google_flow_server import (
    get_mcp_tools_definitions,
    handle_jsonrpc_request,
)

ROOT = Path(__file__).resolve().parent.parent


def _call(name: str, arguments: dict, req_id: int = 100) -> dict:
    resp = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert resp is not None
    return resp


def _error_text(resp: dict) -> str:
    return resp["result"]["content"][0]["text"]


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------


def test_allow_mutations_flag_only_on_mutating_tools():
    tools = {tool["name"]: tool for tool in get_mcp_tools_definitions()}

    for name in ("flow_generate_scene", "flow_sync_clips", "flow_sync_studio"):
        props = tools[name]["inputSchema"]["properties"]
        assert "allow_mutations" in props, name
        assert props["allow_mutations"]["type"] == "boolean"

    for name in ("flow_audit_inventory", "flow_get_pending_scenes"):
        props = tools[name]["inputSchema"]["properties"]
        assert "allow_mutations" not in props, name


# ---------------------------------------------------------------------------
# Mutation gate
# ---------------------------------------------------------------------------


def test_sync_clips_blocked_without_opt_in(tmp_path):
    source = tmp_path / "downloads"
    target = tmp_path / "broll"
    source.mkdir()
    target.mkdir()
    clip = source / "scene_3.mp4"
    clip.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"X" * 1000)

    resp = _call(
        "flow_sync_clips",
        {"source_dir": str(source), "target_dir": str(target)},
    )

    assert resp["result"]["isError"] is True
    payload = json.loads(_error_text(resp))
    assert payload["error"]["code"] == "not_allowed"
    assert not (target / "scene_3.mp4").exists()


def test_generate_scene_live_blocked_without_opt_in(tmp_path):
    resp = _call(
        "flow_generate_scene",
        {
            "scene_id": 7,
            "shot_type": "shot_a",
            "dry_run": False,
            "output_dir": str(tmp_path),
        },
    )

    assert resp["result"]["isError"] is True
    payload = json.loads(_error_text(resp))
    assert payload["error"]["code"] == "not_allowed"


def test_sync_studio_blocked_without_opt_in():
    resp = _call("flow_sync_studio", {"max_clips": 1})
    assert resp["result"]["isError"] is True
    payload = json.loads(_error_text(resp))
    assert payload["error"]["code"] == "not_allowed"


def test_generate_scene_dry_run_still_allowed_without_flag(tmp_path):
    # dry_run is the safe path and must not require allow_mutations.
    resp = _call(
        "flow_generate_scene",
        {
            "scene_id": 11,
            "shot_type": "shot_a",
            "prompt": "dry run security test",
            "dry_run": True,
            "output_dir": str(tmp_path),
        },
    )
    assert resp["result"].get("isError") is not True
    data = json.loads(_error_text(resp))
    assert data["success"] is True
    assert data["is_dry_run"] is True


# ---------------------------------------------------------------------------
# Path confinement
# ---------------------------------------------------------------------------


def test_write_dir_confined_to_allowed_roots():
    resolved = gfs._resolve_write_dir("data/broll")
    assert resolved == (ROOT / "data" / "broll").resolve()

    with pytest.raises(PathConfinementError):
        gfs._resolve_write_dir("../../../../Windows/System32")


def test_sync_clips_traversal_target_blocked(tmp_path):
    source = tmp_path / "downloads"
    source.mkdir()

    resp = _call(
        "flow_sync_clips",
        {
            "source_dir": str(source),
            "target_dir": "../../../../Windows/System32",
            "allow_mutations": True,
        },
    )

    assert resp["result"]["isError"] is True
    assert "allowed roots" in _error_text(resp)


# ---------------------------------------------------------------------------
# Timeout wiring
# ---------------------------------------------------------------------------


def test_dispatch_enforces_timeout(monkeypatch):
    def _slow(*_args, **_kwargs):
        time.sleep(5)
        return {"content": [{"type": "text", "text": "should not finish"}]}

    monkeypatch.setattr(gfs, "execute_tool", _slow)
    monkeypatch.setenv("DARKFACTORY_FLOW_MCP_TIMEOUT_SEC", "0.2")

    resp = _call("flow_audit_inventory", {})
    assert resp["result"]["isError"] is True
    assert "timeout" in _error_text(resp).lower()
