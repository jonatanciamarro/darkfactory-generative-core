"""Contracts for editorial QA gates (sound-first clock, UTF-8/mojibake, semantic visuals)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from src.video.editorial_qa import (
    EditorialQAReport,
    build_sequential_cue_schedule,
    cue_timeline_from_dict,
    find_mojibake,
    find_overlapping_cues,
    validate_editorial_package,
    validate_shotlist_editorial,
)


def _shotlist(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "shotlist.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_find_mojibake_detects_lossy_ascii_question_marks() -> None:
    assert find_mojibake("RECONSTRU??O EDITORIAL")
    assert find_mojibake("POT?NCIA T?RMICA")
    assert find_mojibake("texto com\ufffd replacement")
    assert not find_mojibake("Texto limpo em português — com acentos.")


def test_mojibake_scan_skips_url_query_strings() -> None:
    payload = {
        "source": "https://example.com/page?video=123&lang=pt",
        "note": "RECONSTRU??O",
    }
    report = validate_shotlist_editorial(payload)
    assert any(
        i.code == "MOJIBAKE" and "note" in (i.location or "") for i in report.issues
    )
    assert not any("https://example.com" in (i.message or "") for i in report.issues)


def test_sequential_schedule_has_no_overlap_and_uses_real_gaps() -> None:
    cues, total = build_sequential_cue_schedule(
        [2.0, 3.0], lead_sec=0.25, gap_sec=0.2, tail_sec=1.0
    )

    assert [c.cue_id for c in cues] == ["cue_01", "cue_02"]
    assert cues[0].start_sec == pytest.approx(0.25)
    assert cues[0].end_sec == pytest.approx(2.25)
    assert cues[1].start_sec == pytest.approx(2.45)
    assert cues[1].end_sec == pytest.approx(5.45)
    assert total == pytest.approx(6.45)
    assert find_overlapping_cues(cues) == []


def test_overlap_detector_flags_intersecting_cues() -> None:
    cues, _ = build_sequential_cue_schedule([1.0, 1.0])
    # Force an overlap as if two audio clips were placed at fixed 4s blocks.
    cues[1].start_sec = 0.8
    overlaps = find_overlapping_cues(cues)
    assert len(overlaps) == 1
    assert overlaps[0][0].cue_id == "cue_01"
    assert overlaps[0][1].cue_id == "cue_02"


def test_timeline_loader_accepts_soundfirst_lines_shape() -> None:
    data = {
        "durationSec": 9.0,
        "lines": [
            {"startSec": 0.2, "endSec": 4.1, "text": "Primeira fala."},
            {"startSec": 4.6, "endSec": 8.0, "text": "Segunda fala."},
        ],
    }
    cues = cue_timeline_from_dict(data)
    assert len(cues) == 2
    assert cues[0].start_sec == 0.2
    assert cues[1].end_sec == 8.0
    assert find_overlapping_cues(cues) == []


def test_ep001_shotlist_rejects_legacy_radar_orbital_template_tokens() -> None:
    payload = {
        "episode_id": "EP001",
        "title": "Chernobyl 1986",
        "scenes": [
            {
                "scene": 1,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "narracao_ptbr": "O reator quatro saiu do controle.",
                "direcao_visual": "Animação com radar sonar e arco orbital.",
                "fonte_evidencia": "IAEA INSAG-7",
            }
        ],
    }
    report = validate_shotlist_editorial(payload)
    assert report.passed is False
    codes = {i.code for i in report.issues}
    assert "FORBIDDEN_VISUAL_TOKEN" in codes
    assert any("radar" in i.message.lower() for i in report.issues)


def test_ep001_shotlist_requires_narration_and_positive_duration() -> None:
    payload = {
        "episode_id": "EP001",
        "title": "Chernobyl",
        "scenes": [
            {"scene": 1, "duracao_sec": 0, "narracao_ptbr": "   "},
        ],
    }
    report = validate_shotlist_editorial(payload)
    assert report.passed is False
    assert {i.code for i in report.issues} == {"EMPTY_NARRATION", "INVALID_DURATION"}


def test_valid_ep001_shotlist_passes_editorial_contracts() -> None:
    payload = {
        "episode_id": "EP001",
        "title": "Chernobyl 1986",
        "scenes": [
            {
                "scene": 1,
                "duracao_sec": 15,
                "narracao_ptbr": "Na madrugada de 26 de abril de 1986, o teste saiu do controle.",
                "direcao_visual": "Planta técnica do reator e painel de controle.",
                "fonte_evidencia": "IAEA INSAG-7",
            }
        ],
    }
    report = validate_shotlist_editorial(payload)
    assert isinstance(report, EditorialQAReport)
    assert report.passed is True
    assert report.issues == []


def test_validate_editorial_package_loads_shotlist_and_timeline(tmp_path: Path) -> None:
    shotlist = _shotlist(
        tmp_path,
        {
            "episode_id": "EP001",
            "title": "Chernobyl",
            "scenes": [
                {"scene": 1, "duracao_sec": 15, "narracao_ptbr": "Texto válido."}
            ],
        },
    )
    timeline = tmp_path / "timeline.json"
    timeline.write_text(
        json.dumps(
            {
                "lines": [
                    {"startSec": 0.0, "endSec": 2.0, "text": "A"},
                    {"startSec": 2.2, "endSec": 4.0, "text": "B"},
                ]
            }
        ),
        encoding="utf-8",
    )
    report = validate_editorial_package(shotlist, timeline)
    assert report.passed is True


def test_editorial_qa_cli_returns_nonzero_for_mojibake(tmp_path: Path, capsys) -> None:
    from src import editorial_qa_gate

    shotlist = _shotlist(
        tmp_path,
        {
            "episode_id": "EP001",
            "title": "Chernobyl",
            "scenes": [
                {
                    "scene": 1,
                    "duracao_sec": 15,
                    "narracao_ptbr": "RECONSTRU??O com problema.",
                }
            ],
        },
    )
    rc = editorial_qa_gate.main(["--shotlist", str(shotlist)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "EDITORIAL-QA" in out


def test_orchestrator_wires_editorial_qa_step(monkeypatch) -> None:
    import run_pilot_pipeline

    calls: list[tuple[str, list[str]]] = []

    def _fake_run_script(
        script: str, dry_run: bool = False, extra_args: list | None = None
    ) -> bool:
        calls.append((script, list(extra_args or [])))
        return True

    monkeypatch.setattr(run_pilot_pipeline, "run_script", _fake_run_script)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_pilot_pipeline.py",
            "--step",
            "editorial-qa",
            "--shotlist",
            "data/scripts/ep001.json",
        ],
    )
    run_pilot_pipeline.main()

    assert calls == [
        ("editorial_qa_gate.py", ["--shotlist", "data/scripts/ep001.json"])
    ]
