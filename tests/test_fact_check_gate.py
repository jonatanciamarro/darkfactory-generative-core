"""Contracts for deterministic fact-check gate (always-on before render/publish)."""

from __future__ import annotations

import json
from pathlib import Path

from src.fact_check_gate import check_shotlist_facts, main


def _write_shotlist(path: Path, scenes: list[dict]) -> Path:
    path.write_text(
        json.dumps(
            {"episode_id": "EPX", "title": "t", "scenes": scenes}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    return path


def test_fails_when_sensitive_claim_has_no_source(tmp_path: Path) -> None:
    p = _write_shotlist(
        tmp_path / "s.json",
        [
            {
                "scene": 1,
                "narracao_ptbr": "Em 26 de abril de 1986, o reator explodiu.",
                "fonte_evidencia": "",
            }
        ],
    )
    report = check_shotlist_facts(p)
    assert report["passed"] is False
    assert report["missing_source_scenes"] == [1]
    assert report["issues"][0]["scene"] == 1


def test_passes_when_sensitive_claim_has_source(tmp_path: Path) -> None:
    p = _write_shotlist(
        tmp_path / "s.json",
        [
            {
                "scene": 1,
                "narracao_ptbr": "Em 26 de abril de 1986, o reator explodiu.",
                "fonte_evidencia": "IAEA INSAG-7 / cronologia oficial",
            }
        ],
    )
    report = check_shotlist_facts(p)
    assert report["passed"] is True
    assert report["missing_source_scenes"] == []


def test_ignores_non_sensitive_scene_without_source(tmp_path: Path) -> None:
    p = _write_shotlist(
        tmp_path / "s.json",
        [
            {
                "scene": 1,
                "narracao_ptbr": "Esta é uma abertura atmosférica.",
                "fonte_evidencia": "",
            }
        ],
    )
    report = check_shotlist_facts(p)
    assert report["passed"] is True


def test_cli_returns_nonzero_on_failure(tmp_path: Path) -> None:
    p = _write_shotlist(
        tmp_path / "s.json",
        [
            {
                "scene": 2,
                "narracao_ptbr": "Morreram milhares em 1986.",
                "fonte_evidencia": "",
            }
        ],
    )
    rc = main(["--path", str(p)])
    assert rc == 1
