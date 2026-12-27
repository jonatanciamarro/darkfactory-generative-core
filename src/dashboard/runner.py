"""Process runner and real-time SSE task orchestrator for the DarkFactory Dashboard.

Spawns non-blocking asynchronous pipeline jobs, captures stdout/stderr,
and streams live log events to the frontend via Server-Sent Events (SSE).
"""

from __future__ import annotations

import asyncio
import collections
import datetime
import logging
import os
import subprocess
import sys
import threading
import time
from collections.abc import AsyncGenerator
from pathlib import Path

from . import schemas

logger = logging.getLogger("DarkFactoryRunner")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SRC_DIR = BASE_DIR / "src"
PYTHON_EXE = sys.executable

# In-memory log buffer holding recent events
_log_history: collections.deque = collections.deque(maxlen=1000)
_log_listeners: list[asyncio.Queue] = []
_running_tasks: dict[str, subprocess.Popen] = {}
_task_meta: dict[str, dict] = {}


def broadcast_log(message: str, level: str = "INFO") -> None:
    """Stores log entry and broadcasts to all active SSE queues."""
    now = datetime.datetime.now().strftime("%H:%M:%S")
    entry = f"[{now}] [{level}] {message}"
    _log_history.append(entry)

    # Deliver to connected SSE clients
    for q in _log_listeners:
        try:
            q.put_nowait(entry)
        except Exception as _exc_imp24:  # noqa: BLE001
            logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)


async def log_stream_generator() -> AsyncGenerator[str, None]:
    """Yields recent history followed by real-time log events."""
    q: asyncio.Queue = asyncio.Queue()
    _log_listeners.append(q)

    try:
        # Replay past logs
        for prev in list(_log_history):
            yield f"data: {prev}\n\n"

        while True:
            msg = await q.get()
            yield f"data: {msg}\n\n"
    except asyncio.CancelledError:
        pass
    finally:
        if q in _log_listeners:
            _log_listeners.remove(q)


def is_task_running(task_name: str) -> bool:
    """Checks if a named task is currently executing."""
    proc = _running_tasks.get(task_name)
    if not proc:
        return False
    return proc.poll() is None


def terminate_task(task_name: str) -> bool:
    """Terminates an active task."""
    proc = _running_tasks.get(task_name)
    if proc and proc.poll() is None:
        try:
            proc.terminate()
            broadcast_log(f"Process {task_name} received terminate signal.", "WARN")
            time.sleep(0.5)
            if proc.poll() is None:
                proc.kill()
            return True
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to terminate task {task_name}: {e}")
    return False


