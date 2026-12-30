"""Deterministic fact-check gate for narration/shotlists.

This gate does NOT "prove truth" automatically. It enforces traceability:
scenes containing sensitive factual claims must carry a source note.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("year/date", re.compile(r"\b(1[6-9]\d{2}|20\d{2})\b")),
    (
        "explicit_date",
        re.compile(r"\b\d{1,2}\s+de\s+[A-Za-zçãõáéíóú]+\s+de\s+\d{4}\b", re.IGNORECASE),
    ),
    (
        "clock_time",
        re.compile(r"\b\d{1,2}\s*(?:h|:)\s*\d{2}(?::\d{2})?\b", re.IGNORECASE),
    ),
    (
        "number",
        re.compile(
            r"\b\d[\d\.,]*(?:\s*(?:mil|milh(?:ão|oes)|%|pessoas|mortos|feridos|km|m|s|segundos|minutos|horas|dias|anos))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "causal_claim",
        re.compile(
            r"\b(morreu|morreram|matou|mataram|explodiu|explosão|evacuou|evacuação|causou|destruiu|vazou|contaminou|recorde|oficialmente|confirmou|detectou)\b",
            re.IGNORECASE,
        ),
    ),
]

_SOURCE_KEYS = ("fonte_evidencia", "source_note", "sources", "source", "fonte")


def _scene_text(scene: dict[str, Any]) -> str:
    parts = []
    for key in (
        "narracao_ptbr",
        "narration",
        "text",
        "texto",
        "texto_tela_ptbr",
        "title",
        "titulo_cena",
    ):
        value = scene.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value)
    return " ".join(parts)


def _has_source(scene: dict[str, Any]) -> bool:
    for key in _SOURCE_KEYS:
        value = scene.get(key)
        if isinstance(value, str) and value.strip():
            return True
        if isinstance(value, list) and any(str(v).strip() for v in value):
            return True
    return False


def _sensitive_reasons(text: str) -> list[str]:
    reasons: list[str] = []
    for name, pattern in _SENSITIVE_PATTERNS:
        if pattern.search(text):
            reasons.append(name)
    return reasons


def check_shotlist_facts(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    scenes = data.get("scenes")
    if not isinstance(scenes, list):
        raise TypeError("Shotlist JSON must contain a 'scenes' list")

    issues: list[dict[str, Any]] = []
    for idx, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            issues.append(
                {
                    "scene": idx,
                    "reasons": ["invalid_scene"],
                    "message": "Scene is not an object",
                }
            )
            continue
        scene_id = scene.get("scene", idx)
        text = _scene_text(scene)
        reasons = _sensitive_reasons(text)
        if reasons and not _has_source(scene):
            issues.append(
                {
                    "scene": scene_id,
                    "reasons": reasons,
                    "message": "Sensitive factual claim without source note",
                }
            )

    return {
        "passed": len(issues) == 0,
        "path": str(p),
        "issue_count": len(issues),
        "missing_source_scenes": [i["scene"] for i in issues],
        "issues": issues,
    }


def _find_default_shotlist() -> Path | None:
    candidates = sorted(Path("data/scripts").glob("*shotlist*.json"))
    return candidates[-1] if candidates else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic fact-check gate for shotlists"
    )
    parser.add_argument("--path", default="", help="Path to shotlist JSON (default: latest data/scripts/*shotlist*.json)")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args(argv)

    target = Path(args.path) if args.path else _find_default_shotlist()
    if target is None:
        print("[FACT-CHECK] FAIL - no shotlist JSON found (pass --path or add data/scripts/*shotlist*.json)")
        return 1

    report = check_shotlist_facts(target)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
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
