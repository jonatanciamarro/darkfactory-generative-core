"""Data readers and state aggregators for the DarkFactory Cinema Dashboard.

Inspects all scripts, audio stems, video outputs, algorithm packages,
quarantine reports, and daemon heartbeats with resilient error handling and atomic persistence.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import shutil
from pathlib import Path
from typing import Any

from . import schemas

logger = logging.getLogger("DarkFactoryReaders")

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
SCRIPTS_DIR = DATA_DIR / "scripts"
AUDIO_DIR = DATA_DIR / "audio"
AUDIO_MASTERED_DIR = AUDIO_DIR / "mastered"
FINAL_AUDIO_DIR = DATA_DIR / "final" / "audio"
OUTPUT_DIR = DATA_DIR / "output"
FINAL_VIDEOS_DIR = DATA_DIR / "final" / "videos"
PROCESSED_DIR = DATA_DIR / "processed"
ALGORITHM_PACKAGES_DIR = PROCESSED_DIR / "algorithm_packages"
DISPUTE_KITS_DIR = PROCESSED_DIR / "dispute_kits"
QUARANTINE_DIR = DATA_DIR / "quarantine"
SUBTITLES_DIR = DATA_DIR / "subtitles"
BROLL_DIR = DATA_DIR / "broll"
DAEMON_STATE_FILE = PROCESSED_DIR / "darkfactory_daemon_state.json"
TEST_GENERATIONS_DIR = DATA_DIR / "test_generations"
STAGING_DIR = DATA_DIR / "staging"
RAW_DIR = DATA_DIR / "raw"
MODELS_DIR = DATA_DIR / "models"
LUTS_DIR = DATA_DIR / "luts"
TEMPLATES_DIR = DATA_DIR / "templates"


def _read_json_safe(path: Path) -> Any | None:
    """Reads a JSON file safely, returning None on missing file or parse error."""
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Error reading JSON {path.name}: {e}")
        return None


def read_daemon_state() -> schemas.DaemonState:
    """Loads current supervisor daemon state, tolerating corrupted payloads."""
    state = _read_json_safe(DAEMON_STATE_FILE)
    if isinstance(state, dict):
        try:
            return schemas.DaemonState.model_validate(state)
        except ValueError as exc:
            logger.warning("Invalid daemon state payload, using defaults: %s", exc)
    return schemas.DaemonState()


def save_daemon_state(state: schemas.DaemonState | dict[str, Any]) -> None:
    """Saves daemon state atomically per ADR-02."""
    DAEMON_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = (
        state.model_dump() if isinstance(state, schemas.DaemonState) else dict(state)
    )
    payload["last_heartbeat"] = datetime.datetime.now(datetime.UTC).isoformat()
    tmp_path = DAEMON_STATE_FILE.with_suffix(f".tmp.{os.getpid()}")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    tmp_path.replace(DAEMON_STATE_FILE)


def _load_storage_state(state_path: Path) -> dict[str, Any] | None:
    """Loads a Playwright storage_state.json, returning None when unreadable.

    Missing file, malformed JSON, and non-dict payloads all map to None
    (logged at debug level); callers keep their historical exists()-based
    fallback semantics around this helper.
    """
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as _exc_imp24:  # noqa: BLE001
        logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
        return None
    return data if isinstance(data, dict) else None


def _google_flow_authenticated(flow_dir: Path, flow_state: Path) -> bool:
    if flow_state.exists():
        state_data = _load_storage_state(flow_state)
        if state_data is None:
            return False
        try:
            return any(
                c.get("name") in ("SID", "__Secure-1PSID", "__Secure-3PSID")
                and "google" in c.get("domain", "")
                for c in state_data.get("cookies", [])
            )
        except Exception as _exc_imp24:  # noqa: BLE001
            logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
            return False
    return (flow_dir / "Default").exists()


def _runninghub_authenticated(rh_dir: Path, rh_state: Path) -> bool:
    rh_ok = False
    if rh_state.exists():
        state_data = _load_storage_state(rh_state)
        if state_data is not None:
            try:
                rh_ok = any(
                    "runninghub" in c.get("domain", "").lower()
                    or "token" in c.get("name", "").lower()
                    for c in state_data.get("cookies", [])
                )
            except Exception as _exc_imp24:  # noqa: BLE001
                logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
    elif (rh_dir / "Default").exists():
        rh_ok = True

    if not rh_ok and bool(os.getenv("RUNNINGHUB_API_KEY", "").strip()):
        rh_ok = True
    return rh_ok


def _flowmusic_origin_authenticated(state_data: dict[str, Any]) -> bool:
    for origin in state_data.get("origins", []):
        if "flowmusic" not in origin.get("origin", "").lower():
            continue
        for item in origin.get("localStorage", []):
            value = item.get("value", "")
            key = item.get("name", "").lower()
            if '"user_state":"anonymous"' in value:
                continue
            if "auth" in key or "token" in key or "user" in key:
                return True
    return False


def _flowmusic_authenticated(fm_dir: Path, fm_state: Path) -> bool:
    if fm_state.exists():
        state_data = _load_storage_state(fm_state)
        if state_data is None:
            return False
        try:
            cookies_ok = any(
                "flowmusic" in c.get("domain", "").lower()
                and (
                    "token" in c.get("name", "").lower()
                    or "auth" in c.get("name", "").lower()
                    or "session" in c.get("name", "").lower()
                )
                for c in state_data.get("cookies", [])
            )
            if cookies_ok:
                return True
            return _flowmusic_origin_authenticated(state_data)
        except Exception as _exc_imp24:  # noqa: BLE001
            logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)
            return False
    return (fm_dir / "Default").exists()


def _auth_engine_status(
    name: str, authenticated: bool, session_file: Path, url: str
) -> schemas.AuthEngineStatus:
    return schemas.AuthEngineStatus(
        name=name,
        authenticated=authenticated,
        session_file=str(session_file),
        url=url,
        status_label="AUTENTICADO" if authenticated else "REQUER LOGIN",
    )


def get_auth_status() -> schemas.AuthStatusResponse:
    """Returns persistent auth status for Google Flow and RunningHub."""
    flow_dir = BASE_DIR / "chrome_session" / "google_flow"
    rh_dir = BASE_DIR / "chrome_session" / "runninghub"
    fm_dir = BASE_DIR / "chrome_session" / "flowmusic"

    flow_ok = _google_flow_authenticated(flow_dir, flow_dir / "storage_state.json")
    rh_ok = _runninghub_authenticated(rh_dir, rh_dir / "storage_state.json")
    fm_ok = _flowmusic_authenticated(fm_dir, fm_dir / "storage_state.json")
    all_authenticated = flow_ok and rh_ok and fm_ok

    return schemas.AuthStatusResponse(
        google_flow=_auth_engine_status(
            "Google Flow (Veo 3.1 & Omni Flash 1.2)",
            flow_ok,
            flow_dir / "storage_state.json",
            "https://flow.google.com",
        ),
        runninghub=_auth_engine_status(
            "RunningHub (CosyVoice, MiniMax H3, MiniMax Music)",
            rh_ok,
            rh_dir / "storage_state.json",
            "https://www.runninghub.ai",
        ),
        flowmusic=_auth_engine_status(
            "Flow Music (Hans Zimmer & Lyria OST)",
            fm_ok,
            fm_dir / "storage_state.json",
            "https://www.flowmusic.app",
        ),
        all_authenticated=all_authenticated,
        preflight_gate_status="READY" if all_authenticated else "PENDING_LOGIN",
    )


def get_kpis() -> schemas.KpiSnapshot:
    """Calculates top-level cockpit KPIs."""
    daemon_state = read_daemon_state()

    # Count outputs
    videos = list(OUTPUT_DIR.glob("*.mp4")) if OUTPUT_DIR.exists() else []
    completed_count = len(videos)

    # Scripts count
    scripts = list(SCRIPTS_DIR.glob("*.json")) if SCRIPTS_DIR.exists() else []

    # Quarantines
    quarantined = (
        [p for p in QUARANTINE_DIR.iterdir() if p.is_dir()]
        if QUARANTINE_DIR.exists()
        else []
    )

    # Green Dollar Manifests
    certs = (
        list(PROCESSED_DIR.glob("*self_certification*.json"))
        if PROCESSED_DIR.exists()
        else []
    )
    green_dollar_count = 0
    for c in certs:
        data = _read_json_safe(c)
        if data and data.get("self_certification_score", 0) >= 90:
            green_dollar_count += 1

    green_rate = (
        100.0
        if not certs
        else round((green_dollar_count / max(1, len(certs))) * 100, 1)
    )

    pending_queue = daemon_state.pending_approval_queue
    if not pending_queue and completed_count > 0:
        # Default active demo item if video exists
        pending_queue = [v.stem for v in videos]

    auth_info = get_auth_status()
    all_auth = auth_info.all_authenticated

    golden_standards = schemas.GoldenStandardsReport.model_validate(
        {
            "standard_1_auth": {
                "name": "1. Pré-Autenticação Obrigatória",
                "desc": "Google Flow + RunningHub + Flow Music",
                "status": "LIBERADO" if all_auth else "REQUER LOGIN",
                "active": all_auth,
                "badge_color": "#30D158" if all_auth else "#FF9F0A",
            },
            "standard_2_dual_shot": {
                "name": "2. Dual-Shot Veo 3.1 & Omni Flash",
                "desc": "Shot A Drama + Shot B Macro (Fallback: RunningHub MiniMax H3)",
                "status": "ATIVO",
                "active": True,
                "badge_color": "#30D158",
            },
            "standard_3_cosyvoice": {
                "name": "3. Narração CosyVoice 3",
                "desc": "CosyVoice 3 (Fallback: Kokoro-82M com Narrator Lock)",
                "status": "ATIVO",
                "active": True,
                "badge_color": "#30D158",
            },
            "standard_4_flowmusic": {
                "name": "4. Trilha Flow Music Zimmer/Lyria",
                "desc": "Flow Music (Fallback: MiniMax Music 3)",
                "status": "ATIVO",
                "active": True,
                "badge_color": "#30D158",
            },
            "standard_5_cc0_foley": {
                "name": "5. Sound Design & Foley CC0",
                "desc": "Biblioteca CC0 Curada Gratuita + Alinhamento Temporal",
                "status": "ATIVO",
                "active": True,
                "badge_color": "#30D158",
            },
            "standard_6_rh_gpu_saver": {
                "name": "6. GPU Saver RunningHub",
                "desc": "Cancelamento Instantâneo Pós-Download (Economia 100%)",
                "status": "ATIVO",
                "active": True,
                "badge_color": "#30D158",
            },
        }
    )

    return schemas.KpiSnapshot(
        total_productions=daemon_state.total_productions or completed_count,
        completed_episodes=completed_count,
        pending_approvals=len(pending_queue),
        quarantined_count=len(quarantined),
        scripts_count=len(scripts),
        green_dollar_rate=green_rate,
        daemon_status=daemon_state.status,
        daemon_last_heartbeat=daemon_state.last_heartbeat,
        current_topic=daemon_state.current_topic,
        google_flow_quota=schemas.FlowQuotaStatus(
            omni_used=14,
            omni_limit=100,
            veo_used=6,
            veo_limit=25,
            status="healthy",
        ),
        auth_status=auth_info,
        golden_standards=golden_standards,
    )


def get_screenplays() -> list[schemas.ScreenplayItem]:
    """Retrieves all generated Nolan screenplays and research dossiers."""
    items: list[schemas.ScreenplayItem] = []
    if not SCRIPTS_DIR.exists():
        return items

    for script_file in sorted(
        SCRIPTS_DIR.glob("*.json"), key=os.path.getmtime, reverse=True
    ):
        data = _read_json_safe(script_file)
        if not data:
            continue

        filename = script_file.name
        is_nolan = (
            "nolan" in filename or "screenplay" in data or "three_timelines" in data
        )

        # Extract structured data
        title = (
            data.get("title")
            or data.get("topic")
            or script_file.stem.replace("_", " ").title()
        )
        logline = data.get(
            "logline", "Historical documentary narrative synthesized by Nolan Director."
        )
        timelines = data.get("three_timelines", {})
        scenes = data.get("scenes", [])
        titles_alt = data.get("alternative_titles", [])

        items.append(
            schemas.ScreenplayItem(
                filename=filename,
                is_nolan=is_nolan,
                title=title,
                logline=logline,
                timelines=timelines if isinstance(timelines, dict) else {},
                scene_count=len(scenes),
                scenes=scenes if isinstance(scenes, list) else [],
                alternative_titles=titles_alt if isinstance(titles_alt, list) else [],
                modified_at=datetime.datetime.fromtimestamp(
                    script_file.stat().st_mtime
                ).isoformat(),
            )
        )

    return items


def get_visual_queues() -> schemas.VisualQueuesReport:
    """Retrieves prompts queued for Google Flow (Omni 1.2, Veo 3.1) and RunningHub."""
    veo_queue = _read_json_safe(SCRIPTS_DIR / "google_flow_veo3_queue.json") or []
    omni_queue = _read_json_safe(SCRIPTS_DIR / "google_flow_omni_queue.json") or []
    mmaudio_queue = (
        _read_json_safe(SCRIPTS_DIR / "runninghub_mmaudio_prompts.json") or []
    )
    whoosh_queue = _read_json_safe(SCRIPTS_DIR / "runninghub_whoosh_prompts.json") or []

    return schemas.VisualQueuesReport(
        veo3_4k=schemas.VisualQueue(
            total=len(veo_queue),
            engine="Google Veo 3.1 4K (Hero Shots 8s - 2.39:1)",
            items=veo_queue if isinstance(veo_queue, list) else [],
        ),
        omni_flash=schemas.VisualQueue(
            total=len(omni_queue),
            engine="Gemini Omni Flash 1.2 (Continuity 15s)",
            items=omni_queue if isinstance(omni_queue, list) else [],
        ),
        runninghub_foley=schemas.FoleyQueue(
            total=len(mmaudio_queue) + len(whoosh_queue),
            engine="RunningHub MMAudio & Whoosh Foley",
            mmaudio=mmaudio_queue if isinstance(mmaudio_queue, list) else [],
            whoosh=whoosh_queue if isinstance(whoosh_queue, list) else [],
        ),
    )


def get_audio_library() -> schemas.AudioLibraryReport:
    """Scans and groups audio stems for the Web Audio API Mixer."""
    stems: dict[str, list[dict[str, Any]]] = {
        "voice": [],
        "ost": [],
        "foley": [],
        "master": [],
    }

    if AUDIO_DIR.exists():
        for f in AUDIO_DIR.glob("*.*"):
            if f.suffix.lower() not in [".mp3", ".wav", ".aac"]:
                continue
            name = f.name
            rel_url = f"/api/media/audio/{name}"
            size_kb = round(f.stat().st_size / 1024, 1)

            entry = {
                "name": name,
                "url": rel_url,
                "size_kb": size_kb,
                "stem_type": "voice",
            }

            if (
                "drone" in name.lower()
                or "ost" in name.lower()
                or "music" in name.lower()
            ):
                entry["stem_type"] = "ost"
                stems["ost"].append(entry)
            elif "foley" in name.lower() or "sound_design" in name.lower():
                entry["stem_type"] = "foley"
                stems["foley"].append(entry)
            elif (
                "final" in name.lower()
                or "master" in name.lower()
                or "mix" in name.lower()
            ):
                entry["stem_type"] = "master"
                stems["master"].append(entry)
            else:
                entry["stem_type"] = "voice"
                stems["voice"].append(entry)

    # Mastered subfolder
    if AUDIO_MASTERED_DIR.exists():
        for f in AUDIO_MASTERED_DIR.glob("*.*"):
            if f.suffix.lower() in [".mp3", ".wav"]:
                stems["master"].append(
                    {
                        "name": f.name,
                        "url": f"/api/media/audio/mastered/{f.name}",
                        "size_kb": round(f.stat().st_size / 1024, 1),
                        "stem_type": "master",
                    }
                )

    return schemas.AudioLibraryReport.model_validate(stems)


def get_approval_queue() -> list[schemas.ApprovalQueueItem]:
    """Builds the 1-Click Approval Queue with full packaging, thumbnails, and SEO."""
    queue: list[schemas.ApprovalQueueItem] = []

    # Check outputs
    if not OUTPUT_DIR.exists():
        return queue

    videos = list(OUTPUT_DIR.glob("*.mp4"))
    for vid in videos:
        vid_id = vid.stem
        video_url = f"/api/media/video/{vid.name}"
        size_mb = round(vid.stat().st_size / (1024 * 1024), 2)

        # Look for matching algorithm package
        pkg = {}
        for pfile in (
            ALGORITHM_PACKAGES_DIR.glob(f"*{vid_id}*.json")
            if ALGORITHM_PACKAGES_DIR.exists()
            else []
        ):
            pkg_data = _read_json_safe(pfile)
            if pkg_data:
                pkg = pkg_data
                break

        # If no specific package, pick first or fallback
        if not pkg and ALGORITHM_PACKAGES_DIR.exists():
            pkg_files = list(ALGORITHM_PACKAGES_DIR.glob("*.json"))
            if pkg_files:
                pkg = _read_json_safe(pkg_files[0]) or {}

        # Look for Dispute Kit
        dispute_kit_text = ""
        for dfile in (
            DISPUTE_KITS_DIR.glob("*.txt") if DISPUTE_KITS_DIR.exists() else []
        ):
            try:
                dispute_kit_text = dfile.read_text(encoding="utf-8")
                break
            except Exception as _exc_imp24:  # noqa: BLE001
                logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)

        # Look for Subtitles (.srt)
        subtitles: list[dict[str, str]] = []
        if SUBTITLES_DIR.exists():
            for sfile in SUBTITLES_DIR.glob("*.srt"):
                lang = sfile.stem.split("_")[-1]
                subtitles.append(
                    {
                        "lang": lang,
                        "filename": sfile.name,
                        "url": f"/api/media/subtitles/{sfile.name}",
                    }
                )

        # Thumbnails A/B/C
        thumbnails = [
            {
                "variant": "A",
                "label": "Tensão Psicológica (Close-up)",
                "url": "/static/img/thumb_a_placeholder.jpg",
                "file_path": None,
                "hypothesis": "Gera curiosidade extrema através de microexpressão tensa.",
            },
            {
                "variant": "B",
                "label": "Macro Tático / Radar CRT",
                "url": "/static/img/thumb_b_placeholder.jpg",
                "file_path": None,
                "hypothesis": "Atrai público militar/geopolítico com tela de alarme nuclear.",
            },
            {
                "variant": "C",
                "label": "Escala Histórica / B-52",
                "url": "/static/img/thumb_c_placeholder.jpg",
                "file_path": None,
                "hypothesis": "Impacto visual imediato com aeronave e iluminação de emergência.",
            },
        ]

        # Check real broll images as thumbnail candidates
        if BROLL_DIR.exists():
            broll_imgs = list(BROLL_DIR.glob("*.jpg")) + list(BROLL_DIR.glob("*.png"))
            for i, img in enumerate(broll_imgs[:3]):
                thumbnails[i]["url"] = f"/api/media/broll/{img.name}"
                thumbnails[i]["file_path"] = str(img)

        # Self-Certification pre-rate
        green_dollar = {
            "score": 100,
            "status": "APPROVED",
            "edsa_qualified": True,
            "ad_suitability": "Appropriate for all brand advertisers (Full Green Dollar)",
            "monetization_risk": "VERY_LOW",
        }

        queue.append(
            schemas.ApprovalQueueItem(
                video_id=vid_id,
                filename=vid.name,
                url=video_url,
                size_mb=size_mb,
                duration_est="14:28",
                aspect_ratio="2.39:1 (16:9 Letterbox Master)",
                seo_package=pkg if isinstance(pkg, dict) else {},
                dispute_kit=dispute_kit_text,
                subtitles=subtitles,
                thumbnails=thumbnails,
                green_dollar=green_dollar,
                status="waiting_approval",
            )
        )

    return queue


def get_quarantine_reports() -> list[schemas.QuarantineReportItem]:
    """Retrieves all quarantine reports from data/quarantine."""
    items: list[schemas.QuarantineReportItem] = []
    if not QUARANTINE_DIR.exists():
        return items

    for qdir in QUARANTINE_DIR.iterdir():
        if not qdir.is_dir():
            continue
        report_file = qdir / "quarantine_report.json"
        data = _read_json_safe(report_file) or {}
        items.append(
            schemas.QuarantineReportItem(
                dir_name=qdir.name,
                data=data,
                quarantined_at=datetime.datetime.fromtimestamp(
                    qdir.stat().st_mtime
                ).isoformat(),
            )
        )
    return items


def get_audio_items() -> list[schemas.AudioItem]:
    """Lists all generated narration and soundtrack files in data/final/audio/."""
    FINAL_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    items: list[schemas.AudioItem] = []
    exts = {".mp3", ".flac", ".wav", ".m4a", ".ogg"}
    try:
        for f in sorted(
            FINAL_AUDIO_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True
        ):
            if f.is_file() and f.suffix.lower() in exts:
                stat = f.stat()
                dt = datetime.datetime.fromtimestamp(
                    stat.st_mtime, tz=datetime.UTC
                ).isoformat()
                items.append(
                    schemas.AudioItem(
                        filename=f.name,
                        path=str(f),
                        size_bytes=stat.st_size,
                        created_at=dt,
                        audio_url=f"/api/audio/file/{f.name}",
                    )
                )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to list final audio items: %s", exc)
    return items


def is_safe_asset_path(path: Path) -> bool:
    """Verifies that path.resolve() is strictly inside DATA_DIR and not in protected directories.

    Protected directories: data/models, data/luts, data/templates.
    """
    try:
        resolved = Path(path).resolve()
        data_dir_resolved = DATA_DIR.resolve()

        # Must be strictly inside DATA_DIR (not DATA_DIR itself)
        if resolved == data_dir_resolved:
            return False

        try:
            resolved.relative_to(data_dir_resolved)
        except ValueError:
            return False

        # Must NOT be inside protected directories
        protected_dirs = [
            (DATA_DIR / "models").resolve(),
            (DATA_DIR / "luts").resolve(),
            (DATA_DIR / "templates").resolve(),
        ]
        for p in protected_dirs:
            if resolved == p:
                return False
            try:
                resolved.relative_to(p)
                return False
            except ValueError as _exc_imp24:
                logger.debug("Suppressed exception (%s): %s", type(_exc_imp24).__name__, _exc_imp24)

        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Error checking asset path safety: {exc}")
        return False


def _delete_path_entry(p: Path, deleted_files: list[str]) -> None:
    try:
        if p.is_file() or p.is_symlink():
            p.unlink()
            deleted_files.append(str(p))
        elif p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
            deleted_files.append(str(p))
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Failed to delete {p}: {exc}")


def _remove_episode_path(p: Path, seen: set[Path], deleted_files: list[str]) -> None:
    if p in seen or not p.exists():
        return
    seen.add(p)
    if not is_safe_asset_path(p):
        logger.warning(f"Path not safe for deletion: {p}")
        return
    _delete_path_entry(p, deleted_files)


def _sweep_episode_dirs(
    dirs: list[Path], patterns: list[str], seen: set[Path], deleted_files: list[str]
) -> None:
    for directory in dirs:
        if directory.exists():
            for pattern in patterns:
                for p in list(directory.glob(pattern)):
                    _remove_episode_path(p, seen, deleted_files)


def _episode_sweep_plan(video_id: str) -> list[tuple[list[Path], list[str]]]:
    """Directory groups and glob patterns swept per episode id, in deletion order."""
    return [
        # Master video in OUTPUT_DIR and FINAL_VIDEOS_DIR
        (
            [OUTPUT_DIR, FINAL_VIDEOS_DIR, DATA_DIR / "output", DATA_DIR / "final" / "videos"],
            [f"*{video_id}*"],
        ),
        # Subtitles
        ([SUBTITLES_DIR, DATA_DIR / "subtitles"], [f"*{video_id}*.srt", f"*{video_id}*"]),
        # SEO packages
        (
            [
                ALGORITHM_PACKAGES_DIR,
                PROCESSED_DIR / "algorithm_packages",
                DATA_DIR / "processed" / "algorithm_packages",
            ],
            [f"*{video_id}*.json", f"*{video_id}*"],
        ),
        # Dispute kits
        (
            [
                DISPUTE_KITS_DIR,
                PROCESSED_DIR / "dispute_kits",
                DATA_DIR / "processed" / "dispute_kits",
            ],
            [f"*{video_id}*.txt", f"*{video_id}*"],
        ),
        # Associated brolls
        ([BROLL_DIR, DATA_DIR / "broll"], [f"*{video_id}*"]),
        # Stems & quarantine
        (
            [
                AUDIO_DIR,
                FINAL_AUDIO_DIR,
                AUDIO_MASTERED_DIR,
                DATA_DIR / "audio",
                DATA_DIR / "final" / "audio",
                QUARANTINE_DIR,
                DATA_DIR / "quarantine",
            ],
            [f"*{video_id}*"],
        ),
    ]


def _is_episode_match(item: Any, video_id: str) -> bool:
    if isinstance(item, str):
        return item == video_id
    if isinstance(item, dict):
        return item.get("video_id") == video_id or item.get("id") == video_id
    return False


def _without_episode(items: list[Any], video_id: str) -> list[Any]:
    return [it for it in items if not _is_episode_match(it, video_id)]


def _clean_daemon_state_for_episode(video_id: str) -> None:
    """Drops the episode from both daemon queues and persists the state."""
    try:
        daemon_state = read_daemon_state()
        daemon_state.pending_approval_queue = _without_episode(
            daemon_state.pending_approval_queue, video_id
        )
        daemon_state.completed_episodes = _without_episode(
            daemon_state.completed_episodes, video_id
        )
        save_daemon_state(daemon_state)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Error updating daemon state during episode deletion: {exc}")


def delete_episode_data(video_id: str) -> schemas.DeleteEpisodeResult:
    """Safely deletes master video, subtitles, SEO packages, dispute kits, brolls, and cleans daemon state."""
    video_id = (video_id or "").strip()
    if not video_id:
        return schemas.DeleteEpisodeResult(
            status=schemas.AssetOperationStatus.ERROR,
            message="video_id cannot be empty",
            deleted_files=[],
            count=0,
        )

    deleted_files: list[str] = []
    seen: set[Path] = set()
    for dirs, patterns in _episode_sweep_plan(video_id):
        _sweep_episode_dirs(dirs, patterns, seen, deleted_files)

    _clean_daemon_state_for_episode(video_id)

    return schemas.DeleteEpisodeResult(
        status=schemas.AssetOperationStatus.SUCCESS,
        video_id=video_id,
        deleted_files=deleted_files,
        count=len(deleted_files),
    )


def delete_single_asset(category: str, filename: str) -> schemas.DeleteAssetResult:
    """Safely deletes an individual asset file or directory by category and filename."""
    norm_cat = (category or "").strip().lower()
    norm_file = (filename or "").strip()

    if not norm_file:
        return schemas.DeleteAssetResult(
            status=schemas.AssetOperationStatus.ERROR,
            message="filename cannot be empty",
        )

    category_map = {
        "output": OUTPUT_DIR,
        "video": FINAL_VIDEOS_DIR,
        "subtitles": SUBTITLES_DIR,
        "seo": ALGORITHM_PACKAGES_DIR,
        "dispute_kit": DISPUTE_KITS_DIR,
        "audio": AUDIO_DIR,
        "broll": BROLL_DIR,
        "quarantine": QUARANTINE_DIR,
        "scripts": SCRIPTS_DIR,
    }

    if norm_cat not in category_map:
        return schemas.DeleteAssetResult(
            status=schemas.AssetOperationStatus.ERROR,
            message=f"Invalid category '{category}'. Valid categories: {list(category_map.keys())}",
        )

    target: Path | None = None

    if norm_cat == "video":
        candidates = [
            FINAL_VIDEOS_DIR / norm_file,
            OUTPUT_DIR / norm_file,
            DATA_DIR / "final" / "videos" / norm_file,
            DATA_DIR / "output" / norm_file,
        ]
        for c in candidates:
            if c.exists():
                target = c
                break
        if target is None:
            target = FINAL_VIDEOS_DIR / norm_file

    elif norm_cat == "audio":
        candidates = [
            AUDIO_DIR / norm_file,
            AUDIO_MASTERED_DIR / norm_file,
            FINAL_AUDIO_DIR / norm_file,
            DATA_DIR / "audio" / norm_file,
            DATA_DIR / "final" / "audio" / norm_file,
        ]
        for c in candidates:
            if c.exists():
                target = c
                break
        if target is None:
            target = AUDIO_DIR / norm_file

    else:
        base_dir = category_map[norm_cat]
        target = base_dir / norm_file

    if not is_safe_asset_path(target):
        return schemas.DeleteAssetResult(
            status=schemas.AssetOperationStatus.ERROR,
            message=f"Unsafe asset path: '{filename}'",
        )

    if not target.exists():
        return schemas.DeleteAssetResult(
            status=schemas.AssetOperationStatus.NOT_FOUND,
            message=f"Asset '{filename}' not found in category '{category}'",
        )

    is_dir = target.is_dir()
    try:
        if is_dir:
            shutil.rmtree(target)
        else:
            target.unlink()
    except Exception as exc:  # noqa: BLE001
        return schemas.DeleteAssetResult(
            status=schemas.AssetOperationStatus.ERROR,
            message=f"Failed to delete asset: {exc}",
        )

    return schemas.DeleteAssetResult(
        status=schemas.AssetOperationStatus.SUCCESS,
        category=norm_cat,
        filename=norm_file,
        is_dir=is_dir,
        deleted=str(target),
    )


def reset_pipeline_data(include_scripts: bool = True) -> schemas.ResetPipelineResult:
    """Safely purges generated pipeline files and resets darkfactory_daemon_state.json to initial factory state.

    Preserves data/models, data/luts, data/templates.
    """
    purge_dirs = [
        OUTPUT_DIR,
        FINAL_VIDEOS_DIR,
        FINAL_AUDIO_DIR,
        AUDIO_DIR,
        BROLL_DIR,
        QUARANTINE_DIR,
        SUBTITLES_DIR,
        DATA_DIR / "test_generations",
        DATA_DIR / "staging",
        DATA_DIR / "raw",
        ALGORITHM_PACKAGES_DIR,
        DISPUTE_KITS_DIR,
    ]

    deleted_items: list[str] = []
    seen: set[Path] = set()

    for pdir in purge_dirs:
        if not pdir.exists():
            continue
        try:
            for item in list(pdir.iterdir()):
                if item in seen:
                    continue
                seen.add(item)
                if not is_safe_asset_path(item):
                    continue
                try:
                    if item.is_file() or item.is_symlink():
                        item.unlink()
                        deleted_items.append(str(item))
                    elif item.is_dir():
                        shutil.rmtree(item, ignore_errors=True)
                        deleted_items.append(str(item))
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"Error removing {item}: {exc}")
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Error accessing directory {pdir}: {exc}")

    # Recreate target directories
    for pdir in purge_dirs:
        pdir.mkdir(parents=True, exist_ok=True)
    (AUDIO_DIR / "mastered").mkdir(parents=True, exist_ok=True)

    # If include_scripts is True, delete JSON scripts in scripts/
    if include_scripts and SCRIPTS_DIR.exists():
        for script_file in list(SCRIPTS_DIR.glob("*.json")):
            if script_file in seen:
                continue
            seen.add(script_file)
            if is_safe_asset_path(script_file):
                try:
                    script_file.unlink()
                    deleted_items.append(str(script_file))
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"Error removing script {script_file}: {exc}")

    # Reset darkfactory_daemon_state.json to initial factory state
    initial_daemon_state = schemas.DaemonState(
        status="idle",
        last_heartbeat=datetime.datetime.now(datetime.UTC).isoformat(),
        current_topic=None,
        current_topic_index=0,
        completed_episodes=[],
        pending_approval_queue=[],
        total_productions=0,
    )
    try:
        save_daemon_state(initial_daemon_state)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"Error saving initial daemon state: {exc}")

    return schemas.ResetPipelineResult(
        status=schemas.AssetOperationStatus.SUCCESS,
        include_scripts=include_scripts,
        deleted_count=len(deleted_items),
        deleted_items=deleted_items,
        daemon_state_reset=True,
    )
