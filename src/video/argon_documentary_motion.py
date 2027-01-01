"""Gemini 4 Argon Documentary Motion Engine (Swiss-Telemetry Kinetic Manifesto).

Ultra-high-fidelity motion design engine unifying:
1. Swiss-Telemetry Kinetic Manifesto (Josef Müller-Brockmann × GMUNK × Kyle Cooper).
2. HyperFrames + GSAP 3.14 deterministic paused timelines (`window.__timelines["main"] = tl`).
3. Monumental typography (Big Shoulders Display 900/300 + IBM Plex Mono tabular telemetry + Instrument Serif italic).
4. 3D CSS perspective stage (perspective: 1250px, stepped Z-planes from Z=-200px to Z=+200px with 3-axis Euler gimbal).
5. Procedural Catmull-Rom trajectory splines, ±2σ confidence corridors, and +4.82σ anomaly reticle locks.
6. Mechanical shutter polarity inversions (Obsidian #090A0D -> Archival Paper #F4F1EA).
7. Playwright Headless Chromium deterministic seek-and-render pipe directly into FFmpeg.
"""

from __future__ import annotations

import base64
import logging
import subprocess
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field

from src.video.ffmpeg_processor import get_ffmpeg_binary
from src.video.motion_contracts import MotionChromeLabels
from src.video.render_progress import FrameProgressCallback

logger = logging.getLogger("argon_documentary_motion")
BASE_DIR = Path(__file__).resolve().parent.parent.parent
SKILL_DIR = BASE_DIR / ".agents" / "skills" / "gemini-4-argon-motion-design"
FONTS_DIR = SKILL_DIR / "fonts"
VENDOR_DIR = SKILL_DIR / "vendor"
DEFAULT_OUTPUT_DIR = BASE_DIR / "data" / "final" / "motion_overlays"
BROLL_DIR = BASE_DIR / "data" / "broll"
BANNED_FONTS: list[str] = [
    "Inter",
    "Roboto",
    "Open Sans",
    "Noto Sans",
    "Arimo",
    "Lato",
    "Source Sans",
    "PT Sans",
    "Nunito",
    "Poppins",
    "Outfit",
    "Sora",
    "Playfair Display",
    "Cormorant Garamond",
    "Bodoni Moda",
    "EB Garamond",
    "Cinzel",
    "Prata",
    "Syne",
]


class ArgonMotionArchetype(str, Enum):
    """Canonic investigative motion archetypes for Cold War documentaries."""

    RADAR_TELEMETRY = "radar_telemetry"
    ZSPACE_BUNKER_PARALLAX = "zspace_bunker"
    CLASSIFIED_DOSSIER_INVERSION = "classified_dossier"
    NETFLIX_OSINT_STAGE = "netflix_osint"


class ArgonDocumentaryConfig(BaseModel):
    """Pydantic v2 configuration schema for an Argon documentary motion scene."""

    scene_id: int = Field(gt=0, description="Identificador da cena no roteiro")
    archetype: ArgonMotionArchetype
    title: str = Field(
        min_length=1, description="Título monumental em Big Shoulders Display 900"
    )
    subtitle: str = Field(
        default="", description="Subtítulo em Big Shoulders Display 300"
    )
    narrative_thesis: str = Field(
        default="", description="Texto editorial em IBM Plex Mono + Instrument Serif"
    )
    telemetry_code: str = Field(
        default="DF-ARCHIVE // INVESTIGATIVE MOTION",
        description="Código de cabeçalho HUD",
    )
    chrome: MotionChromeLabels = Field(
        default_factory=MotionChromeLabels,
        description="Rótulos de HUD/ chrome do template (episódio-neutros)",
    )
    metrics: dict[str, str] = Field(
        default_factory=dict,
        description="Métricas tabulares (font-variant-numeric: tabular-nums)",
    )
    archival_image_path: str | None = None
    duration_sec: float = Field(default=6.0, gt=0.0, le=30.0)
    fps: int = Field(default=30, ge=24, le=60)
    width: int = 1920
    height: int = 1080


class ArgonRenderResult(BaseModel):
    """DTO representing the result of an Argon motion render operation."""

    video_path: Path
    html_path: Path
    preview_image_path: Path | None = None
    duration_sec: float
    fps: int
    width: int
    height: int
    rendered_frames: int
    engine: str = "playwright_argon_hyperframes"


_CACHED_FONTS_BASE64: dict[str, str] = {}
_CACHED_GSAP_CODE: str | None = None


def _get_font_base64(font_filename: str) -> str:
    """Read and cache base64 encoded WOFF2 font for 100% offline self-contained HTML."""
    if font_filename in _CACHED_FONTS_BASE64:
        return _CACHED_FONTS_BASE64[font_filename]
    font_path = FONTS_DIR / font_filename
    if font_path.is_file():
        encoded = base64.b64encode(font_path.read_bytes()).decode("ascii")
        _CACHED_FONTS_BASE64[font_filename] = encoded
        return encoded
    return ""


def _get_gsap_code() -> str:
    """Read local minified GSAP 3.14.2 code."""
    global _CACHED_GSAP_CODE
    if _CACHED_GSAP_CODE is not None:
        return _CACHED_GSAP_CODE
    gsap_path = VENDOR_DIR / "gsap.min.js"
    if gsap_path.is_file():
        _CACHED_GSAP_CODE = gsap_path.read_text(encoding="utf-8", errors="ignore")
        return _CACHED_GSAP_CODE
    return ""


