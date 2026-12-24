"""Centralized resolution of external executables (IMP-0020).

The OpenCode background service and plain dev shells on Windows do not carry
every tool on PATH (nodejs, GitHub CLI and ffprobe were missing, breaking the
MCP launcher via PR #41 and local test suites). Resolution order:

1. ``DARKFACTORY_<NAME>_BINARY`` environment override.
2. ``shutil.which(name)`` (PATH).
3. Tool-specific bundled fallback (ffmpeg via imageio-ffmpeg).
4. ffprobe as a sibling of the resolved ffmpeg.
5. Well-known install directories (Program Files, WinGet packages, nvm).

POSIX systems rely on PATH plus the env override; candidate dirs below are
Windows-oriented because DarkFactory's supported dev platform is Windows.
"""

from __future__ import annotations

import glob
import os
import shutil
import sys
from pathlib import Path


def _exe_candidates(name: str) -> list[str]:
    if sys.platform.startswith("win"):
        if name in {"npx", "npm"}:
            return [f"{name}.cmd", f"{name}.exe", name]
        return [f"{name}.exe", name]
    return [name]


def _candidate_dirs(name: str) -> list[Path]:
    if not sys.platform.startswith("win"):
        return []
    program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    local = Path(local_app_data) if local_app_data else None
    dirs: list[Path] = []
    if name in {"node", "npx", "npm"}:
        dirs.append(program_files / "nodejs")
        if local is not None:
            dirs.append(local / "Programs" / "nodejs")
        nvm_symlink = os.environ.get("NVM_SYMLINK", "")
        if nvm_symlink:
            dirs.append(Path(nvm_symlink))
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            nvm_root = str(Path(appdata) / "nvm" / "*")
            dirs.extend(Path(p) for p in sorted(glob.glob(nvm_root)))
    elif name == "gh":
        dirs.append(program_files / "GitHub CLI")
        if local is not None:
            dirs.append(local / "Programs" / "GitHub CLI")
    elif name in {"ffmpeg", "ffprobe"}:
        dirs.append(Path(r"C:\ffmpeg\bin"))
        dirs.append(program_files / "ffmpeg" / "bin")
        if local is not None:
            dirs.append(local / "ffmpeg" / "bin")
            winget_glob = str(
                local / "Microsoft" / "WinGet" / "Packages" / "Gyan.FFmpeg*" / "*"
            )
            dirs.extend(Path(p) for p in glob.glob(winget_glob))
    return dirs


def _find_in_dirs(name: str, dirs: list[Path]) -> str | None:
    for directory in dirs:
        for candidate in _exe_candidates(name):
            path = directory / candidate
            if path.is_file():
                return str(path)
    return None


def _resolve_ffmpeg_via_imageio() -> str | None:
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None
    if exe and os.path.isfile(exe):
        return exe
    return None


def resolve_executable(name: str) -> str | None:
    """Return the path to ``name`` via override/PATH/bundled/known dirs."""
    override = os.environ.get(f"DARKFACTORY_{name.upper()}_BINARY", "")
    if override and Path(override).is_file():
        return override
    found = shutil.which(name)
    if found:
        return found
    if name == "ffmpeg":
        bundled = _resolve_ffmpeg_via_imageio()
        if bundled:
            return bundled
    if name == "ffprobe":
        ffmpeg = resolve_executable("ffmpeg")
        if ffmpeg:
            sibling = Path(ffmpeg).parent / _exe_candidates("ffprobe")[0]
            if sibling.is_file():
                return str(sibling)
    return _find_in_dirs(name, _candidate_dirs(name))


def require_executable(name: str) -> str:
    """Return the path to ``name`` or raise with actionable guidance."""
    resolved = resolve_executable(name)
    if resolved is None:
        raise FileNotFoundError(
            f"{name} executable not found in PATH or known install locations; "
            f"install it or set DARKFACTORY_{name.upper()}_BINARY."
        )
    return resolved
