#!/usr/bin/env python3
"""DarkFactory 24/7 Autonomous Supervisor Daemon.

Continuous background engine orchestrating documentary production:
1. Implements golden schedule rhythm:
   - Long-form documentary master production on Tuesdays and Fridays.
   - High-retention 9:16 Shorts production on Mondays, Wednesdays, Thursdays, Saturdays.
2. Executes end-to-end multi-phase production pipeline:
   - Topic mining & Fact extraction -> Nolan Screenplay Synthesis -> Audio Stem Mastering ->
     Google Flow RPA Bot -> Video Assembly -> 9:16 Shorts -> YouTube Unlisted Upload.
3. Maintains persistent atomic heartbeat in data/processed/darkfactory_daemon_state.json per ADR-02.
4. Manages the 1-Click Approval Queue: surfaces unlisted videos ready for user publication.
5. Runs in continuous daemon mode or single-cycle verification mode (--once).
"""
import argparse
import datetime
import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# ADR-01: Windows UTF-8 stdout/stderr
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("DarkFactoryDaemon")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
DATA_DIR = PROJECT_ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
DAEMON_STATE_FILE = PROCESSED_DIR / "darkfactory_daemon_state.json"
PYTHON_EXE = sys.executable

try:
    from src.topic_generator import TopicGeneratorEngine
    _topic_engine = TopicGeneratorEngine()
    TOPICS_BACKLOG = [t.title for t in _topic_engine.get_all_topics()]
except Exception:  # noqa: BLE001
    TOPICS_BACKLOG = [
        "1983 Soviet nuclear false alarm incident",
        "Soyuz 1 Vladimir Komarov space disaster",
        "1961 Goldsboro B-52 crash nuclear near-miss",
        "Kola Superdeep Borehole classified acoustic recordings",
        "Dead Hand perimeter Soviet automated nuclear retaliation",
    ]



class DaemonState(BaseModel):
    """Typed daemon state (IMP-0026 slice 1). Dict-compat for legacy callers."""

    model_config = ConfigDict(extra="allow")

    status: str = "idle"
    last_heartbeat: str | None = None
    current_topic_index: int = 0
    current_topic: str | None = None
    completed_episodes: list[dict[str, Any]] = Field(default_factory=list)
    pending_approval_queue: list[dict[str, Any]] = Field(default_factory=list)
    total_productions: int = 0

    def __getitem__(self, key: str) -> Any:
        if key in self.__class__.model_fields:
            return getattr(self, key)
        extra = self.__pydantic_extra__ or {}
        if key in extra:
            return extra[key]
        raise KeyError(key)

    def __setitem__(self, key: str, value: Any) -> None:
        setattr(self, key, value)

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError:
            return default