class ArgonMotionEngine:
    """Master Swiss-Telemetry Kinetic Engine for DarkFactory."""

    def __init__(
        self, output_dir: Path | None = None, broll_dir: Path | None = None
    ) -> None:
        self.output_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
        self.broll_dir = Path(broll_dir) if broll_dir else BROLL_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.broll_dir.mkdir(parents=True, exist_ok=True)

    def build_html(self, config: ArgonDocumentaryConfig) -> str:
        """Generate a 100% self-contained Full HD HTML composition following the Swiss-Telemetry Manifesto."""
        bs_300 = _get_font_base64("big-shoulders-300.woff2")
        bs_900 = _get_font_base64("big-shoulders-900.woff2")
        ibm_400 = _get_font_base64("ibm-plex-mono-400.woff2")
        ibm_600 = _get_font_base64("ibm-plex-mono-600.woff2")
        inst_serif = _get_font_base64("instrument-serif-italic.woff2")
        gsap_local_path = VENDOR_DIR / "gsap.min.js"
        gsap_script_src = (
            gsap_local_path.as_uri()
            if gsap_local_path.is_file()
            else "vendor/gsap.min.js"
        )
        img_b64 = ""
        if config.archival_image_path:
            p = Path(config.archival_image_path)
            if not p.is_file():
                candidate = self.broll_dir / f"scene_{config.scene_id}.jpg"
                if candidate.is_file():
                    p = candidate
            if p.is_file():
                try:
                    img_b64 = "data:image/jpeg;base64," + base64.b64encode(
                        p.read_bytes()
                    ).decode("ascii")
                except Exception:  # noqa: BLE001
                    img_b64 = ""
        if config.archetype == ArgonMotionArchetype.RADAR_TELEMETRY:
            content_html, animation_js = self._build_radar_telemetry_archetype(
                config, img_b64
            )
        elif config.archetype == ArgonMotionArchetype.ZSPACE_BUNKER_PARALLAX:
            content_html, animation_js = self._build_zspace_bunker_archetype(
                config, img_b64
            )
        elif config.archetype == ArgonMotionArchetype.CLASSIFIED_DOSSIER_INVERSION:
            content_html, animation_js = self._build_classified_dossier_archetype(
                config, img_b64
            )
        else:
            content_html, animation_js = self._build_netflix_osint_archetype(
                config, img_b64
            )
        html = f'<!DOCTYPE html>\n<html lang="en">\n<head>\n  <meta charset="UTF-8">\n  <title>ARGON // SCENE {config.scene_id} // {config.title}</title>\n  <style>\n    @font-face {{\n      font-family: "Big Shoulders Display";\n      src: url("data:font/woff2;base64,{bs_300}") format("woff2");\n      font-weight: 300;\n      font-style: normal;\n    }}\n    @font-face {{\n      font-family: "Big Shoulders Display";\n      src: url("data:font/woff2;base64,{bs_900}") format("woff2");\n      font-weight: 900;\n      font-style: normal;\n    }}\n    @font-face {{\n      font-family: "IBM Plex Mono";\n      src: url("data:font/woff2;base64,{ibm_400}") format("woff2");\n      font-weight: 400;\n      font-style: normal;\n    }}\n    @font-face {{\n      font-family: "IBM Plex Mono";\n      src: url("data:font/woff2;base64,{ibm_600}") format("woff2");\n      font-weight: 600;\n      font-style: normal;\n    }}\n    @font-face {{\n      font-family: "Instrument Serif";\n      src: url("data:font/woff2;base64,{inst_serif}") format("woff2");\n      font-weight: 400;\n      font-style: italic;\n    }}\n\n    * {{ box-sizing: border-box; margin: 0; padding: 0; }}\n    body {{\n      width: 1920px;\n      height: 1080px;\n      overflow: hidden;\n      background: #090A0D;\n      font-family: "IBM Plex Mono", monospace;\n      -webkit-font-smoothing: antialiased;\n      user-select: none;\n    }}\n    #root {{\n      position: relative;\n      width: 1920px;\n      height: 1080px;\n      overflow: hidden;\n    }}\n    .bg-grid-dark {{\n      position: absolute;\n      top: 0; left: 0; width: 1920px; height: 1080px;\n      background-image:\n        linear-gradient(to right, rgba(163, 173, 194, 0.07) 1px, transparent 1px),\n        linear-gradient(to bottom, rgba(163, 173, 194, 0.07) 1px, transparent 1px);\n      background-size: 120px 120px;\n      pointer-events: none;\n      z-index: 0;\n    }}\n    .bg-watermark-dark {{\n      position: absolute;\n      right: -30px; bottom: -70px;\n      font-family: "Big Shoulders Display", sans-serif;\n      font-weight: 900;\n      font-size: 440px;\n      line-height: 0.8;\n      letter-spacing: -0.04em;\n      color: rgba(247, 246, 242, 0.035);\n      pointer-events: none;\n      z-index: 0;\n    }}\n    .hud-bar-dark {{\n      display: flex; flex-direction: row; align-items: center; justify-content: space-between;\n      width: 100%; height: 54px; padding: 0 24px; background: #131722; border: 1px solid #2A3246;\n      color: #F7F6F2; font-family: "IBM Plex Mono", monospace; font-size: 18px; font-weight: 600;\n      font-variant-numeric: tabular-nums; font-variant-ligatures: none;\n    }}\n    .hud-accent-volt {{ color: #D4FF00; font-weight: 600; }}\n    .hud-accent-vermilion {{ color: #FF4D38; font-weight: 600; }}\n    .hud-muted-dark {{ color: #A3ADC2; font-weight: 400; }}\n  </style>\n</head>\n<body>\n  <div id="root" data-scene-id="{config.scene_id}" data-fps="{config.fps}">\n    {content_html}\n  </div>\n  <script src="{gsap_script_src}"></script>\n  <script>\n    window.__timelines = window.__timelines || {{}};\n    var tl = gsap.timeline({{ paused: true }});\n    {animation_js}\n    window.__timelines["main"] = tl;\n  </script>\n</body>\n</html>'
        return html

    def _build_radar_telemetry_archetype(
        self, config: ArgonDocumentaryConfig, img_b64: str
    ) -> tuple[str, str]:
        """Soviet Early Warning Radar Anomaly & Catmull-Rom Trajectory Splines."""
        metrics_html = "".join(
            (
                f'<div class="kpi-box"><span class="kpi-lbl">{k}</span><span class="kpi-val">{v}</span></div>'
                for k, v in config.metrics.items()
            )
        )
        if not metrics_html:
            metrics_html = '\n              <div class="kpi-box"><span class="kpi-lbl">{config.chrome.kpi_1_label}</span><span class="kpi-val">{config.chrome.kpi_1_value}</span></div>\n              <div class="kpi-box"><span class="kpi-lbl">{config.chrome.kpi_2_label}</span><span class="kpi-val">{config.chrome.kpi_2_value}</span></div>\n              <div class="kpi-box"><span class="kpi-lbl">{config.chrome.kpi_3_label}</span><span class="kpi-val">{config.chrome.kpi_3_value}</span></div>\n            '
        content = f"""\n        <div class="bg-grid-dark"></div>\n        <div class="bg-watermark-dark">01</div>\n        <div style="position: relative; z-index: 2; display: flex; flex-direction: column; justify-content: space-between; width: 100%; height: 100%; padding: 56px 88px;">\n          <!-- Top HUD -->\n          <div class="hud-bar-dark" id="radar-hud-top">\n            <div><span class="hud-accent-volt">{config.chrome.system_label}</span> · <span class="hud-muted-dark">{config.chrome.satellite_label}</span></div>\n            <div><span class="hud-accent-vermilion">{config.chrome.anomaly_label}</span> · <span class="hud-muted-dark">{config.telemetry_code}</span></div>\n          </div>\n\n          <!-- Main Center Stage -->\n          <div style="display: flex; flex-direction: row; gap: 48px; flex: 1; align-items: stretch; margin: 32px 0;">\n            <!-- Left Narrative Column -->\n            <div style="width: 780px; display: flex; flex-direction: column; justify-content: space-between;">\n              <div style="display: flex; flex-direction: column; gap: 8px;">\n                <div style="display: inline-flex; align-self: flex-start; padding: 8px 18px; background: #171D2C; border-left: 4px solid #D4FF00; color: #D4FF00; font-size: 18px; font-weight: 600;">ACT 01 // CRITICAL WARNING</div>\n                <div id="radar-title-1" style="font-family: 'Big Shoulders Display', sans-serif; font-size: 112px; font-weight: 900; line-height: 0.92; color: #F7F6F2; text-transform: uppercase;">{config.title}</div>\n                <div id="radar-title-2" style="font-family: 'Big Shoulders Display', sans-serif; font-size: 96px; font-weight: 300; line-height: 0.94; color: #D4FF00; text-transform: uppercase;">{config.subtitle}</div>\n                <div style="font-size: 20px; color: #A3ADC2; line-height: 1.5; margin-top: 14px;">\n                  {config.narrative_thesis}\n                  <span style="font-family: 'Instrument Serif', serif; font-style: italic; color: #F7F6F2;"> {config.chrome.osint_source}</span>\n                </div>\n              </div>\n              <!-- Tabular KPIs -->\n              <div style="display: flex; flex-direction: row; gap: 20px;" id="radar-kpi-row">\n                {metrics_html}\n              </div>\n            </div>\n\n            <!-- Right Telemetry Observatory Stage -->\n            <div style="flex: 1; background: #131722; border: 1px solid #2A3246; position: relative; overflow: hidden; display: flex; align-items: center; justify-content: center;" id="radar-screen">\n              <svg viewBox="0 0 860 620" style="width: 100%; height: 100%; display: block;">\n                <!-- Grid coordinates -->\n                <circle cx="430" cy="310" r="260" fill="none" stroke="#2A3246" stroke-width="1.5" stroke-dasharray="8 6"/>\n                <circle cx="430" cy="310" r="180" fill="none" stroke="#2A3246" stroke-width="1.5"/>\n                <circle cx="430" cy="310" r="90" fill="none" stroke="#2A3246" stroke-width="1.5"/>\n                <line x1="430" y1="40" x2="430" y2="580" stroke="#2A3246" stroke-width="1.5"/>\n                <line x1="160" y1="310" x2="700" y2="310" stroke="#2A3246" stroke-width="1.5"/>\n\n                <!-- Normal variance ±2σ confidence corridor -->\n                <polygon id="radar-corridor" points="180,310 320,240 500,190 710,130 730,170 520,240 340,300 180,330" fill="rgba(212, 255, 0, 0.08)" stroke="rgba(212, 255, 0, 0.25)" stroke-width="1"/>\n\n                <!-- Catmull-Rom Trajectory Spline -->\n                <path id="radar-spline-main" d="M 180 320 Q 360 210, 520 200 T 720 140" fill="none" stroke="#D4FF00" stroke-width="4.5" stroke-linecap="round"/>\n                <path id="radar-spline-sec" d="M 180 325 Q 380 230, 530 220 T 735 155" fill="none" stroke="#FF4D38" stroke-width="3" stroke-linecap="round" stroke-dasharray="12 6"/>\n\n                <!-- Anomaly Target Reticle Lock (+4.82σ) -->\n                <g id="radar-anomaly-lock" transform="translate(720, 140)">\n                  <circle cx="0" cy="0" r="32" fill="none" stroke="#FF4D38" stroke-width="3"/>\n                  <circle cx="0" cy="0" r="48" fill="none" stroke="#FF4D38" stroke-width="1.5" stroke-dasharray="10 8"/>\n                  <line x1="-56" y1="0" x2="-36" y2="0" stroke="#FF4D38" stroke-width="3"/>\n                  <line x1="36" y1="0" x2="56" y2="0" stroke="#FF4D38" stroke-width="3"/>\n                  <line x1="0" y1="-56" x2="0" y2="-36" stroke="#FF4D38" stroke-width="3"/>\n                  <line x1="0" y1="36" x2="0" y2="56" stroke="#FF4D38" stroke-width="3"/>\n                  <text x="64" y="8" fill="#FF4D38" font-family="IBM Plex Mono" font-size="16" font-weight="600">+4.82σ LOCK</text>\n                </g>\n\n                <!-- Rotating radar sweep beam -->\n                <line id="radar-sweep" x1="430" y1="310" x2="690" y2="180" stroke="#D4FF00" stroke-width="2.5" opacity="0.85"/>\n              </svg>\n            </div>\n          </div>\n\n          <!-- Bottom HUD -->\n          <div class="hud-bar-dark" id="radar-hud-bot">\n            <span class="hud-muted-dark">{config.chrome.system_label} // {config.chrome.satellite_label}</span>\n            <span class="hud-accent-volt">PROTOCOL: 120 BPM TIME CLOCK // DETERMINISTIC TIMELINE</span>\n          </div>\n        </div>\n        """
        style_extra = "\n        .kpi-box { flex: 1; padding: 18px; background: #0D111B; border: 1px solid #2A3246; display: flex; flex-direction: column; gap: 6px; }\n        .kpi-lbl { font-size: 14px; color: #A3ADC2; font-weight: 600; }\n        .kpi-val { font-family: 'Big Shoulders Display', sans-serif; font-size: 42px; font-weight: 900; color: #F7F6F2; font-variant-numeric: tabular-nums; }\n        "
        content = f"<style>{style_extra}</style>" + content
        anim = f'\n        tl.from("#radar-hud-top", {{ y: -40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.1);\n        tl.from("#radar-hud-bot", {{ y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.15);\n        tl.from("#radar-title-1", {{ x: -60, opacity: 0, duration: 0.6, ease: "expo.out" }}, 0.25);\n        tl.from("#radar-title-2", {{ x: -60, opacity: 0, duration: 0.6, ease: "expo.out" }}, 0.38);\n        tl.from("#radar-screen", {{ scale: 0.95, opacity: 0, duration: 0.7, ease: "power2.out" }}, 0.30);\n        tl.from("#radar-spline-main", {{ strokeDashoffset: 1200, duration: 2.2, ease: "power2.inOut" }}, 0.5);\n        tl.from("#radar-spline-sec", {{ strokeDashoffset: 1200, duration: 2.4, ease: "power2.inOut" }}, 0.7);\n        tl.from("#radar-anomaly-lock", {{ scale: 0, opacity: 0, duration: 0.6, ease: "back.out(2)" }}, 1.8);\n        tl.to("#radar-sweep", {{ rotation: 360, svgOrigin: "430 310", duration: {config.duration_sec}, ease: "none", repeat: 0 }}, 0.0);\n        '
        return (content, anim)

    def _build_zspace_bunker_archetype(
        self, config: ArgonDocumentaryConfig, img_b64: str
    ) -> tuple[str, str]:
        """3D CSS Perspective Stage & Stepped Z-Planes (perspective: 1250px) through Serpukhov-15."""
        img_tag = ""
        if img_b64:
            img_tag = f'<img src="{img_b64}" style="width: 100%; height: 100%; object-fit: cover; filter: contrast(1.2) grayscale(0.6) brightness(0.85);">'
        else:
            img_tag = f'<div style="width: 100%; height: 100%; background: #101622; display: flex; align-items: center; justify-content: center; color: #A3ADC2; font-size: 24px;">{config.chrome.console_label}</div>'
        content = f"""\n        <div class="bg-grid-dark"></div>\n        <div class="bg-watermark-dark">02</div>\n        <div style="position: relative; z-index: 2; display: flex; flex-direction: column; justify-content: space-between; width: 100%; height: 100%; padding: 56px 88px;">\n          <!-- Top HUD -->\n          <div class="hud-bar-dark" id="zspace-hud-top">\n            <div><span class="hud-accent-volt">3D SPATIAL GIMBAL</span> · <span class="hud-muted-dark">EULER 3-AXIS CAMERA</span></div>\n            <div><span class="hud-accent-vermilion">STAGE PERSPECTIVE: 1250PX</span> · <span class="hud-muted-dark">{config.telemetry_code}</span></div>\n          </div>\n\n          <!-- 3D Perspective Stage -->\n          <div style="perspective: 1250px; width: 100%; flex: 1; margin: 30px 0; display: flex; align-items: center; justify-content: center; overflow: hidden; background: #0B0E16; border: 1px solid #2A3246; position: relative;">\n            <div id="zspace-rig" style="position: relative; width: 920px; height: 620px; transform-style: preserve-3d;">\n              <!-- Plane Z=-200 (Background Radar Grid) -->\n              <div id="z-plane-bg" style="position: absolute; width: 100%; height: 100%; border: 1px dashed rgba(92, 225, 230, 0.3); transform: translateZ(-200px); background: rgba(13, 17, 27, 0.7); display: flex; align-items: flex-end; padding: 24px; color: #5CE1E6; font-size: 16px;">\n                PLANE L05 // Z = -200px // RADAR BACKGROUND MATRIX\n              </div>\n\n              <!-- Plane Z=-100 (Historical Archival Stills) -->\n              <div id="z-plane-photo" style="position: absolute; top: 60px; left: 80px; width: 760px; height: 480px; border: 2px solid #5CE1E6; transform: translateZ(-100px); box-shadow: 0 20px 50px rgba(0,0,0,0.8); overflow: hidden;">\n                {img_tag}\n                <div style="position: absolute; bottom: 0; left: 0; width: 100%; padding: 12px 20px; background: rgba(9, 10, 13, 0.85); color: #F7F6F2; font-size: 16px;">\n                  {config.chrome.archival_caption}\n                </div>\n              </div>\n\n              <!-- Plane Z=0 (HUD Reticle Frame) -->\n              <div id="z-plane-hud" style="position: absolute; top: 20px; left: 40px; width: 840px; height: 560px; border: 2px solid #D4FF00; transform: translateZ(0px); pointer-events: none; padding: 20px; display: flex; flex-direction: column; justify-content: space-between;">\n                <div style="display: flex; justify-content: space-between; color: #D4FF00; font-size: 18px; font-weight: 600;">\n                  <span>[ {config.chrome.target_lock_label} ]</span>\n                  <span>{config.chrome.confidence_label} {config.chrome.confidence_value}</span>\n                </div>\n                <div style="display: flex; justify-content: space-between; color: #A3ADC2; font-size: 16px;">\n                  <span>COORDINATES: {config.chrome.coordinates_value}</span>\n                  <span>{config.chrome.status_label}: {config.chrome.status_value}</span>\n                </div>\n              </div>\n\n              <!-- Plane Z=+100 (Monumental Typography Slab) -->\n              <div id="z-plane-title" style="position: absolute; bottom: 40px; left: -60px; width: 880px; transform: translateZ(100px); pointer-events: none;">\n                <div style="font-family: 'Big Shoulders Display', sans-serif; font-size: 104px; font-weight: 900; line-height: 0.9; color: #F7F6F2; text-shadow: 0 10px 30px rgba(0,0,0,0.9); text-transform: uppercase;">\n                  {config.title}\n                </div>\n                <div style="font-family: 'Big Shoulders Display', sans-serif; font-size: 80px; font-weight: 300; line-height: 0.95; color: #D4FF00; text-transform: uppercase;">\n                  {config.subtitle}\n                </div>\n              </div>\n            </div>\n          </div>\n\n          <!-- Bottom HUD -->\n          <div class="hud-bar-dark" id="zspace-hud-bot">\n            <span class="hud-muted-dark">CAMERA RIG: 3-AXIS GIMBAL // PRESERVE-3D DEPTH STACK</span>\n            <span class="hud-accent-volt">EULER ROTATION: X: 18° -> -12° // Y: -24° -> 22°</span>\n          </div>\n        </div>\n        """
        anim = f'\n        tl.from("#zspace-hud-top", {{ y: -40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.1);\n        tl.from("#zspace-hud-bot", {{ y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.15);\n        tl.set("#z-plane-bg", {{ z: -200 }}, 0);\n        tl.set("#z-plane-photo", {{ z: -100 }}, 0);\n        tl.set("#z-plane-hud", {{ z: 0 }}, 0);\n        tl.set("#z-plane-title", {{ z: 100 }}, 0);\n        tl.fromTo("#zspace-rig", \n          {{ rotationX: 18, rotationY: -24, rotationZ: -2 }}, \n          {{ rotationX: -12, rotationY: 22, rotationZ: 2, duration: {config.duration_sec}, ease: "sine.inOut" }}, \n          0.2\n        );\n        tl.from("#z-plane-photo", {{ scale: 0.85, opacity: 0, duration: 0.8, ease: "expo.out" }}, 0.3);\n        tl.from("#z-plane-title", {{ x: -80, opacity: 0, duration: 0.8, ease: "expo.out" }}, 0.5);\n        '
        return (content, anim)

    def _build_classified_dossier_archetype(
        self, config: ArgonDocumentaryConfig, img_b64: str
    ) -> tuple[str, str]:
        """Mechanical Shutter Polarity Inversion into Archival Paper (#F4F1EA) & Carbon Ink."""
        img_tag = ""
        if img_b64:
            img_tag = f'<img src="{img_b64}" style="width: 260px; height: 320px; object-fit: cover; border: 4px solid #0B0C10; box-shadow: 4px 6px 16px rgba(0,0,0,0.25);">'
        else:
            img_tag = '<div style="width: 260px; height: 320px; background: #C8C2B4; border: 4px solid #0B0C10; display: flex; align-items: center; justify-content: center; font-size: 18px; color: #0B0C10; font-weight: 600;">EVIDENCE PHOTO</div>'
        content = f"""\n        <div style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: #F4F1EA; z-index: 1;"></div>\n        <!-- Archival grid -->\n        <div style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; background-image: linear-gradient(to right, rgba(11, 12, 16, 0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(11, 12, 16, 0.08) 1px, transparent 1px); background-size: 80px 80px; z-index: 1; pointer-events: none;"></div>\n\n        <div style="position: relative; z-index: 2; display: flex; flex-direction: column; justify-content: space-between; width: 100%; height: 100%; padding: 56px 88px;">\n          <!-- Light HUD Header -->\n          <div style="display: flex; justify-content: space-between; align-items: center; height: 54px; padding: 0 24px; background: #E6E1D6; border: 2px solid #0B0C10; color: #0B0C10; font-family: 'IBM Plex Mono', monospace; font-size: 18px; font-weight: 600;" id="dossier-hud-top">\n            <div><span>{config.chrome.archive_header}</span></div>\n            <div style="color: #B01204; font-weight: 600;"><span>DOSSIER: {config.telemetry_code}</span></div>\n          </div>\n\n          <!-- Dossier Body Content -->\n          <div style="display: flex; flex-direction: row; gap: 64px; flex: 1; margin: 36px 0; align-items: center;">\n            <!-- Attached Archival Photo with Brass Clip -->\n            <div style="position: relative;" id="dossier-photo-card">\n              <div style="position: absolute; top: -16px; left: 40px; width: 20px; height: 44px; border: 3px solid #786C56; border-radius: 10px; z-index: 3;"></div>\n              {img_tag}\n              <div style="position: absolute; bottom: -30px; left: 0; font-size: 14px; font-weight: 600; color: #3E4350;">{config.chrome.evidence_item_code}</div>\n            </div>\n\n            <!-- Dossier Paper File -->\n            <div style="flex: 1; display: flex; flex-direction: column; justify-content: space-between; height: 100%;" id="dossier-text-block">\n              <div>\n                <div style="display: inline-block; padding: 6px 14px; background: #0B0C10; color: #F4F1EA; font-weight: 600; font-size: 16px; margin-bottom: 14px;">CASE FILE: INCIDENTE 17-B</div>\n                <div id="dossier-title" style="font-family: 'Big Shoulders Display', sans-serif; font-size: 112px; font-weight: 900; line-height: 0.92; color: #0B0C10; text-transform: uppercase;">\n                  {config.title}\n                </div>\n                <div id="dossier-subtitle" style="font-family: 'Big Shoulders Display', sans-serif; font-size: 88px; font-weight: 300; line-height: 0.95; color: #B01204; text-transform: uppercase;">\n                  {config.subtitle}\n                </div>\n                <div style="font-size: 21px; color: #2C303B; line-height: 1.5; margin-top: 18px; max-width: 820px;">\n                  {config.narrative_thesis}\n                  <span style="font-family: 'Instrument Serif', serif; font-style: italic; color: #0B0C10;"> Five red warning lights illuminated the command bunker simultaneously.</span>\n                </div>\n              </div>\n\n              <!-- Rubber Stamp Box -->\n              <div id="dossier-stamp" style="align-self: flex-start; border: 4px solid #B01204; padding: 12px 28px; transform: rotate(-4deg); color: #B01204; font-family: 'Big Shoulders Display', sans-serif; font-weight: 900; font-size: 48px; letter-spacing: 0.08em; text-transform: uppercase;">\n                {config.chrome.classification_stamp}\n              </div>\n            </div>\n          </div>\n\n          <!-- Light HUD Footer -->\n          <div style="display: flex; justify-content: space-between; align-items: center; height: 54px; padding: 0 24px; background: #E6E1D6; border: 2px solid #0B0C10; color: #0B0C10; font-family: 'IBM Plex Mono', monospace; font-size: 18px; font-weight: 600;" id="dossier-hud-bot">\n            <span>SURFACE: ARCHIVAL PAPER (#F4F1EA) · INK: CARBON (#0B0C10)</span>\n            <span style="color: #0033B8;">POLARITY: INVERTED MECHANICAL SHUTTER</span>\n          </div>\n        </div>\n\n        <!-- Mechanical Shutter Transition Blades -->\n        <div id="shutter-top" style="position: absolute; top: 0; left: 0; width: 1920px; height: 540px; background: #0B0C10; z-index: 30; border-bottom: 4px solid #B01204; display: flex; align-items: center; justify-content: center;">\n          <span style="font-family: 'Big Shoulders Display', sans-serif; font-size: 72px; font-weight: 900; color: #F7F6F2; letter-spacing: 0.08em;">POLARITY INVERSION // 04</span>\n        </div>\n        <div id="shutter-bot" style="position: absolute; top: 540px; left: 0; width: 1920px; height: 540px; background: #0B0C10; z-index: 30; border-top: 4px solid #D4FF00; display: flex; align-items: center; justify-content: center;">\n          <span style="font-family: 'IBM Plex Mono', monospace; font-size: 24px; font-weight: 600; color: #D4FF00;">OBSIDIAN #090A0D -> PAPER #F4F1EA</span>\n        </div>\n        """
        anim = '\n        tl.fromTo("#shutter-top", { y: 0 }, { y: -540, duration: 0.6, ease: "power3.inOut" }, 0.1);\n        tl.fromTo("#shutter-bot", { y: 0 }, { y: 540, duration: 0.6, ease: "power3.inOut" }, 0.1);\n        tl.from("#dossier-hud-top", { y: -30, opacity: 0, duration: 0.5, ease: "power3.out" }, 0.4);\n        tl.from("#dossier-hud-bot", { y: 30, opacity: 0, duration: 0.5, ease: "power3.out" }, 0.45);\n        tl.from("#dossier-photo-card", { x: -60, opacity: 0, duration: 0.7, ease: "expo.out" }, 0.5);\n        tl.from("#dossier-title", { y: 40, opacity: 0, duration: 0.6, ease: "expo.out" }, 0.55);\n        tl.from("#dossier-subtitle", { y: 40, opacity: 0, duration: 0.6, ease: "expo.out" }, 0.65);\n        tl.from("#dossier-stamp", { scale: 1.8, opacity: 0, duration: 0.5, ease: "back.out(2)" }, 0.9);\n        '
        return (content, anim)

    def _build_netflix_osint_archetype(
        self, config: ArgonDocumentaryConfig, img_b64: str
    ) -> tuple[str, str]:
        """High-Tech Netflix OSINT Desktop with Tactical Map & CRT Scanlines."""
        metrics_html = "".join(
            (
                f'<div class="osint-kpi"><span style="color:#5CE1E6;">{k}</span><span style="font-size:28px; font-weight:900; color:#F7F6F2;">{v}</span></div>'
                for k, v in config.metrics.items()
            )
        )
        if not metrics_html:
            metrics_html = '\n            <div class="osint-kpi"><span style="color:#5CE1E6;">{config.chrome.osint_kpi_orbit_label}</span><span style="font-size:28px; font-weight:900; color:#F7F6F2;">{config.chrome.osint_kpi_orbit_value}</span></div>\n            <div class="osint-kpi"><span style="color:#5CE1E6;">{config.chrome.osint_kpi_sat_label}</span><span style="font-size:28px; font-weight:900; color:#F7F6F2;">{config.chrome.osint_kpi_sat_value}</span></div>\n            '
        content = f"""\n        <div class="bg-grid-dark"></div>\n        <!-- CRT scanline overlay -->\n        <div style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.25) 50%); background-size: 100% 4px; z-index: 10; pointer-events: none;"></div>\n\n        <div style="position: relative; z-index: 2; display: flex; flex-direction: column; justify-content: space-between; width: 100%; height: 100%; padding: 56px 88px;">\n          <!-- Top OSINT bar -->\n          <div class="hud-bar-dark" id="osint-hud-top">\n            <div><span class="hud-accent-volt">OSINT INVESTIGATIVE WORKSPACE</span> · <span class="hud-muted-dark">GEO-SPATIAL RECONSTRUCTION</span></div>\n            <div><span class="hud-accent-vermilion">FEED: {config.telemetry_code}</span></div>\n          </div>\n\n          <!-- OSINT Multi-Window Desktop -->\n          <div style="display: flex; flex-direction: row; gap: 36px; flex: 1; margin: 30px 0;">\n            <!-- Left Narrative & Map Card -->\n            <div style="width: 720px; display: flex; flex-direction: column; justify-content: space-between;">\n              <div style="display: flex; flex-direction: column; gap: 6px;">\n                <div style="display: inline-flex; align-self: flex-start; padding: 6px 14px; background: #131722; border-left: 4px solid #5CE1E6; color: #5CE1E6; font-size: 16px; font-weight: 600;">FORENSIC RECONSTRUCTION</div>\n                <div id="osint-title" style="font-family: 'Big Shoulders Display', sans-serif; font-size: 96px; font-weight: 900; line-height: 0.92; color: #F7F6F2; text-transform: uppercase;">{config.title}</div>\n                <div id="osint-subtitle" style="font-family: 'Big Shoulders Display', sans-serif; font-size: 80px; font-weight: 300; line-height: 0.95; color: #5CE1E6; text-transform: uppercase;">{config.subtitle}</div>\n                <div style="font-size: 19px; color: #A3ADC2; line-height: 1.5; margin-top: 12px;">\n                  {config.narrative_thesis}\n                  <span style="font-family: 'Instrument Serif', serif; font-style: italic; color: #F7F6F2;"> Satellite optics aligned with rare high-altitude cloud glint.</span>\n                </div>\n              </div>\n\n              <!-- Satellite Telemetry Matrix -->\n              <div style="display: flex; flex-direction: row; gap: 16px; background: #131722; border: 1px solid #2A3246; padding: 18px 24px;" id="osint-matrix">\n                {metrics_html}\n              </div>\n            </div>\n\n            <!-- Right Terminal / Radar Canvas Card -->\n            <div style="flex: 1; background: #131722; border: 1px solid #2A3246; position: relative; overflow: hidden; padding: 24px;" id="osint-screen">\n              <div style="display: flex; justify-content: space-between; border-bottom: 1px solid #2A3246; padding-bottom: 12px; margin-bottom: 16px; font-size: 16px; color: #5CE1E6;">\n                <span>WINDOW: {config.chrome.osint_window_title}</span>\n                <span>STATUS: RETRIEVED</span>\n              </div>\n              <svg viewBox="0 0 760 480" style="width: 100%; height: 420px; display: block;">\n                <rect x="0" y="0" width="760" height="480" fill="#0D111B"/>\n                <!-- Global map wireframe grid -->\n                <path d="M 40 120 Q 200 60, 380 140 T 720 100" fill="none" stroke="#2A3246" stroke-width="2"/>\n                <path d="M 40 240 Q 220 180, 420 260 T 720 220" fill="none" stroke="#2A3246" stroke-width="2"/>\n                <path d="M 40 360 Q 240 300, 440 380 T 720 340" fill="none" stroke="#2A3246" stroke-width="2"/>\n                <!-- Satellite Orbit Path -->\n                <path id="osint-orbit" d="M 60 420 C 180 320, 320 160, 500 120 C 620 90, 680 80, 720 70" fill="none" stroke="#5CE1E6" stroke-width="4" stroke-linecap="round"/>\n                <!-- GPS Pointers -->\n                <circle cx="500" cy="120" r="10" fill="#FF4D38"/>\n                <circle cx="500" cy="120" r="24" fill="none" stroke="#FF4D38" stroke-width="2" stroke-dasharray="6 4"/>\n                <text x="524" y="126" fill="#F7F6F2" font-family="IBM Plex Mono" font-size="16" font-weight="600">{config.chrome.osint_map_marker}</text>\n              </svg>\n            </div>\n          </div>\n\n          <!-- Bottom OSINT bar -->\n          <div class="hud-bar-dark" id="osint-hud-bot">\n            <span class="hud-muted-dark">{config.chrome.osint_source}</span>\n            <span class="hud-accent-volt">FRAME LOCK: 30 FPS BROADCAST</span>\n          </div>\n        </div>\n        """
        style_extra = "\n        .osint-kpi { flex: 1; display: flex; flex-direction: column; gap: 4px; }\n        "
        content = f"<style>{style_extra}</style>" + content
        anim = '\n        tl.from("#osint-hud-top", { y: -40, opacity: 0, duration: 0.5, ease: "power3.out" }, 0.1);\n        tl.from("#osint-hud-bot", { y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }, 0.15);\n        tl.from("#osint-title", { x: -50, opacity: 0, duration: 0.6, ease: "expo.out" }, 0.25);\n        tl.from("#osint-subtitle", { x: -50, opacity: 0, duration: 0.6, ease: "expo.out" }, 0.35);\n        tl.from("#osint-screen", { scale: 0.95, opacity: 0, duration: 0.7, ease: "power2.out" }, 0.3);\n        tl.from("#osint-orbit", { strokeDashoffset: 1000, duration: 2.2, ease: "power2.inOut" }, 0.6);\n        '
        return (content, anim)

    def render_scene_video(
        self,
        config: ArgonDocumentaryConfig,
        output_path: Path | None = None,
        preview_only: bool = False,
        on_frame: FrameProgressCallback | None = None,
    ) -> ArgonRenderResult:
        """Render the Argon scene composition using Playwright Headless Chromium and FFmpeg."""
        from playwright.sync_api import sync_playwright

        out_name = f"argon_scene_{config.scene_id}_{config.archetype.value}"
        if output_path:
            target_mp4 = Path(output_path)
        else:
            target_mp4 = self.output_dir / f"{out_name}.mp4"
        target_html = target_mp4.with_suffix(".html")
        target_png = target_mp4.with_suffix(".png")
        html_content = self.build_html(config)
        target_html.write_text(html_content, encoding="utf-8")
        total_frames = int(config.duration_sec * config.fps)
        ffmpeg_bin = get_ffmpeg_binary() or "ffmpeg"
        logger.info(
            f"🎬 Rendering Argon Scene {config.scene_id} [{config.archetype.value}]: {config.duration_sec}s @ {config.fps}fps ({total_frames} frames)..."
        )
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(
                viewport={"width": config.width, "height": config.height}
            )
            page.set_content(html_content, wait_until="domcontentloaded")
            gsap_path = VENDOR_DIR / "gsap.min.js"
            if gsap_path.is_file():
                page.add_script_tag(path=str(gsap_path))
            page.evaluate("document.fonts.ready")
            page.evaluate(
                "if (window.__timelines && window.__timelines.main) { window.__timelines.main.pause(); }"
            )
            if preview_only:
                mid_t = min(1.5, config.duration_sec / 2.0)
                page.evaluate(
                    f"if (window.__timelines && window.__timelines.main) {{ window.__timelines.main.seek({mid_t}); }}"
                )
                png_bytes = page.screenshot(type="png")
                target_png.write_bytes(png_bytes)
                browser.close()
                ffmpeg_cmd = [
                    ffmpeg_bin,
                    "-y",
                    "-loop",
                    "1",
                    "-i",
                    str(target_png),
                    "-t",
                    str(config.duration_sec),
                    "-r",
                    str(config.fps),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-pix_fmt",
                    "yuv420p",
                    str(target_mp4),
                ]
                res = subprocess.run(
                    ffmpeg_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                if res.returncode != 0:
                    raise RuntimeError(
                        f"Argon preview render failed (ffmpeg exit {res.returncode}): {target_mp4}"
                    )
                return ArgonRenderResult(
                    video_path=target_mp4,
                    html_path=target_html,
                    preview_image_path=target_png,
                    duration_sec=config.duration_sec,
                    fps=config.fps,
                    width=config.width,
                    height=config.height,
                    rendered_frames=1,
                    engine="playwright_argon_hyperframes_preview",
                )
            ffmpeg_cmd = [
                ffmpeg_bin,
                "-y",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-r",
                str(config.fps),
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                str(target_mp4),
            ]
            proc = subprocess.Popen(
                ffmpeg_cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            assert proc.stdin is not None
            for frame_idx in range(total_frames):
                t_sec = frame_idx / float(config.fps)
                page.evaluate(
                    f"if (window.__timelines && window.__timelines.main) {{ window.__timelines.main.seek({t_sec}); }}"
                )
                frame_png = page.screenshot(type="png")
                try:
                    proc.stdin.write(frame_png)
                except (BrokenPipeError, OSError):
                    break
                if on_frame is not None:
                    on_frame(frame_idx + 1, total_frames)
            if proc.stdin:
                proc.stdin.close()
            proc.wait()
            target_png.write_bytes(page.screenshot(type="png"))
            browser.close()
        logger.info(
            f"✅ Rendered Argon Scene MP4: {target_mp4} ({target_mp4.stat().st_size / 1024 / 1024:.2f} MB)"
        )
        return ArgonRenderResult(
            video_path=target_mp4,
            html_path=target_html,
            preview_image_path=target_png,
            duration_sec=config.duration_sec,
            fps=config.fps,
            width=config.width,
            height=config.height,
            rendered_frames=total_frames,
            engine="playwright_argon_hyperframes",
        )

    def render_scene_clip(
        self,
        config: ArgonDocumentaryConfig,
        output_path: Path | None = None,
        on_frame: FrameProgressCallback | None = None,
    ) -> Path:
        """Helper to render scene and mirror directly to data/broll/ for montage assembly."""
        res = self.render_scene_video(
            config=config,
            output_path=output_path,
            preview_only=False,
            on_frame=on_frame,
        )
        mirror_path = self.broll_dir / f"scene_{config.scene_id}.mp4"
        try:
            import shutil

            shutil.copy2(res.video_path, mirror_path)
            logger.info(
                f"🔄 Mirrored Argon motion scene {config.scene_id} to {mirror_path}"
            )
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Could not mirror to broll: {e}")
        return res.video_path
