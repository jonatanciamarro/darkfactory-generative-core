"""Shift-Left TDD contracts for the dashboard state/topic/SFX DTOs (IMP-0013).

RED phase: ``readers.read_daemon_state`` and ``reset_pipeline_data`` still return
bare dicts, and the topic/SFX endpoints still return untyped envelopes.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.dashboard import readers, schemas


@pytest.fixture
def isolated_readers(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point every mutating readers directory at tmp_path (never the real data/)."""
    data = tmp_path / "data"
    targets = {
        "DATA_DIR": data,
        "OUTPUT_DIR": data / "output",
        "FINAL_VIDEOS_DIR": data / "final" / "videos",
        "FINAL_AUDIO_DIR": data / "final" / "audio",
        "AUDIO_DIR": data / "audio",
        "AUDIO_MASTERED_DIR": data / "audio" / "mastered",
        "BROLL_DIR": data / "broll",
        "QUARANTINE_DIR": data / "quarantine",
        "SUBTITLES_DIR": data / "subtitles",
        "ALGORITHM_PACKAGES_DIR": data / "processed" / "algorithm_packages",
        "DISPUTE_KITS_DIR": data / "processed" / "dispute_kits",
        "SCRIPTS_DIR": data / "scripts",
        "DAEMON_STATE_FILE": data / "processed" / "darkfactory_daemon_state.json",
    }
    for name, path in targets.items():
        monkeypatch.setattr(readers, name, path)

    # Safety net: every purge target must be confined to tmp_path.
    for name in targets:
        assert Path(getattr(readers, name)).is_relative_to(tmp_path), name
    return data


# ---------------------------------------------------------------------------
# 1. Daemon state persistence contract
# ---------------------------------------------------------------------------


def test_daemon_state_is_typed_and_roundtrips(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(readers, "DAEMON_STATE_FILE", tmp_path / "state.json")

    state = readers.read_daemon_state()
    assert isinstance(state, schemas.DaemonState)
    assert state.status == "idle"

    state.status = "running"  # mutable by design: consumers update then save
    state.pending_approval_queue.append("ep_001")
    readers.save_daemon_state(state)

    reloaded = readers.read_daemon_state()
    assert isinstance(reloaded, schemas.DaemonState)
    assert reloaded.status == "running"
    assert reloaded.pending_approval_queue == ["ep_001"]
    assert reloaded.last_heartbeat is not None


def test_daemon_state_preserves_unknown_persisted_keys(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text(
        json.dumps({"status": "idle", "future_field": 42}), encoding="utf-8"
    )
    monkeypatch.setattr(readers, "DAEMON_STATE_FILE", state_file)

    state = readers.read_daemon_state()
    assert state.status == "idle"
    readers.save_daemon_state(state)

    payload = json.loads(state_file.read_text(encoding="utf-8"))
    assert payload["future_field"] == 42


def test_daemon_state_survives_corrupted_payload(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text(
        json.dumps({"completed_episodes": "not-a-list"}), encoding="utf-8"
    )
    monkeypatch.setattr(readers, "DAEMON_STATE_FILE", state_file)

    state = readers.read_daemon_state()
    assert isinstance(state, schemas.DaemonState)
    assert state.completed_episodes == []


# ---------------------------------------------------------------------------
# 2. Reset pipeline contract
# ---------------------------------------------------------------------------


def test_reset_pipeline_returns_typed_result(isolated_readers: Path) -> None:
    readers.OUTPUT_DIR.mkdir(parents=True)
    (readers.OUTPUT_DIR / "junk.mp4").write_bytes(b"x")

    result = readers.reset_pipeline_data(include_scripts=False)

    assert isinstance(result, schemas.ResetPipelineResult)
    assert result.status is schemas.AssetOperationStatus.SUCCESS
    assert result.deleted_count >= 1
    assert result.daemon_state_reset is True
    assert not (readers.OUTPUT_DIR / "junk.mp4").exists()


def test_reset_pipeline_result_is_frozen_and_closed() -> None:
    result = schemas.ResetPipelineResult(
        status=schemas.AssetOperationStatus.SUCCESS,
        include_scripts=True,
        deleted_count=0,
        deleted_items=[],
        daemon_state_reset=True,
    )
    with pytest.raises(ValidationError):
        result.deleted_count = 1  # type: ignore[misc]
    with pytest.raises(ValidationError):
        schemas.ResetPipelineResult(
            status="success",
            include_scripts=True,
            deleted_count=0,
            deleted_items=[],
            daemon_state_reset=True,
            unexpected=1,  # type: ignore[call-arg]
        )


# ---------------------------------------------------------------------------
# 3. Topic & SFX endpoint envelopes
# ---------------------------------------------------------------------------


def test_topic_endpoints_return_typed_envelopes() -> None:
    from fastapi.testclient import TestClient

    from src.dashboard import app as app_module
    from src.dashboard.app import app

    with TestClient(app) as client:
        suggestions = client.get("/api/topics/suggestions?count=3")
        assert suggestions.status_code == 200
        payload = suggestions.json()
        assert set(payload) == {"categories", "topics"}
        assert len(payload["topics"]) == 3
        for category in payload["categories"]:
            assert {"id", "label", "count"} <= set(category)
        for topic in payload["topics"]:
            assert {"topic_id", "title", "nolan_threads", "key_entities"} <= set(topic)

        generated = client.post("/api/topics/generate", json={"count": 2})
        assert generated.status_code == 200
        assert set(generated.json()) == {"topics", "source"}

        validated = client.post(
            "/api/topics/validate", json={"topic": "1983 Soviet Nuclear False Alarm"}
        )
        assert validated.status_code == 200
        assert {
            "original_topic",
            "sanitized_topic",
            "is_green_dollar",
            "green_dollar_score",
            "flagged_terms",
        } <= set(validated.json())

    # Contract: handlers return DTOs, not bare dicts.
    import asyncio

    assert isinstance(
        asyncio.run(app_module.get_topic_suggestions(count=2)),
        schemas.TopicBatchResponse,
    )
    assert isinstance(
        asyncio.run(
            app_module.generate_topics_endpoint(schemas.TopicGenerateRequest(count=2))
        ),
        schemas.TopicGenerationResponse,
    )
    assert isinstance(
        asyncio.run(
            app_module.validate_topic_endpoint(
                {"topic": "1983 Soviet Nuclear False Alarm"}
            )
        ),
        schemas.TopicComplianceReport,
    )


def test_sfx_endpoints_return_typed_envelopes() -> None:
    from fastapi.testclient import TestClient

    from src.dashboard.app import app
    from src.video import dashboard_routes

    with TestClient(app) as client:
        catalog = client.get("/api/sfx/catalog")
        assert catalog.status_code == 200
        assert set(catalog.json()) == {"total_count", "categories", "items"}

        search = client.get("/api/sfx/search?q=whoosh&limit=5")
        assert search.status_code == 200
        assert set(search.json()) == {"query", "category", "count", "results"}

    import asyncio

    assert isinstance(
        asyncio.run(dashboard_routes.get_sfx_catalog_endpoint()),
        schemas.SfxCatalogResponse,
    )
    assert isinstance(
        asyncio.run(dashboard_routes.search_sfx_endpoint(q="whoosh", limit=5)),
        schemas.SfxSearchResponse,
    )
