"""CLI gate for deterministic editorial QA (UTF-8, timeline and visual semantics)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.video.editorial_qa import validate_editorial_package


def _find_default_shotlist() -> Path | None:
    candidates = sorted((PROJECT_ROOT / "data" / "scripts").glob("*shotlist*.json"))
    return candidates[-1] if candidates else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Editorial QA gate: mojibake, sound-first timeline and semantic visual rules."
    )
    parser.add_argument("--shotlist", default="", help="Path to episode shotlist JSON.")
    parser.add_argument(
        "--timeline", default="", help="Optional sound-first timeline JSON."
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON."
    )
    args = parser.parse_args(argv)

    shotlist = Path(args.shotlist) if args.shotlist else _find_default_shotlist()
    timeline = Path(args.timeline) if args.timeline else None

    if shotlist is None and timeline is None:
        print(
            "[EDITORIAL-QA] FAIL - provide --shotlist and/or --timeline",
            file=sys.stderr,
        )
        return 2

    report = validate_editorial_package(shotlist, timeline)

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report.passed else "FAIL"
        target = shotlist or timeline
        print(f"[EDITORIAL-QA] {status} - {len(report.issues)} issue(s) - {target}")
        for issue in report.issues:
            location = f" [{issue.location}]" if issue.location else ""
            print(f"  - {issue.code}{location}: {issue.message}")

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
