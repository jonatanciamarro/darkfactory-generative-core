"""Shift-Left TDD contracts for the DarkFactory Cinema Dashboard DTOs (IMP-0013).

RED phase: ``src/dashboard/readers.py`` and ``runner.py`` still return bare
``dict`` payloads, so these tests must fail until the immutable Pydantic v2
response models are implemented in ``src/dashboard/schemas.py``.

Invariants covered:
- Frozen DTOs rejecting in-place mutation.
- Closed contracts (``extra="forbid"``) and closed enums.
- JSON shape backward-compatible with the SPA payloads.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.dashboard import readers, runner, schemas


def _engine_status() -> schemas.AuthEngineStatus:
    return schemas.AuthEngineStatus(
        name="Google Flow (Veo 3.1 & Omni Flash 1.2)",
        authenticated=True,
        session_file="chrome_session/google_flow/storage_state.json",
        url="https://flow.google.com",
        status_label="AUTENTICADO",
    )


# ---------------------------------------------------------------------------
# 1. Auth contracts
# ---------------------------------------------------------------------------


def test_auth_status_response_is_frozen_closed_contract() -> None:
    engine = _engine_status()
    report = schemas.AuthStatusResponse(
        google_flow=engine,
        runninghub=engine,
        flowmusic=engine,
        all_authenticated=True,
        preflight_gate_status="READY",
    )
    assert report.preflight_gate_status == "READY"

    with pytest.raises(ValidationError):
        report.all_authenticated = False  # type: ignore[misc]

    with pytest.raises(ValidationError):
        schemas.AuthStatusResponse(
            google_flow=engine,
            runninghub=engine,
            flowmusic=engine,
            all_authenticated=True,
            preflight_gate_status="MAYBE",  # type: ignore[arg-type]
        )

    with pytest.raises(ValidationError):
        schemas.AuthEngineStatus(
            name="x",
            authenticated=True,
            session_file="s",
            url="u",
            status_label="ok",
            unexpected_field=1,  # type: ignore[call-arg]
        )


def test_get_auth_status_returns_typed_dto_preserving_json_shape() -> None:
    status = readers.get_auth_status()

    assert isinstance(status, schemas.AuthStatusResponse)
    payload = status.model_dump(mode="json")
    assert set(payload) == {
        "google_flow",
        "runninghub",
        "flowmusic",
        "all_authenticated",
        "preflight_gate_status",
    }
    for key in ("google_flow", "runninghub", "flowmusic"):
        assert set(payload[key]) == {
            "name",
            "authenticated",
            "session_file",
            "url",
            "status_label",
        }
        assert isinstance(payload[key]["authenticated"], bool)
    assert payload["preflight_gate_status"] in {"READY", "PENDING_LOGIN"}


# ---------------------------------------------------------------------------
# 1b. get_auth_status characterization (IMP-0025 decomposition guard)
# ---------------------------------------------------------------------------


def _write_storage(base: Path, engine: str, payload: object) -> Path:
    state = base / "chrome_session" / engine / "storage_state.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(payload), encoding="utf-8")
    return state


def test_get_auth_status_google_sid_cookie_authenticates_flow(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(readers, "BASE_DIR", tmp_path)
    monkeypatch.delenv("RUNNINGHUB_API_KEY", raising=False)
    _write_storage(
        tmp_path,
        "google_flow",
        {"cookies": [{"name": "SID", "domain": ".google.com"}]},
    )

    status = readers.get_auth_status()

    assert status.google_flow.authenticated is True
    assert status.google_flow.status_label == "AUTENTICADO"
    assert status.runninghub.authenticated is False
    assert status.all_authenticated is False
    assert status.preflight_gate_status == "PENDING_LOGIN"


def test_get_auth_status_flowmusic_anonymous_origin_does_not_authenticate(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(readers, "BASE_DIR", tmp_path)
    _write_storage(
        tmp_path,
        "flowmusic",
        {
            "cookies": [],
            "origins": [
                {
                    "origin": "https://flowmusic.app",
                    "localStorage": [
                        {
                            "name": "session_token",
                            "value": '{"user_state":"anonymous"}',
                        }
                    ],
                }
            ],
        },
    )
    assert readers.get_auth_status().flowmusic.authenticated is False

    _write_storage(
        tmp_path,
        "flowmusic",
        {
            "cookies": [],
            "origins": [
                {
                    "origin": "https://flowmusic.app",
                    "localStorage": [
                        {
                            "name": "session_token",
                            "value": '{"user_state":"authenticated","id":1}',
                        }
                    ],
                }
            ],
        },
    )
    assert readers.get_auth_status().flowmusic.authenticated is True


def test_get_auth_status_runninghub_api_key_env_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(readers, "BASE_DIR", tmp_path)
    monkeypatch.setenv("RUNNINGHUB_API_KEY", "test-key")

    assert readers.get_auth_status().runninghub.authenticated is True


def test_get_auth_status_malformed_storage_does_not_fall_back_to_default_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(readers, "BASE_DIR", tmp_path)
    monkeypatch.delenv("RUNNINGHUB_API_KEY", raising=False)
    flow_dir = tmp_path / "chrome_session" / "google_flow"
    flow_dir.mkdir(parents=True)
    (flow_dir / "storage_state.json").write_text("not-json{", encoding="utf-8")
    (flow_dir / "Default").mkdir()

    assert readers.get_auth_status().google_flow.authenticated is False


# ---------------------------------------------------------------------------
# 2. Cockpit KPIs
# ---------------------------------------------------------------------------


def test_get_kpis_returns_typed_snapshot(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(readers, "DAEMON_STATE_FILE", tmp_path / "daemon_state.json")

    kpis = readers.get_kpis()
    assert isinstance(kpis, schemas.KpiSnapshot)
    assert isinstance(kpis.auth_status, schemas.AuthStatusResponse)
    assert isinstance(kpis.google_flow_quota, schemas.FlowQuotaStatus)
    assert isinstance(kpis.golden_standards, schemas.GoldenStandardsReport)
    assert isinstance(kpis.green_dollar_rate, float)

    payload = kpis.model_dump(mode="json")
    for key in (
        "total_productions",
        "completed_episodes",
        "pending_approvals",
        "quarantined_count",
        "scripts_count",
        "green_dollar_rate",
        "daemon_status",
        "daemon_last_heartbeat",
        "current_topic",
        "google_flow_quota",
        "auth_status",
        "golden_standards",
    ):
        assert key in payload

    assert set(payload["golden_standards"]) == {
        "standard_1_auth",
        "standard_2_dual_shot",
        "standard_3_cosyvoice",
        "standard_4_flowmusic",
        "standard_5_cc0_foley",
        "standard_6_rh_gpu_saver",
    }


# ---------------------------------------------------------------------------
# 3. Operation results
# ---------------------------------------------------------------------------


def test_operation_result_closed_enum_and_frozen() -> None:
    result = schemas.OperationResult(
        status=schemas.OperationStatus.STARTED, task_name="full_production_cycle"
    )
    assert result.status is schemas.OperationStatus.STARTED

    with pytest.raises(ValidationError):
        result.status = schemas.OperationStatus.ERROR  # type: ignore[misc]

    with pytest.raises(ValidationError):
        schemas.OperationResult(status="not-a-status")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        schemas.OperationResult(status="started", unexpected_field=1)  # type: ignore[arg-type, call-arg]


def test_runner_operations_return_operation_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner, "is_task_running", lambda _name: True)

    topic_res = runner.execute_topic_production("1983 Soviet false alarm")
    assert isinstance(topic_res, schemas.OperationResult)
    assert topic_res.status is schemas.OperationStatus.ERROR

    daemon_res = runner.control_daemon("start")
    assert isinstance(daemon_res, schemas.OperationResult)
    assert daemon_res.status is schemas.OperationStatus.ALREADY_RUNNING

    login_res = runner.launch_auth_login("all")
    assert isinstance(login_res, schemas.OperationResult)
    assert login_res.status is schemas.OperationStatus.ALREADY_RUNNING


def test_runner_invalid_phase_and_unknown_daemon_action_return_error() -> None:
    phase_res = runner.execute_phase(99)
    assert isinstance(phase_res, schemas.OperationResult)
    assert phase_res.status is schemas.OperationStatus.ERROR

    daemon_res = runner.control_daemon("bogus-action")
    assert isinstance(daemon_res, schemas.OperationResult)
    assert daemon_res.status is schemas.OperationStatus.ERROR


def test_narration_task_returns_typed_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "_run_cmd_background", lambda *args, **kwargs: None)

    result = asyncio.run(
        runner.run_narration_task("Inside the bunker, the alarm sounded.")
    )
    assert isinstance(result, schemas.NarrationTaskResult)
    assert result.success is True
    assert result.task_id.startswith("narration-")


# ---------------------------------------------------------------------------
# 4. HTTP boundary keeps the SPA contract
# ---------------------------------------------------------------------------


def test_api_endpoints_serialize_dtos_without_breaking_spa_contract() -> None:
    from fastapi.testclient import TestClient

    from src.dashboard.app import app

    with TestClient(app) as client:
        status_res = client.get("/api/status")
        assert status_res.status_code == 200
        assert set(status_res.json()) == {"kpis", "active_tasks"}

        auth_res = client.get("/api/auth/status")
        assert auth_res.status_code == 200
        assert "all_authenticated" in auth_res.json()

        daemon_res = client.post("/api/daemon-control", json={"action": "bogus-action"})
        assert daemon_res.status_code == 200
        assert daemon_res.json()["status"] == "error"
