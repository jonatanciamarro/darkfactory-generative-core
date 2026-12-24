"""IMP-0020: centralized executable resolution independent of PATH.

Regression context: the OpenCode service / dev shells on this machine do not
carry nodejs (and ffprobe is absent while ffmpeg ships via imageio-ffmpeg),
which broke the MCP launcher (PR #41) and 25 local tests. Resolution must
fall back to well-known install locations and probe_video must degrade to
`ffmpeg -i` parsing when ffprobe is unavailable.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
NODE_EXE = Path(r"C:\Program Files\nodejs\node.exe")
GH_EXE = Path(r"C:\Program Files\GitHub CLI\gh.exe")


def _no_path_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make shutil.which find nothing, simulating the service PATH."""
    monkeypatch.setattr(
        "src.executable_resolver.shutil.which", lambda name, path=None: None
    )


@pytest.mark.skipif(
    sys.platform != "win32" or not NODE_EXE.is_file(),
    reason="Windows node install not present on this machine",
)
def test_resolve_node_without_path_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.executable_resolver import resolve_executable

    _no_path_lookup(monkeypatch)
    resolved = resolve_executable("node")
    assert resolved is not None
    assert Path(resolved).is_file()
    assert Path(resolved).name.lower() == "node.exe"


@pytest.mark.skipif(
    sys.platform != "win32" or not GH_EXE.is_file(),
    reason="Windows GitHub CLI install not present on this machine",
)
def test_resolve_gh_without_path_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.executable_resolver import resolve_executable

    _no_path_lookup(monkeypatch)
    resolved = resolve_executable("gh")
    assert resolved is not None
    assert Path(resolved).is_file()
    assert Path(resolved).name.lower() == "gh.exe"


def test_env_override_wins_over_path(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.executable_resolver import resolve_executable

    _no_path_lookup(monkeypatch)
    monkeypatch.setenv("DARKFACTORY_NODE_BINARY", sys.executable)
    assert resolve_executable("node") == sys.executable


def test_resolve_ffmpeg_finds_imageio_or_path() -> None:
    from src.executable_resolver import resolve_executable

    resolved = resolve_executable("ffmpeg")
    assert resolved is not None
    assert Path(resolved).is_file()


def _make_tiny_mp4(tmp_path: Path) -> Path:
    from src.video.ffmpeg_processor import get_ffmpeg_binary

    out = tmp_path / "tiny.mp4"
    proc = subprocess.run(
        [
            get_ffmpeg_binary(),
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=64x64:d=1:r=12",
            str(out),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.is_file()
    return out


@pytest.mark.skipif(
    not (PROJECT_ROOT / "venv" / "Scripts" / "python.exe").exists()
    and sys.platform != "win32",
    reason="ffmpeg via imageio-ffmpeg expected in the project venv",
)
def test_probe_video_falls_back_to_ffmpeg_when_ffprobe_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.video import ffmpeg_processor

    video = _make_tiny_mp4(tmp_path)

    def _missing_ffprobe() -> str:
        raise FileNotFoundError("FFprobe executable not found in system PATH.")

    monkeypatch.setattr(ffmpeg_processor, "get_ffprobe_binary", _missing_ffprobe)
    props = ffmpeg_processor.probe_video(video)
    assert props.width == 64
    assert props.height == 64
    assert props.duration_seconds == pytest.approx(1.0, abs=0.6)
    assert props.path == video.resolve()
    assert os.path.isfile(props.path)
