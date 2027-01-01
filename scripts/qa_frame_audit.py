#!/usr/bin/env python3
"""Lightweight media QA gate for DarkFactory rendered episodes.

Checks:
- container/codec/duration via ffprobe/ffmpeg
- audio loudness (EBU R128 integrated loudness + true peak when available)
- freeze detection (ffmpeg freezedetect)
- black-frame detection
- optional UTF-8/mojibake scan of text/manifest files

This is intentionally dependency-light and works on Windows with the imageio-ffmpeg binary.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.video.ffmpeg_processor import get_ffmpeg_binary, probe_video

MOJIBAKE_RE = re.compile(r"[\uFFFD]|[A-Za-zÀ-ÿ]\?+[A-Za-zÀ-ÿ]")


def run(cmd: list[str]) -> tuple[int, str]:
    p = subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return p.returncode, (p.stderr or "") + (p.stdout or "")


def ffmpeg_path() -> str:
    return get_ffmpeg_binary() or "ffmpeg"


def audit_media(
    path: Path, strict: bool, target_lufs: float, max_tail_silence: float
) -> dict:
    result: dict = {"file": str(path), "checks": [], "ok": True}
    if not path.exists():
        result["ok"] = False
        result["checks"].append(
            {"id": "exists", "status": "FAIL", "detail": "file not found"}
        )
        return result

    meta = probe_video(str(path))
    result["meta"] = {
        "width": meta.width,
        "height": meta.height,
        "duration": meta.duration_seconds,
        "fps": meta.fps,
        "video_codec": meta.video_codec,
        "audio_codec": meta.audio_codec,
        "has_audio": meta.has_audio,
    }
    result["checks"].append(
        {
            "id": "probe",
            "status": "PASS",
            "detail": f"{meta.width}x{meta.height} {meta.duration_seconds:.2f}s {meta.video_codec}/{meta.audio_codec}",
        }
    )

    ff = ffmpeg_path()
    # Freeze detect: noise tolerance -60dB, duration 1.5s
    _rc, out = run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(path),
            "-vf",
            "freezedetect=n=-60dB:d=1.5",
            "-f",
            "null",
            "-",
        ]
    )
    freezes = re.findall(r"freeze_start=([0-9.]+).*?freeze_duration=([0-9.]+)", out)
    if freezes:
        result["checks"].append(
            {
                "id": "freezedetect",
                "status": "FAIL" if strict else "WARN",
                "detail": f"{len(freezes)} freeze(s): {freezes[:5]}",
            }
        )
        if strict:
            result["ok"] = False
    else:
        result["checks"].append(
            {
                "id": "freezedetect",
                "status": "PASS",
                "detail": "no >=1.5s frozen segments",
            }
        )

    # Black frames
    _rc, out = run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(path),
            "-vf",
            "blackdetect=d=0.8:pix_th=0.10",
            "-an",
            "-f",
            "null",
            "-",
        ]
    )
    blacks = re.findall(r"black_start:([0-9.]+).*?black_duration:([0-9.]+)", out)
    if blacks:
        result["checks"].append(
            {
                "id": "blackdetect",
                "status": "WARN",
                "detail": f"{len(blacks)} black segment(s): {blacks[:5]}",
            }
        )
    else:
        result["checks"].append({"id": "blackdetect", "status": "PASS"})

    # Loudness
    _rc, out = run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            "loudnorm=I=-14:TP=-1.0:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ]
    )
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", out, flags=re.DOTALL)
    if m:
        try:
            loud = json.loads(m.group(0))
            input_i = float(loud.get("input_i", "-99"))
            input_tp = float(loud.get("input_tp", "-99"))
            ok_i = abs(input_i - target_lufs) <= 2.0
            ok_tp = input_tp <= -0.5
            status = "PASS" if ok_i and ok_tp else ("FAIL" if strict else "WARN")
            result["checks"].append(
                {
                    "id": "loudness",
                    "status": status,
                    "detail": f"I={input_i:.2f} LUFS, TP={input_tp:.2f} dBTP",
                }
            )
            if strict and not (ok_i and ok_tp):
                result["ok"] = False
        except (ValueError, json.JSONDecodeError, TypeError) as e:
            result["checks"].append(
                {"id": "loudness", "status": "WARN", "detail": f"parse failed: {e}"}
            )
    else:
        result["checks"].append(
            {
                "id": "loudness",
                "status": "WARN",
                "detail": "loudnorm summary unavailable",
            }
        )

    # Tail silence via silencedetect
    _rc, out = run(
        [
            ff,
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            "silencedetect=noise=-45dB:d=0.4",
            "-f",
            "null",
            "-",
        ]
    )
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", out)]
    tail_silence = 0.0
    if starts and (not ends or starts[-1] > (ends[-1] if ends else 0)):
        tail_silence = max(0.0, meta.duration_seconds - starts[-1])
    if tail_silence > max_tail_silence:
        result["checks"].append(
            {
                "id": "tail_silence",
                "status": "FAIL" if strict else "WARN",
                "detail": f"{tail_silence:.2f}s > {max_tail_silence:.2f}s",
            }
        )
        if strict:
            result["ok"] = False
    else:
        result["checks"].append(
            {"id": "tail_silence", "status": "PASS", "detail": f"{tail_silence:.2f}s"}
        )

    return result


def scan_text(paths: list[Path]) -> list[dict]:
    findings = []
    for p in paths:
        if not p.exists() or p.suffix.lower() not in {
            ".py",
            ".json",
            ".md",
            ".txt",
            ".html",
            ".tsx",
            ".ts",
        }:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), 1):
            if MOJIBAKE_RE.search(line):
                findings.append({"file": str(p), "line": i, "text": line[:180]})
    return findings


def main() -> int:
    ap = argparse.ArgumentParser(description="DarkFactory media QA gate")
    ap.add_argument("video", nargs="?", help="Video file to audit")
    ap.add_argument("--contact-sheet", help="Optional contact sheet output path")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--target-lufs", type=float, default=-14.0)
    ap.add_argument("--max-tail-silence", type=float, default=1.2)
    ap.add_argument(
        "--scan-text",
        nargs="*",
        default=[],
        help="Text files/dirs to scan for mojibake",
    )
    args = ap.parse_args()

    report: dict = {"ok": True, "media": None, "mojibake": []}
    if args.video:
        media = audit_media(
            Path(args.video), args.strict, args.target_lufs, args.max_tail_silence
        )
        report["media"] = media
        report["ok"] = report["ok"] and media["ok"]

        if args.contact_sheet:
            out = Path(args.contact_sheet)
            out.parent.mkdir(parents=True, exist_ok=True)
            run(
                [
                    ffmpeg_path(),
                    "-y",
                    "-i",
                    args.video,
                    "-vf",
                    "fps=1/2,scale=480:-1,tile=5x3",
                    "-frames:v",
                    "1",
                    str(out),
                ]
            )

    scan_paths: list[Path] = []
    for raw in args.scan_text:
        p = Path(raw)
        if p.is_dir():
            scan_paths.extend(x for x in p.rglob("*") if x.is_file())
        else:
            scan_paths.append(p)
    findings = scan_text(scan_paths)
    report["mojibake"] = findings
    if findings and args.strict:
        report["ok"] = False

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
