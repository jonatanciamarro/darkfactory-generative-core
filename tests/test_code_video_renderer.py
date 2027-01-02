"""Deterministic Playwright seek -> FFmpeg pipe renderer (IMP-0037)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.video.code_video_renderer import (
    CodeVideoRenderError,
    RenderFramePlan,
    build_ffmpeg_pipe_command,
    render_html_to_mp4,
)

GSAP = Path(__file__).resolve().parents[1] / "src" / "video" / "vendor" / "gsap.min.js"

HTML = """<!doctype html><html><head><meta charset="utf-8"></head><body>
<div id="s" style="width:1280px;height:720px"></div>
<script>
window.__SCENE_DURATION__ = 15.0;
window.__timelines = window.__timelines || {};
const tl = gsap.timeline({paused:true});
tl.to("#s",{opacity:1,duration:1});
window.__timelines["main"] = tl;
</script></body></html>"""


class FakeStdin:
    def __init__(self) -> None:
        self.bytes_written = 0
        self.closed = False

    def write(self, data: bytes) -> int:
        self.bytes_written += len(data)
        return len(data)

    def close(self) -> None:
        self.closed = True


class FakeProc:
    def __init__(self, cmd: list[str], out_path: Path, returncode: int = 0) -> None:
        self.cmd = cmd
        self.stdin = FakeStdin()
        self._out = out_path
        self._rc = returncode
        self.stderr = None

    def wait(self) -> int:
        if self._rc == 0:
            self._out.write_bytes(b"FAKE-MP4")
        return self._rc


class FakePage:
    def __init__(self, timeline_duration: float = 15.0) -> None:
        self.timeline_duration = timeline_duration
        self.seeks: list[float] = []
        self.screenshots = 0
        self.routes: list = []
        self.init_scripts: list[str] = []
        self.goto_url: str | None = None

    def route(self, pattern: str, handler) -> None:
        self.routes.append((pattern, handler))

    def add_init_script(self, script: str | None = None, path: str | None = None) -> None:
        self.init_scripts.append(script if script is not None else Path(path).read_text(encoding="utf-8"))

    def goto(self, url: str) -> None:
        self.goto_url = url

    def wait_for_function(self, js: str, timeout: int | None = None) -> None:
        return None

    def set_default_timeout(self, timeout_ms: int) -> None:
        return None

    def evaluate(self, js: str, arg: object = None) -> object:
        if "duration()" in js:
            return self.timeline_duration
        if "seek" in js:
            self.seeks.append(float(arg))  # type: ignore[arg-type]
        return None

    def screenshot(self, type: str = "png") -> bytes:
        self.screenshots += 1
        return b"\x89PNG\r\n\x1a\nfake-frame"

    def close(self) -> None:
        return None


class FakeBrowser:
    def __init__(self, page: FakePage) -> None:
        self._page = page

    def new_page(self, viewport: dict | None = None, **kwargs: object) -> FakePage:
        return self._page

    def close(self) -> None:
        return None


class FakeChromium:
    def __init__(self, page: FakePage) -> None:
        self._page = page

    def launch(self, **kwargs: object) -> FakeBrowser:
        return FakeBrowser(self._page)


class FakePlaywright:
    def __init__(self, page: FakePage) -> None:
        self.chromium = FakeChromium(page)

    def __enter__(self) -> FakePlaywright:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False


class FakeRequest:
    def __init__(self, url: str) -> None:
        self.url = url


class FakeRoute:
    def __init__(self, url: str) -> None:
        self.request = FakeRequest(url)
        self.aborted = False
        self.continued = False

    def abort(self) -> None:
        self.aborted = True

    def continue_(self) -> None:
        self.continued = True


def _render(tmp_path: Path, page: FakePage, *, returncode: int = 0, duration: float = 15.0):
    html_path = tmp_path / "scene.html"
    html_path.write_text(HTML, encoding="utf-8")
    out = tmp_path / "scene_visual.mp4"

    def popen_factory(cmd: list[str], **kwargs: object) -> FakeProc:
        return FakeProc(cmd, out, returncode=returncode)

    return render_html_to_mp4(
        html_path,
        out,
        width=1280,
        height=720,
        fps=24,
        duration_sec=duration,
        gsap_path=GSAP,
        ffmpeg_bin="ffmpeg",
        playwright_factory=lambda: FakePlaywright(page),
        popen_factory=popen_factory,
    ), out


def test_frame_plan_counts_and_times() -> None:
    plan = RenderFramePlan(width=1280, height=720, fps=24, duration_sec=15.0)
    assert plan.frame_count == 360
    assert plan.time_at(0) == 0.0
    assert plan.time_at(24) == 1.0


def test_ffmpeg_pipe_command_shape() -> None:
    cmd = build_ffmpeg_pipe_command("ffmpeg", Path("out.mp4"), fps=24, width=1280, height=720)
    assert cmd[0] == "ffmpeg"
    assert "-f" in cmd and "image2pipe" in cmd
    assert "-framerate" in cmd and "24" in cmd
    assert "libx264" in cmd
    assert str(Path("out.mp4")) == cmd[-1]


def test_render_happy_path_seeks_every_frame(tmp_path: Path) -> None:
    page = FakePage(15.0)
    result, out = _render(tmp_path, page)
    assert out.exists()
    assert result.frame_count == 360
    assert result.width == 1280 and result.height == 720 and result.fps == 24
    assert len(page.seeks) == 360
    assert page.seeks[0] == 0.0
    assert page.seeks[-1] == pytest.approx(15.0 - 1 / 24, abs=1e-6)
    assert page.screenshots == 360
    assert page.init_scripts and "gsap" in page.init_scripts[0]
    assert page.goto_url and page.goto_url.startswith("file:")


def test_route_blocks_external_allows_local(tmp_path: Path) -> None:
    page = FakePage(15.0)
    _render(tmp_path, page)
    assert page.routes
    handler = page.routes[0][1]
    external = FakeRoute("https://cdn.example/x.js")
    handler(external)
    assert external.aborted and not external.continued
    local = FakeRoute("file:///C:/scene.html")
    handler(local)
    assert local.continued and not local.aborted


def test_render_rejects_timeline_duration_mismatch(tmp_path: Path) -> None:
    page = FakePage(9.0)
    with pytest.raises(CodeVideoRenderError):
        _render(tmp_path, page, duration=15.0)


def test_render_ffmpeg_failure_raises_and_cleans(tmp_path: Path) -> None:
    page = FakePage(15.0)
    with pytest.raises(CodeVideoRenderError):
        _render(tmp_path, page, returncode=1)
    # O arquivo fake só é criado no rc=0; garante que não sobrou saída parcial.
    assert not (tmp_path / "scene_visual.mp4").exists()
