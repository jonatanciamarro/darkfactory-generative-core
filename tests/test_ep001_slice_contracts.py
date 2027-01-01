"""Contracts for the EP001 slice P1 fixes (IMP-0035)."""

from __future__ import annotations

import pytest

from src.video.editorial_qa import find_mojibake, find_overlapping_cues
from src.video.ep001_slice_contracts import (
    PREVIEW_MODE_DRAFT,
    PREVIEW_MODE_MASTER,
    build_evidence_cards,
    build_hud_spec,
    build_rbmk_chart_spec,
    build_slice_narration_lines,
    build_slice_schedule,
    shot03_html,
    shot04_html,
    trim_silence_bounds,
)


def _words(text: str) -> int:
    return len(text.split())


def test_slice_narration_is_factually_consistent_with_chart() -> None:
    lines = build_slice_narration_lines()
    text = " ".join(lines)
    assert len(lines) == 4
    # Chart shows 30 MWt then stabilises at 200 MWt: narration must say both.
    assert "trinta megawatts" in text
    assert "duzentos" in text
    assert "desabou para duzentos megawatts — e disparou" not in text
    assert "acumuladas naquelas horas" not in text


def test_slice_schedule_has_no_overlap_dead_pause_and_jcuts() -> None:
    schedule = build_slice_schedule(
        [6.5, 4.0, 5.1, 2.7], lead_sec=0.25, gap_sec=0.18, tail_sec=1.0, jcut_sec=0.30
    )

    assert find_overlapping_cues(schedule.cues) == []
    # No dead pause inside the continuous sentence across shots 2 -> 3.
    gap_between_2_and_3 = schedule.cues[2].start_sec - schedule.cues[1].end_sec
    assert gap_between_2_and_3 == pytest.approx(0.18)
    assert gap_between_2_and_3 <= 0.35
    # J-cut: picture changes AFTER the next shot's audio has already started.
    assert schedule.visual_cut_sec[2] == pytest.approx(
        schedule.cues[2].start_sec + 0.30
    )
    assert schedule.visual_cut_sec == sorted(schedule.visual_cut_sec)
    assert schedule.total_sec == pytest.approx(schedule.cues[-1].end_sec + 1.0)


def test_trim_silence_bounds_removes_head_and_tail_silence() -> None:
    # 0.50s silence, 1.00s tone, 0.75s silence at 1000 samples/sec.
    samples = [0.0] * 500 + [0.4] * 1000 + [0.0] * 750
    start, end = trim_silence_bounds(samples, sample_rate=1000, threshold=0.02)
    assert start == pytest.approx(0.50)
    assert end == pytest.approx(1.50)


def test_trim_silence_bounds_keeps_all_speech() -> None:
    start, end = trim_silence_bounds([0.3, 0.3, 0.3], sample_rate=10, threshold=0.02)
    assert start == 0.0
    assert end == pytest.approx(0.3)


def test_hud_master_has_no_debug_timecode_or_declassified_seal() -> None:
    hud = build_hud_spec(PREVIEW_MODE_MASTER, shot_id="shot03")
    assert hud.show_timecode is False
    assert hud.show_debug_badges is False
    assert "DESCLASSIFICADO" not in hud.bottom_kicker
    assert len(hud.seals) == 1
    assert "RECONSTRUÇÃO" in hud.seals[0]


def test_hud_draft_allows_timecode_and_draft_badge() -> None:
    hud = build_hud_spec(PREVIEW_MODE_DRAFT, shot_id="shot01")
    assert hud.show_timecode is True
    assert any("DRAFT" in seal for seal in hud.seals)


def test_hud_times_are_inside_safe_margins() -> None:
    hud = build_hud_spec(PREVIEW_MODE_MASTER, shot_id="shot02")
    assert hud.safe_margins_px["top"] == 36
    assert hud.safe_margins_px["left"] == 64
    assert hud.safe_margins_px["right"] == 64
    assert hud.safe_margins_px["bottom"] == 44
    assert hud.min_body_font_px >= 18


def test_rbmk_chart_spec_orders_az5_before_excursion() -> None:
    spec = build_rbmk_chart_spec()
    az5 = next(p for p in spec.points if p.marker == "AZ5")
    excursion = spec.points[-1]
    assert az5.frame_offset < excursion.frame_offset
    assert excursion.label == ">30.000 MWt*"
    assert spec.footnote_symbol == "*"
    assert spec.axis_breaks == ["32 min", "23 min", "36 s", "4 s"]
    assert spec.axis_not_proportional is True


def test_rbmk_chart_spec_uses_pt_br_axis_and_semantic_references() -> None:
    spec = build_rbmk_chart_spec()
    assert spec.y_axis_labels == ["10", "100", "1.000", "10.000", "100.000"]
    labels = {ref.value_mwt: ref.label for ref in spec.reference_lines}
    assert labels[700] == "700 MWt — mínimo permitido"
    assert labels[3200] == "3.200 MWt — nominal"
    assert spec.plot_area_fraction >= 0.85


def test_rbmk_chart_spec_shows_200_mwt_label_only_once() -> None:
    spec = build_rbmk_chart_spec()
    labelled_200 = [p for p in spec.points if p.label and "200 MWt" in p.label]
    assert len(labelled_200) == 1
    assert labelled_200[0].mwt == 200


def test_evidence_cards_are_short_factual_and_terminologically_consistent() -> None:
    cards = build_evidence_cards()
    assert len(cards) == 3
    for card in cards:
        assert _words(card.body) <= 16
    total_words = _words(
        cards[0].title
        + " "
        + cards[0].body
        + " "
        + cards[1].title
        + " "
        + cards[1].body
        + " "
        + cards[2].title
        + " "
        + cards[2].body
    )
    assert total_words <= 45
    joined = " ".join(f"{c.title} {c.body}" for c in cards)
    assert "mínimo permitido" in joined
    assert "mínimo regulamentar" not in joined
    assert "SCRAM" not in joined
    assert "naquela madrugada" in joined
    assert "acumuladas naquelas horas" not in joined


def test_shot03_html_has_az5_before_excursion_and_clean_text() -> None:
    spec = build_rbmk_chart_spec()
    html = shot03_html(spec, t_sec=4.2, duration_sec=5.6)
    assert find_mojibake(html) == []
    assert ">30.000 MWt*" in html
    assert "AZ-5 ACIONADO" in html
    assert html.index("AZ-5 ACIONADO") < html.index("excursion-line")
    assert "DESCLASSIFICADO" not in html
    assert "EIXO X CATEGÓRICO" in html


def test_shot04_html_uses_short_cards_and_no_mojibake() -> None:
    html = shot04_html(build_evidence_cards())
    assert find_mojibake(html) == []
    assert "AZ-5: desligamento de emergência" in html
    assert "naquela madrugada" in html
    assert "SCRAM" not in html
