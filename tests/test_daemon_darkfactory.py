#!/usr/bin/env python3
"""Unit tests for DarkFactory 24/7 Autonomous Supervisor Daemon."""
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

# ADR-01: Windows UTF-8 stdout/stderr
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from daemon_darkfactory import DarkFactoryDaemon


def test_daemon_initialization_and_state(tmp_path):
    state_file = tmp_path / "daemon_state.json"
    daemon = DarkFactoryDaemon(state_file=state_file, dry_run=True)

    state = daemon.load_state()
    assert state["status"] == "idle"
    assert state["total_productions"] == 0

    state["status"] = "testing"
    daemon.save_state(state)

    assert state_file.exists()
    reloaded = daemon.load_state()
    assert reloaded["status"] == "testing"
    assert reloaded["last_heartbeat"] is not None


@patch("subprocess.run")
def test_execute_pipeline_cycle_mocked(mock_run, tmp_path):
    mock_run.return_value = MagicMock(returncode=0)

    state_file = tmp_path / "daemon_state.json"
    daemon = DarkFactoryDaemon(state_file=state_file, dry_run=True)

    success = daemon.execute_pipeline_cycle("1983 Soviet nuclear false alarm incident")

    assert success is True
    assert mock_run.call_count >= 5  # director, audio, flow, video, shorts, youtube

    state = daemon.load_state()
    assert state["status"] == "awaiting_approval"
    assert state["total_productions"] == 1
    assert len(state["completed_episodes"]) == 1
    assert len(state["pending_approval_queue"]) == 1
    assert state["pending_approval_queue"][0]["approval_status"] == "pending_one_click"
    assert state["current_topic_index"] == 1


# ---------------------------------------------------------------------------
# Characterization for IMP-0025 decomposition: critical steps abort the
# cycle, optional steps only warn (semantics locked by IMP-0024).
# Call order: auth, director, research, tts, master, sound, flow, motion,
# video, shorts, booster, qc, publisher (13 subprocess calls).
# ---------------------------------------------------------------------------


def _run_cycle_with_codes(tmp_path, codes):
    daemon = DarkFactoryDaemon(
        state_file=tmp_path / "daemon_state.json", dry_run=True
    )
    with patch("subprocess.run") as mock_run:
        mock_run.side_effect = [MagicMock(returncode=c) for c in codes]
        success = daemon.execute_pipeline_cycle("1983 Soviet nuclear false alarm incident")
    state = daemon.load_state()
    return daemon, mock_run, success, state


def test_cycle_aborts_on_critical_director_failure(tmp_path):
    _, mock_run, success, state = _run_cycle_with_codes(tmp_path, [0, 1])

    assert success is False
    assert mock_run.call_count == 2
    assert state["status"] == "producing"
    assert state["total_productions"] == 0


def test_cycle_continues_on_optional_flow_failure(tmp_path):
    codes = [0] * 13
    codes[6] = 1  # Google Flow dispatch (optional, fallback assets)

    _, mock_run, success, state = _run_cycle_with_codes(tmp_path, codes)

    assert success is True
    assert mock_run.call_count == 13
    assert len(state["completed_episodes"]) == 1


def test_cycle_qc_hard_gate_blocks_publisher(tmp_path):
    codes = [0] * 13
    codes[11] = 1  # Compliance QC hard gate

    _, mock_run, success, state = _run_cycle_with_codes(tmp_path, codes)

    assert success is False
    assert mock_run.call_count == 12  # publisher was never invoked
    assert state["status"] != "awaiting_approval"

def test_daemon_state_is_typed_dto_with_dict_compat(tmp_path: Path) -> None:
    state_file = tmp_path / "daemon_state.json"
    daemon = DarkFactoryDaemon(state_file=state_file, dry_run=True)

    state = daemon.load_state()
    assert type(state).__name__ == 'DaemonState'
    assert state.status == "idle"
    assert state["status"] == "idle"  # compat
    state.total_productions = 2
    state["current_topic"] = "x"
    daemon.save_state(state)

    reloaded = daemon.load_state()
    assert type(reloaded).__name__ == 'DaemonState'
    assert reloaded.total_productions == 2
    assert reloaded.current_topic == "x"
