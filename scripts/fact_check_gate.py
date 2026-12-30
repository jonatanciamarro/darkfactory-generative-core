#!/usr/bin/env python3
"""Pipeline wrapper for deterministic narration fact-check gate."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.fact_check_gate import check_shotlist_facts


def _find_shotlist() -> Path | None:
    candidates = sorted((PROJECT_ROOT / "data" / "scripts").glob("*shotlist*.json"))
    return candidates[-1] if candidates else None


def main() -> int:
    target = _find_shotlist()
    if target is None:
        print(
            "[FACT-CHECK] FAIL - no shotlist JSON found in data/scripts/*shotlist*.json"
        )
        return 1
    report = check_shotlist_facts(target)
    status = "PASS" if report["passed"] else "FAIL"
    print(
        f"[FACT-CHECK] {status} - {report['issue_count']} issue(s) - {report['path']}"
    )
    for issue in report["issues"]:
        print(
            f"  - scene {issue['scene']}: {issue['message']} ({', '.join(issue['reasons'])})"
        )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
