"""DarkFactory — MiniMax Music 3 Cinematic Soundtrack Engine.

Connects to RunningHub ComfyUI RPA (Workflow 2120003151633174529) or procedural fallback
to generate 4-part symphonic tension soundtracks (Hans Zimmer / Ludwig Göransson)
for dark documentary films and archival documentary assets.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# Windows UTF-8 enforcement (ADR-01)
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001, S110
        pass

logger = logging.getLogger("MiniMaxMusicEngine")

BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
FINAL_AUDIO_DIR: Path = BASE_DIR / "data" / "final" / "audio"
FINAL_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

# Cinematic Soundtrack Archetypes (Strictly Instrumental - Zero Vocals)
INSTRUMENTAL_TAGS: str = (
    "### Global Metadata\n"
    "[Instrumental track, purely orchestral score, no vocals, non-vocal, cinematic background soundtrack]\n"
    "### Vocal Details\n"
    "[No vocals, instrumental only, no singing, no voice, no choir, no humming]\n"
    "### Style Description\n"
)

DEFAULT_INSTRUMENTAL_STRUCTURE: str = (
    "[Instrumental]\n"
    "[Intro: Instrumental]\n"
    "[Tension: Instrumental]\n"
    "[Climax: Instrumental]\n"
    "[Outro: Instrumental]"
)

MUSIC_PRESETS: dict[str, dict[str, str]] = {
    "hans_zimmer_tension": {
        "style": (
            f"{INSTRUMENTAL_TAGS}"
            "Hans Zimmer style acoustic architecture, dark cinematic tension soundtrack, "
            "60 BPM mechanical clockwork pulse, analog modular synth bass drones, swelling cello ostinatos, "
            "resonant Taiko impacts, wall of sound crescendo, Christopher Nolan Oppenheimer thriller soundscape."
        ),
        "structure": DEFAULT_INSTRUMENTAL_STRUCTURE,
    },
    "ludwig_goransson_action": {
        "style": (
            f"{INSTRUMENTAL_TAGS}"
            "Ludwig Göransson modern thriller score, distorted 808 sub-bass, rapid acoustic staccato strings, "
            "metallic industrial percussion, intense suspense pacing, Tenet acoustic reverse motifs, high energy."
        ),
        "structure": DEFAULT_INSTRUMENTAL_STRUCTURE,
    },
    "cold_war_espionage": {
        "style": (
            f"{INSTRUMENTAL_TAGS}"
            "Cold War espionage suspense soundtrack, 55 Hz low frequency drone, ominous BBC documentary tone, "
            "subtle analog radar ticks, mysterious cello harmonies, quiet rising dread, historical solemnity."
        ),
        "structure": DEFAULT_INSTRUMENTAL_STRUCTURE,
    },
    "cyber_warfare": {
        "style": (
            f"{INSTRUMENTAL_TAGS}"
            "Cyber warfare grid collapse score, dark ambient synthwave bassline, high tension countdown, "
            "glitching electronic textures, atmospheric sub-bass, sterile cold acoustic design."
        ),
        "structure": DEFAULT_INSTRUMENTAL_STRUCTURE,
    },
}


@dataclass
class MusicTrackResult:
    """Result container for generated soundtrack track."""
    audio_path: Path
    filename: str
    duration_seconds: float
    style: str
    structure: str
    engine: str
    filesize_bytes: int


class MiniMaxMusicEngine:
    """Orchestrates MiniMax Music 3 generation on RunningHub with procedural fallback."""

    def __init__(self, output_dir: Path | str | None = None) -> None:
        self.output_dir = Path(output_dir).resolve() if output_dir else FINAL_AUDIO_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build_prompts(
        self,
        preset_name: str = "hans_zimmer_tension",
        custom_style: str | None = None,
        custom_structure: str | None = None,
    ) -> tuple[str, str]:
        """Returns (style_prompt, structure_prompt) according to requested style,
        enforcing strict instrumental generation (zero vocals, choir, or singing).
        """
        preset = MUSIC_PRESETS.get(preset_name, MUSIC_PRESETS["hans_zimmer_tension"])
        base_style = custom_style or preset["style"]

        # Ensure explicit instrumental and non-vocal directives are permanently present
        if "### Vocal Details" not in base_style and "no vocals" not in base_style.lower():
            style = (
                f"{INSTRUMENTAL_TAGS}"
                f"{base_style.strip()}"
            )
        else:
            style = base_style

        # Ensure structure is strictly non-vocal instrumental
        if custom_structure:
            structure = custom_structure
            if "[Instrumental" not in structure:
                structure = f"[Instrumental]\n{structure}"
        else:
            structure = preset["structure"]

        return style, structure

    def generate_soundtrack(
        self,
        preset_name: str = "hans_zimmer_tension",
        custom_style: str | None = None,
        custom_structure: str | None = None,
        duration_sec: float = 180.0,
        destination_path: Path | str | None = None,
        force_procedural: bool = False,
        allow_procedural_fallback: bool = False,
    ) -> MusicTrackResult:
        """Generates a soundtrack using MiniMax Music 3 on RunningHub or procedural fallback.

        Args:
            preset_name: One of 'hans_zimmer_tension', 'ludwig_goransson_action', 'cold_war_espionage', 'cyber_warfare'.
            custom_style: Optional override for style description (Node #15).
            custom_structure: Optional override for structure prompt (Node #16).
            duration_sec: Duration in seconds (Node #14, default 180.0).
            destination_path: Optional exact output file destination.
            force_procedural: If True, bypasses RunningHub and uses local procedural synthesis (mock testing only).
            allow_procedural_fallback: If False (default), raises structured error if RunningHub fails.
        """
        style, structure = self.build_prompts(preset_name, custom_style, custom_structure)

        if not force_procedural:
            try:
                from src.factory.runninghub_bot import run_minimax_music_bot
                logger.info(f"Triggering MiniMax Music 3 on RunningHub ({preset_name}, {duration_sec}s)...")
                res = run_minimax_music_bot(
                    style=style,
                    structure=structure,
                    duration_sec=duration_sec,
                    destination_dir=self.output_dir,
                )
                saved_files = res.get("saved_files", [])
                if saved_files:
                    primary_file = saved_files[0]
                    p = self.output_dir / primary_file
                    if p.exists() and p.stat().st_size > 1000:
                        if destination_path:
                            dest = Path(destination_path).resolve()
                            dest.parent.mkdir(parents=True, exist_ok=True)
                            p.replace(dest)
                            p = dest
                        logger.info(f"✅ MiniMax Music 3 generated via RunningHub: {p.name}")
                        return MusicTrackResult(
                            audio_path=p,
                            filename=p.name,
                            duration_seconds=duration_sec,
                            style=style,
                            structure=structure,
                            engine="minimax_music_3",
                            filesize_bytes=p.stat().st_size,
                        )
            except Exception as e:  # noqa: BLE001
                logger.warning(f"RunningHub MiniMax Music RPA unavailable or failed ({e}).")
                if not allow_procedural_fallback:
                    quarantine_dir = BASE_DIR / "data" / "quarantine" / f"minimax_music_fail_{int(time.time())}"
                    quarantine_dir.mkdir(parents=True, exist_ok=True)
                    error_report = {
                        "service": "RunningHub MiniMax Music 3",
                        "status": "ERROR",
                        "error_type": "RUNNINGHUB_GENERATION_FAILED",
                        "message": f"RunningHub MiniMax Music RPA falhou: {e}",
                        "preset": preset_name,
                        "style": style,
                        "duration_sec": duration_sec,
                        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    }
                    report_file = quarantine_dir / "quarantine_report.json"
                    report_file.write_text(json.dumps(error_report, indent=2, ensure_ascii=False), encoding="utf-8")
                    logger.error("🛑 [FALHA ESTRUTURADA DE ÁUDIO - RUNNINGHUB]:\n%s", json.dumps(error_report, indent=2, ensure_ascii=False))
                    raise RuntimeError(
                        f"CRITICAL: RunningHub MiniMax Music 3 falhou ({e}). "
                        f"Fallback offline procedimental foi permanentemente desativado. "
                        f"Relatório de erro estruturado em: {report_file}"
                    )

        # Procedural fallback synthesis (48kHz 16-bit Hans Zimmer soundbed)
        from src.video.audio_engine import DarkFactoryAudioEngine
        audio_engine = DarkFactoryAudioEngine(output_dir=self.output_dir)
        profile_map = {
            "hans_zimmer_tension": "cold_war_espionage",
            "cold_war_espionage": "cold_war_espionage",
            "ludwig_goransson_action": "cyber_warfare",
            "cyber_warfare": "cyber_warfare",
        }
        chosen_profile = profile_map.get(preset_name, "cold_war_espionage")
        soundbed = audio_engine.generate_procedural_soundbed(
            duration_seconds=min(duration_sec, 60.0),
            profile_name=chosen_profile,
            destination_path=destination_path,
        )
        logger.info(f"✅ Soundtrack generated via procedural fallback: {soundbed.filename}")
        return MusicTrackResult(
            audio_path=soundbed.audio_path,
            filename=soundbed.filename,
            duration_seconds=soundbed.duration_seconds,
            style=style,
            structure=structure,
            engine="procedural_fallback",
            filesize_bytes=soundbed.filesize_bytes,
        )