def _launch_background_process(cmd: list[str], cwd: Path | None) -> subprocess.Popen[str]:
    """Spawns the background subprocess with UTF-8 streaming env (slice 12 extraction)."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    return subprocess.Popen(
        cmd,
        cwd=str(cwd or BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        env=env,
    )


def _run_cmd_background(
    task_name: str, cmd: list[str], cwd: Path | None = None
) -> None:
    """Internal target for threading to spawn and monitor process output."""
    broadcast_log(f"🚀 Spawning [{task_name}]: {' '.join(cmd)}", "INFO")
    _task_meta[task_name] = {
        "command": cmd,
        "started_at": datetime.datetime.now().isoformat(),
        "status": "running",
    }

    try:
        proc = _launch_background_process(cmd, cwd)
        _running_tasks[task_name] = proc

        # Stream lines in real-time
        if proc.stdout:
            for line in iter(proc.stdout.readline, ""):
                if not line:
                    break
                broadcast_log(line.rstrip(), "OUTPUT")

        proc.wait()
        exit_code = proc.returncode
        _task_meta[task_name]["status"] = "success" if exit_code == 0 else "failed"
        _task_meta[task_name]["exit_code"] = exit_code

        if exit_code == 0:
            broadcast_log(f"✅ [{task_name}] Completed successfully.", "SUCCESS")
        else:
            broadcast_log(f"❌ [{task_name}] Exited with code {exit_code}.", "ERROR")

    except Exception as e:  # noqa: BLE001
        broadcast_log(f"💥 [{task_name}] Exception during execution: {e}", "CRITICAL")
        _task_meta[task_name]["status"] = "error"
    finally:
        _running_tasks.pop(task_name, None)


def execute_topic_production(
    topic: str, dry_run: bool = False
) -> schemas.OperationResult:
    """Launches full episode production cycle for a chosen topic."""
    task_name = "full_production_cycle"
    if is_task_running(task_name):
        return schemas.OperationResult(
            status=schemas.OperationStatus.ERROR,
            message="A production cycle is already in progress.",
        )

    # Use run_pilot_pipeline or daemon cycle
    script_path = BASE_DIR / "run_pilot_pipeline.py"
    if not script_path.exists():
        script_path = SRC_DIR / "daemon_darkfactory.py"

    cmd = [PYTHON_EXE, str(script_path)]
    if topic:
        cmd.extend(["--topic", topic])
    if dry_run:
        cmd.append("--dry-run")

    t = threading.Thread(target=_run_cmd_background, args=(task_name, cmd), daemon=True)
    t.start()
    return schemas.OperationResult(
        status=schemas.OperationStatus.STARTED,
        task_name=task_name,
        topic=topic,
    )


def execute_phase(phase: int, topic: str | None = None) -> schemas.OperationResult:
    """Executes a single modular pipeline phase via the canonical orchestrator."""
    task_name = f"phase_{phase}_execution"
    if is_task_running(task_name):
        return schemas.OperationResult(
            status=schemas.OperationStatus.ERROR,
            message=f"Phase {phase} is already executing.",
        )

    default_topic = topic or "1983 Soviet nuclear false alarm incident"
    script_path = BASE_DIR / "run_pilot_pipeline.py"

    phase_map = {
        1: "research",
        2: "script",
        3: "video",
        4: "audio",
        5: "render",
    }
    target_phase = phase_map.get(phase)
    if not target_phase:
        return schemas.OperationResult(
            status=schemas.OperationStatus.ERROR,
            message=f"Invalid phase {phase}",
        )

    if script_path.exists():
        cmd = [
            PYTHON_EXE,
            str(script_path),
            "--phase",
            target_phase,
            "--topic",
            default_topic,
        ]
    else:
        # Fallback to direct script invocation if pipeline script missing
        if phase == 1:
            cmd = [
                PYTHON_EXE,
                str(SRC_DIR / "research_engine.py"),
                "--topic",
                default_topic,
            ]
        elif phase == 2:
            cmd = [
                PYTHON_EXE,
                str(SRC_DIR / "nolan_director.py"),
                "--topic",
                default_topic,
            ]
        elif phase == 3:
            cmd = [PYTHON_EXE, str(SRC_DIR / "render_pilot_video.py")]
        elif phase == 4:
            cmd = [PYTHON_EXE, str(SRC_DIR / "audio_mixer_master.py")]
        elif phase == 5:
            cmd = [
                PYTHON_EXE,
                str(SRC_DIR / "youtube_algorithm_booster.py"),
                "--topic",
                default_topic,
            ]

    t = threading.Thread(target=_run_cmd_background, args=(task_name, cmd), daemon=True)
    t.start()
    return schemas.OperationResult(
        status=schemas.OperationStatus.STARTED,
        task_name=task_name,
        phase=phase,
    )


def control_daemon(action: str) -> schemas.OperationResult:
    """Controls the 24/7 background supervisor daemon."""
    task_name = "supervisor_daemon_24_7"

    if action == "start":
        if is_task_running(task_name):
            return schemas.OperationResult(
                status=schemas.OperationStatus.ALREADY_RUNNING,
                message="Daemon 24/7 is already active.",
            )
        cmd = [PYTHON_EXE, str(SRC_DIR / "daemon_darkfactory.py")]
        t = threading.Thread(
            target=_run_cmd_background, args=(task_name, cmd), daemon=True
        )
        t.start()
        return schemas.OperationResult(
            status=schemas.OperationStatus.STARTED,
            message="Daemon 24/7 launched in continuous mode.",
        )

    elif action == "stop":
        if not is_task_running(task_name):
            return schemas.OperationResult(
                status=schemas.OperationStatus.NOT_RUNNING,
                message="Daemon 24/7 is not currently running.",
            )
        success = terminate_task(task_name)
        return schemas.OperationResult(
            status=schemas.OperationStatus.STOPPED
            if success
            else schemas.OperationStatus.FAILED,
            message="Daemon termination requested.",
        )

    elif action == "run_once":
        if is_task_running(task_name):
            return schemas.OperationResult(
                status=schemas.OperationStatus.ERROR,
                message="Daemon is already running.",
            )
        cmd = [PYTHON_EXE, str(SRC_DIR / "daemon_darkfactory.py"), "--once"]
        t = threading.Thread(
            target=_run_cmd_background, args=(task_name, cmd), daemon=True
        )
        t.start()
        return schemas.OperationResult(
            status=schemas.OperationStatus.STARTED,
            message="Daemon single-cycle execution started.",
        )

    return schemas.OperationResult(
        status=schemas.OperationStatus.ERROR,
        message=f"Unknown action: {action}",
    )


async def run_narration_task(
    script: str,
    emotion: str | None = None,
    speed: float = 1.0,
) -> schemas.NarrationTaskResult:
    """Starts CosyVoice Account 4 narration generation in a background thread."""
    import uuid

    task_name = f"narration-{uuid.uuid4().hex[:8]}"
    cmd = [
        PYTHON_EXE,
        "-m",
        "src.factory.runninghub_bot",
        "--account",
        "4",
        "--script",
        script,
    ]
    if emotion:
        cmd.extend(["--emotion", emotion])
    if speed != 1.0:
        cmd.extend(["--speed", str(speed)])
    t = threading.Thread(target=_run_cmd_background, args=(task_name, cmd), daemon=True)
    t.start()
    return schemas.NarrationTaskResult(
        success=True,
        message="CosyVoice narration task started",
        task_id=task_name,
    )


def launch_auth_login(target: str = "all") -> schemas.OperationResult:
    """Launches headful browser login window for the operator on their desktop."""
    task_name = f"auth_gate_login_{target}"
    if is_task_running(task_name):
        return schemas.OperationResult(
            status=schemas.OperationStatus.ALREADY_RUNNING,
            message=f"Login interativo ({target}) já está em execução no desktop.",
        )

    flag = "--login-all"
    if target in ("flow", "google"):
        flag = "--login-flow"
    elif target in ("runninghub", "rh"):
        flag = "--login-runninghub"
    elif target in ("flowmusic", "music", "flow_music"):
        flag = "--login-flowmusic"

    auth_script = SRC_DIR / "auth_gate.py"
    broadcast_log(
        f"🔑 [AUTH GATE] Abrindo janela de login interativa ({target}) no desktop...",
        "ACTION",
    )

    # In Windows environment, spawn visible desktop console window natively.
    # CREATE_NEW_CONSOLE opens a new visible terminal; we invoke Python
    # directly (no cmd.exe wrapper) so subprocess.list2cmdline() handles
    # all path-with-spaces quoting correctly via the Win32 CreateProcess API.
    if sys.platform.startswith("win"):
        try:
            cmd = [PYTHON_EXE, str(auth_script), flag]
            proc = subprocess.Popen(
                cmd,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
                cwd=str(BASE_DIR),
            )
            _running_tasks[task_name] = proc
            _task_meta[task_name] = {
                "command": cmd,
                "started_at": datetime.datetime.now().isoformat(),
                "status": "running",
                "target": target,
            }
            broadcast_log(
                "✅ Janela do navegador Chromium e console abertos no desktop do operador.",
                "SUCCESS",
            )
            return schemas.OperationResult(
                status=schemas.OperationStatus.STARTED,
                target=target,
                message="Janela do navegador aberta no seu computador. Faça seu login na janela e a sessão será salva automaticamente.",
            )
        except Exception as exc:  # noqa: BLE001
            broadcast_log(
                f"Aviso ao abrir janela visível ({exc}). Usando thread padrão.", "WARN"
            )

    cmd = [PYTHON_EXE, str(auth_script), flag]
    t = threading.Thread(target=_run_cmd_background, args=(task_name, cmd), daemon=True)
    t.start()
    return schemas.OperationResult(
        status=schemas.OperationStatus.STARTED,
        target=target,
        message="Processo de login iniciado.",
    )
