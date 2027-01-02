"""Renderer determinístico de cenas HTML/GSAP via Playwright + FFmpeg.

A LLM gera HTML com timeline GSAP pausada no contrato
``window.__timelines["main"]``; este módulo injeta o GSAP local, carrega a
página em Chromium headless com rede bloqueada, faz ``seek(t)`` quadro a quadro
e canaliza PNGs para o FFmpeg (image2pipe -> H.264).
"""

from __future__ import annotations

import logging
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.video.code_video_contracts import CodeVideoRenderResult

logger = logging.getLogger("CodeVideoRenderer")

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GSAP_PATH = Path(__file__).parent / "vendor" / "gsap.min.js"

# Diferença tolerada entre a duração real da timeline GSAP e a planejada.
TIMELINE_DURATION_TOLERANCE_SEC = 0.25

PlaywrightFactory = Callable[[], Any]
PopenFactory = Callable[..., subprocess.Popen[bytes]]


class CodeVideoRenderError(RuntimeError):
    """Falha no render Chromium/FFmpeg da cena."""


@dataclass(frozen=True)
class RenderFramePlan:
    width: int
    height: int
    fps: int
    duration_sec: float

    @property
    def frame_count(self) -> int:
        return max(1, round(self.duration_sec * self.fps))

    def time_at(self, index: int) -> float:
        return index / float(self.fps)


def build_ffmpeg_pipe_command(
    ffmpeg_bin: str, output_mp4: Path, *, fps: int, width: int, height: int
) -> list[str]:
    """Comando FFmpeg que recebe PNGs no stdin e gera MP4 H.264."""
    return [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-framerate",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output_mp4),
    ]


_SEEK_JS = """
(t) => {
  const tl = window.__timelines && window.__timelines.main;
  if (!tl) { throw new Error('missing timeline'); }
  tl.pause();
  tl.seek(t, false);
  return true;
}
"""

_DURATION_JS = "() => { const tl = window.__timelines && window.__timelines.main; return tl ? tl.duration() : null; }"

_INIT_JS = """
window.__dfSeek = function (t) {
  const tl = window.__timelines && window.__timelines.main;
  if (!tl) { return false; }
  tl.pause();
  tl.seek(t, false);
  return true;
};
"""


def _block_external_requests(route: Any) -> None:
    url = getattr(getattr(route, "request", None), "url", "") or ""
    if url.startswith(("file:", "data:", "blob:")):
        route.continue_()
    else:
        route.abort()


def _default_playwright_factory() -> Any:
    from playwright.sync_api import sync_playwright

    return sync_playwright()


def _default_popen_factory(command: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
    return subprocess.Popen(command, **kwargs)


def render_html_to_mp4(
    html_path: Path | str,
    output_mp4: Path | str,
    *,
    width: int,
    height: int,
    fps: int,
    duration_sec: float,
    gsap_path: Path | str | None = None,
    ffmpeg_bin: str = "ffmpeg",
    playwright_factory: PlaywrightFactory | None = None,
    popen_factory: PopenFactory | None = None,
) -> CodeVideoRenderResult:
    """Renderiza um HTML de cena em MP4 silencioso (determinístico)."""
    html_path = Path(html_path)
    output_mp4 = Path(output_mp4)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    gsap_file = Path(gsap_path) if gsap_path else DEFAULT_GSAP_PATH
    if not gsap_file.is_file():
        raise CodeVideoRenderError(f"GSAP vendorizado não encontrado: {gsap_file}")

    plan = RenderFramePlan(width=width, height=height, fps=fps, duration_sec=duration_sec)
    gsap_js = gsap_file.read_text(encoding="utf-8")
    factory = playwright_factory or _default_playwright_factory
    popen = popen_factory or _default_popen_factory

    command = build_ffmpeg_pipe_command(
        ffmpeg_bin, output_mp4, fps=fps, width=width, height=height
    )
    started = time.perf_counter()

    try:
        with factory() as playwright:
            browser = playwright.chromium.launch(
                headless=True,
                args=["--disable-dev-shm-usage", "--force-color-profile=srgb"],
            )
            try:
                page = browser.new_page(
                    viewport={"width": width, "height": height},
                    device_scale_factor=1,
                )
                page.set_default_timeout(30_000)
                page.route("**/*", _block_external_requests)
                page.add_init_script(script=gsap_js)
                page.add_init_script(script=_INIT_JS)
                page.goto(html_path.resolve().as_uri())
                page.wait_for_function(
                    "() => !!(window.__timelines && window.__timelines.main)",
                    timeout=30_000,
                )
                actual_duration = page.evaluate(_DURATION_JS)
                if actual_duration is None:
                    raise CodeVideoRenderError("Timeline GSAP não expôs duration().")
                if abs(float(actual_duration) - duration_sec) > TIMELINE_DURATION_TOLERANCE_SEC:
                    raise CodeVideoRenderError(
                        f"Duração da timeline ({float(actual_duration):.2f}s) diverge do "
                        f"planejado ({duration_sec:.2f}s)."
                    )

                process = popen(
                    command,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                )
                assert process.stdin is not None
                try:
                    for index in range(plan.frame_count):
                        t_sec = plan.time_at(index)
                        page.evaluate(_SEEK_JS, t_sec)
                        frame_png = page.screenshot(type="png")
                        process.stdin.write(frame_png)
                finally:
                    process.stdin.close()

                return_code = process.wait()
                if return_code != 0:
                    stderr_tail = ""
                    if process.stderr is not None:
                        try:
                            stderr_tail = process.stderr.read().decode(
                                "utf-8", errors="replace"
                            )[-800:]
                        except Exception:  # noqa: BLE001
                            stderr_tail = ""
                    raise CodeVideoRenderError(
                        f"FFmpeg pipe retornou {return_code}: {stderr_tail}"
                    )
            finally:
                browser.close()
    except CodeVideoRenderError:
        output_mp4.unlink(missing_ok=True)
        raise
    except Exception as exc:
        output_mp4.unlink(missing_ok=True)
        raise CodeVideoRenderError(f"Falha no render da cena: {exc}") from exc

    if not output_mp4.is_file():
        raise CodeVideoRenderError("FFmpeg não gerou o MP4 de saída.")

    render_seconds = time.perf_counter() - started
    return CodeVideoRenderResult(
        visual_path=str(output_mp4),
        frame_count=plan.frame_count,
        fps=fps,
        width=width,
        height=height,
        duration_sec=duration_sec,
        render_seconds=round(render_seconds, 3),
    )