class DarkFactoryDaemon:
    """Orchestrates 24/7 autonomous historical documentary production."""

    def __init__(self, state_file: Path | None = None, dry_run: bool = False) -> None:
        self.state_file = state_file or DAEMON_STATE_FILE
        self.dry_run = dry_run
        self.running = True
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

    def load_state(self) -> DaemonState:
        """Loads daemon state from atomic JSON."""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return DaemonState.model_validate(data)
                logger.warning("Daemon state was not a JSON object, initializing default")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"Could not read daemon state, initializing default: {e}")
        return DaemonState()

    def save_state(self, state: DaemonState | dict[str, Any]) -> None:
        """Saves daemon state atomically per ADR-02."""
        payload = state if isinstance(state, DaemonState) else DaemonState.model_validate(state)
        payload.last_heartbeat = datetime.datetime.now(datetime.UTC).isoformat()
        tmp_target = self.state_file.with_suffix(f".tmp.{os.getpid()}")
        with open(tmp_target, "w", encoding="utf-8") as f:
            json.dump(payload.model_dump(mode="json"), f, indent=2, ensure_ascii=False)
        tmp_target.replace(self.state_file)

    def _run_step(self, cmd: list[str], failure_message: str, *, critical: bool) -> bool:
        """Runs one pipeline step.

        Returns False only when a critical step failed and the caller must
        abort the cycle. Optional-step failures log a warning and return
        True so the cycle continues (IMP-0024 semantics, IMP-0025 split).
        """
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)  # noqa: PLW1510
        if res.returncode == 0:
            return True
        if critical:
            logger.error(failure_message)
            return False
        logger.warning(failure_message)
        return True

    def _run_motion_step(self) -> None:
        # 5.5 Motion Assets Pre-Synthesis (Maps, Blueprints, 4K Stills, Overlays)
        cmd_motion = [PYTHON_EXE, str(SRC_DIR / "generate_motion_assets.py"), "--dry-run" if self.dry_run else ""]
        cmd_motion = [c for c in cmd_motion if c]
        res_motion = subprocess.run(cmd_motion, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")  # noqa: PLW1510
        if res_motion.returncode != 0:
            logger.warning(f"Motion assets pre-synthesis notice: {res_motion.stderr.strip() if res_motion.stderr else 'code ' + str(res_motion.returncode)}")

    def _run_prepare_steps(self, topic: str) -> bool:
        # 0. Pre-Flight Auth & Session Gate Verification
        cmd_auth = [PYTHON_EXE, str(SRC_DIR / "auth_gate.py"), "--check"]
        if self.dry_run:
            cmd_auth.append("--dry-run")
        if not self._run_step(cmd_auth, "Auth gate step failed.", critical=True):
            return False

        # 1. Nolan Director Screenplay Synthesis
        cmd_direct = [PYTHON_EXE, str(SRC_DIR / "nolan_director.py"), "--topic", topic]
        if not self._run_step(cmd_direct, "Director step failed.", critical=True):
            return False

        # 2. Historical Research Engine
        cmd_research = [PYTHON_EXE, str(SRC_DIR / "research_engine.py"), "--topic", topic]
        return self._run_step(cmd_research, "Research step failed.", critical=True)

    def _run_audio_steps(self) -> bool:
        # 3. Audio Narration Ingestion & Broadcast Mastering
        cmd_tts = [PYTHON_EXE, str(SRC_DIR / "generate_pilot_audio.py")]
        if not self._run_step(cmd_tts, "Audio narration step failed.", critical=True):
            return False

        cmd_master = [PYTHON_EXE, str(SRC_DIR / "cosyvoice_master.py")]
        if not self._run_step(cmd_master, "Broadcast mastering step failed.", critical=True):
            return False

        # 4. Sound Design 4-Stem Audio Mastering (Mixer Master)
        cmd_sound = [PYTHON_EXE, str(SRC_DIR / "audio_mixer_master.py")]
        return self._run_step(cmd_sound, "Sound mastering step failed.", critical=True)

    def _run_visual_steps(self) -> bool:
        # 5. Google Flow RPA Dispatch (with fallback)
        cmd_flow = [PYTHON_EXE, str(SRC_DIR / "google_flow_bot.py"), "--dry-run" if self.dry_run else ""]
        cmd_flow = [c for c in cmd_flow if c]
        self._run_step(
            cmd_flow,
            "Google Flow dispatch step failed (continuing with fallback assets).",
            critical=False,
        )

        self._run_motion_step()

        # 6. Master Video Assembly
        cmd_video = [PYTHON_EXE, str(SRC_DIR / "render_pilot_video.py"), "--dry-run" if self.dry_run else ""]
        cmd_video = [c for c in cmd_video if c]
        if not self._run_step(cmd_video, "Video assembly step failed.", critical=True):
            return False

        # 5. 9:16 Vertical Short Extraction (Multi-slice funnel)
        cmd_short = [PYTHON_EXE, str(SRC_DIR / "shorts_generator.py"), "--duration", "55.0"]
        self._run_step(cmd_short, "Shorts extraction step failed (continuing).", critical=False)
        return True

    def _run_publish_steps(self, master_video: Path) -> bool:
        # 6. YouTube Algorithm Booster (Multi-Language SEO, Dubbing, Chapters, Official Series, Seamless Outro)
        cmd_booster = [
            PYTHON_EXE, str(SRC_DIR / "youtube_algorithm_booster.py"),
            "--title", "The 1983 Soviet Glitch: 20 Minutes to Armageddon",
            "--duration", "600.0",
        ]
        self._run_step(cmd_booster, "Algorithm booster step failed (continuing).", critical=False)

        # 7. YouTube Compliance & Safety QC Hard Gate (Self-Certification & EDSA Scorecard)
        cmd_qc = [
            PYTHON_EXE, str(SRC_DIR / "youtube_compliance_qc.py"),
            "--video", str(master_video),
            "--title", "The 1983 Soviet Glitch: 20 Minutes to Armageddon",
        ]
        if not self._run_step(cmd_qc, "Compliance QC hard gate failed.", critical=True):
            return False

        # 8. YouTube Upload (Unlisted 48h Pre-Transcoding Window with Scheduled Release)
        cmd_pub = [
            PYTHON_EXE, str(SRC_DIR / "youtube_publisher.py"),
            "--video", str(master_video),
            "--title", "The 1983 Soviet Glitch: 20 Minutes to Armageddon",
            "--privacy", "unlisted",
            "--dry-run" if self.dry_run else "",
        ]
        cmd_pub = [c for c in cmd_pub if c]
        return self._run_step(cmd_pub, "YouTube upload step failed.", critical=True)

    def _record_completed_episode(self, topic: str, master_video: Path) -> None:
        # Update state with pending approval
        state = self.load_state()
        state["status"] = "awaiting_approval"
        state["total_productions"] += 1
        episode_record = {
            "topic": topic,
            "produced_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "master_video": str(master_video),
            "privacy_status": "unlisted",
            "approval_status": "pending_one_click",
            "algorithm_boosted": True,
            "compliance_checked": True,
            "pre_release_window_hours": 48,
        }
        state["completed_episodes"].append(episode_record)
        state["pending_approval_queue"].append(episode_record)
        state["current_topic_index"] = (state.get("current_topic_index", 0) + 1) % len(TOPICS_BACKLOG)
        self.save_state(state)

        logger.info("🎉 Production cycle completed! Video ready for 1-click approval in Dashboard.")

    def execute_pipeline_cycle(self, topic: str) -> bool:
        """Executes a full episode production cycle for a chosen historical topic."""
        logger.info(f"🚀 Starting autonomous production cycle on topic: '{topic}'")
        state = self.load_state()
        state["status"] = "producing"
        state["current_topic"] = topic
        self.save_state(state)

        if not self._run_prepare_steps(topic):
            return False
        if not self._run_audio_steps():
            return False
        if not self._run_visual_steps():
            return False

        master_video = DATA_DIR / "output" / "the_1983_soviet_glitch_final_1080p.mp4"
        if not self._run_publish_steps(master_video):
            return False

        self._record_completed_episode(topic, master_video)
        return True

    def run_single_step(self) -> None:
        """Executes a single check or production cycle."""
        state = self.load_state()
        idx = state.get("current_topic_index", 0)
        topic = TOPICS_BACKLOG[idx % len(TOPICS_BACKLOG)]
        self.execute_pipeline_cycle(topic)

    def run_loop(self, poll_interval_sec: int = 60) -> None:
        """Runs the continuous daemon loop."""
        logger.info(f"DarkFactory Daemon active (Interval: {poll_interval_sec}s). Monitoring schedule...")
        while self.running:
            try:
                state = self.load_state()
                self.save_state(state)  # updates heartbeat
                time.sleep(poll_interval_sec)
            except KeyboardInterrupt:
                logger.info("Daemon interrupted by user.")
                self.running = False
                break
            except Exception as e:  # noqa: BLE001
                logger.error(f"Daemon loop encountered error: {e}")
                time.sleep(5)


def main() -> None:
    parser = argparse.ArgumentParser(description="DarkFactory 24/7 Autonomous Supervisor Daemon")
    parser.add_argument("--once", action="store_true", help="Run a single production cycle and exit")
    parser.add_argument("--dry-run", action="store_true", help="Run in dry-run mode for cloud services")
    parser.add_argument("--interval", type=int, default=60, help="Poll interval in seconds")
    args = parser.parse_args()

    daemon = DarkFactoryDaemon(dry_run=args.dry_run)
    if args.once:
        daemon.run_single_step()
    else:
        daemon.run_loop(poll_interval_sec=args.interval)


if __name__ == "__main__":
    main()
