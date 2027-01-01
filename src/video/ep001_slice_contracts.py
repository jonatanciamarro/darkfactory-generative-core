"""P1 contracts for the EP001 vertical slice (IMP-0035).

Pure, deterministic specifications shared by renderers and QA. This module does
not synthesize audio or render video; it locks the editorial decisions found in
review so a renderer cannot silently reintroduce them:

- narration copy consistent with the RBMK chart values;
- sound-first schedule with real gaps and J-cuts (no dead pause inside a
  sentence, no overlapping cues);
- silence trimming bounds for measured speech;
- HUD rules per mode (master never leaks debug timecode, reconstruction shots
  never claim classified/official material);
- RBMK chart semantics (AZ-5 trigger before the excursion, PT-BR axis, marked
  non-proportional time axis, one ``200 MWt`` label);
- short evidence-board cards with one terminology per episode.
"""

from __future__ import annotations

import html
import math
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from src.video.editorial_qa import NarrationCue

PREVIEW_MODE_DRAFT: Literal["draft"] = "draft"
PREVIEW_MODE_MASTER: Literal["master"] = "master"
PreviewMode = Literal["draft", "master"]

_SAFE_MARGINS_PX = {"top": 36, "right": 64, "bottom": 44, "left": 64}


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SliceSchedule(_Frozen):
    """Audio cues plus picture cuts derived from measured speech durations."""

    cues: list[NarrationCue]
    visual_cut_sec: list[float]
    total_sec: float


class HudSpec(_Frozen):
    """Screen-space HUD contract for one shot."""

    mode: str
    shot_id: str
    show_timecode: bool
    show_debug_badges: bool
    bottom_kicker: str
    seals: list[str]
    safe_margins_px: dict[str, int]
    min_body_font_px: int


class ChartPoint(_Frozen):
    """One categorical point on the RBMK chart."""

    t: str
    mwt: int
    label: str | None = None
    marker: str | None = None
    frame_offset: int
    estimated: bool = False


class ReferenceLine(_Frozen):
    """Semantic reference line on the RBMK chart."""

    value_mwt: int
    label: str


class RbmkChartSpec(_Frozen):
    """Deterministic spec for the log10 RBMK power chart."""

    label: str
    points: list[ChartPoint]
    reference_lines: list[ReferenceLine]
    y_axis_labels: list[str]
    axis_breaks: list[str]
    axis_not_proportional: bool
    footnote_symbol: str
    plot_area_fraction: float


class EvidenceCard(_Frozen):
    """One short evidence-board card (title + one short body sentence)."""

    eyebrow: str
    title: str
    body: str


def build_slice_narration_lines() -> list[str]:
    """PT-BR narration for the 4-shot slice, consistent with the chart values.

    The chart first falls to ~30 MWt (xenon) and stabilises around 200 MWt, so
    the narration says both numbers instead of implying a direct fall to 200.
    Lines 2-3 form one continuous sentence across the shot 02 -> 03 cut.
    """
    return [
        "Uma e vinte e três da madrugada. O reator quatro já não respondia como deveria.",
        "O que era um teste de rotina de quarenta segundos...",
        "...caiu para cerca de trinta megawatts, estabilizou em duzentos e disparou ao acionar o AZ-5.",
        "A falha não começou na explosão.",
    ]


def build_slice_schedule(
    durations_sec: list[float],
    *,
    texts: list[str] | None = None,
    lead_sec: float = 0.25,
    gap_sec: float = 0.18,
    tail_sec: float = 1.0,
    jcut_sec: float = 0.30,
) -> SliceSchedule:
    """Schedule cues from measured durations, with J-cut picture boundaries.

    Audio cues never overlap. The picture cut into shots 2-4 happens
    ``jcut_sec`` *after* that shot's narration has already started (J-cut), so
    the sentence continues across the cut without a dead pause.
    """
    if lead_sec < 0 or gap_sec < 0 or tail_sec < 0:
        raise ValueError("lead/gap/tail must be non-negative")
    if not 0.0 <= jcut_sec <= 1.0:
        raise ValueError("jcut_sec must be between 0 and 1 second")
    if not durations_sec:
        raise ValueError("at least one duration is required")
    if texts is not None and len(texts) != len(durations_sec):
        raise ValueError("texts and durations_sec must have the same length")

    cues: list[NarrationCue] = []
    cursor = float(lead_sec)
    for index, duration in enumerate(durations_sec):
        value = float(duration)
        if value <= 0:
            raise ValueError(f"duration for cue {index + 1} must be positive")
        start = cursor
        end = start + value
        cues.append(
            NarrationCue(
                cue_id=f"cue_{index + 1:02d}",
                start_sec=start,
                end_sec=end,
                text=(texts[index] if texts else ""),
            )
        )
        cursor = end + gap_sec

    visual_cuts = [0.0]
    for cue in cues[1:]:
        visual_cuts.append(cue.start_sec + jcut_sec)

    return SliceSchedule(
        cues=cues,
        visual_cut_sec=visual_cuts,
        total_sec=cues[-1].end_sec + tail_sec,
    )


def trim_silence_bounds(
    samples: Sequence[float],
    *,
    sample_rate: int,
    threshold: float = 0.02,
) -> tuple[float, float]:
    """Return ``(start_sec, end_sec)`` of the first/last above-threshold sample."""
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    first: int | None = None
    last: int | None = None
    for index, value in enumerate(samples):
        if abs(float(value)) > threshold:
            if first is None:
                first = index
            last = index
    total = len(samples) / sample_rate
    if first is None or last is None:
        return 0.0, total
    return first / sample_rate, (last + 1) / sample_rate


def build_hud_spec(mode: PreviewMode, *, shot_id: str) -> HudSpec:
    """HUD contract: one sober seal per shot; debug chrome only in draft."""
    if mode not in (PREVIEW_MODE_DRAFT, PREVIEW_MODE_MASTER):
        raise ValueError(f"unknown preview mode: {mode}")
    seals = ["CENA 1 — RECONSTRUÇÃO EDITORIAL"]
    if mode == PREVIEW_MODE_DRAFT:
        seals.append("DRAFT · PLACA VETORIAL")
    return HudSpec(
        mode=mode,
        shot_id=shot_id,
        show_timecode=mode == PREVIEW_MODE_DRAFT,
        show_debug_badges=mode == PREVIEW_MODE_DRAFT,
        bottom_kicker="EPISÓDIO 01 — CHERNOBYL, 1986",
        seals=seals,
        safe_margins_px=dict(_SAFE_MARGINS_PX),
        min_body_font_px=18,
    )


def build_rbmk_chart_spec() -> RbmkChartSpec:
    """RBMK log10 chart spec: trigger (AZ-5) precedes the excursion response."""
    return RbmkChartSpec(
        label="RECONSTRUÇÃO EDITORIAL — BASE INSAG-7",
        points=[
            ChartPoint(t="00:28", mwt=30, label="30 MWt", frame_offset=14),
            ChartPoint(t="01:00", mwt=200, label="200 MWt", frame_offset=30),
            ChartPoint(t="01:23:04", mwt=200, label=None, frame_offset=44),
            ChartPoint(
                t="01:23:40", mwt=200, label=None, marker="AZ5", frame_offset=55
            ),
            ChartPoint(
                t="01:23:44",
                mwt=30000,
                label=">30.000 MWt*",
                frame_offset=76,
                estimated=True,
            ),
        ],
        reference_lines=[
            ReferenceLine(value_mwt=700, label="700 MWt — mínimo permitido"),
            ReferenceLine(value_mwt=3200, label="3.200 MWt — nominal"),
        ],
        y_axis_labels=["10", "100", "1.000", "10.000", "100.000"],
        axis_breaks=["32 min", "23 min", "36 s", "4 s"],
        axis_not_proportional=True,
        footnote_symbol="*",
        plot_area_fraction=0.90,
    )


def build_evidence_cards() -> list[EvidenceCard]:
    """Three short cards; secondary cards carry context, not paragraphs."""
    return [
        EvidenceCard(
            eyebrow="O TESTE DE ROTINA",
            title="Fora da janela segura",
            body="O teste devia durar 40 segundos; o reator operava abaixo do mínimo permitido.",
        ),
        EvidenceCard(
            eyebrow="REGISTRO — 01:23:40",
            title="AZ-5: desligamento de emergência",
            body="O comando não produziu a resposta esperada; a potência escapou em segundos.",
        ),
        EvidenceCard(
            eyebrow="CONCLUSÃO EDITORIAL",
            title="Não começou na explosão",
            body="Nasceu de projeto, procedimento e decisões naquela madrugada.",
        ),
    ]


def _font_css() -> str:
    try:
        from src.video.argon_documentary_motion import FONTS_DIR

        faces = [
            ("IBM Plex Mono", FONTS_DIR / "ibm-plex-mono-400.woff2", "400"),
            ("IBM Plex Mono", FONTS_DIR / "ibm-plex-mono-600.woff2", "600"),
        ]
        import base64

        css = []
        for fam, path, weight in faces:
            if path.exists():
                b64 = base64.b64encode(path.read_bytes()).decode("ascii")
                css.append(
                    f"@font-face{{font-family:'{fam}';font-weight:{weight};"
                    f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
                )
        return "".join(css)
    except Exception:  # noqa: BLE001 - fonts are progressive enhancement only
        return ""


def shot03_html(spec: RbmkChartSpec, t_sec: float, duration_sec: float) -> str:
    """Deterministic RBMK chart frame; AZ-5 badge precedes the excursion line."""
    xs = [105, 300, 495, 690, 910]

    def y_for(mwt: float) -> float:
        value = math.log10(max(10, min(100000, mwt)))
        return 285 - (value - 1) / 4 * 240

    coords = [(xs[i], y_for(point.mwt), point) for i, point in enumerate(spec.points)]
    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in coords)
    y700 = y_for(700)
    y3200 = y_for(3200)
    az5_x = coords[3][0]
    az5_point = spec.points[3]
    # The trigger is revealed at its frame offset and stays visible afterwards.
    az5_reveal = 1.0 if t_sec >= az5_point.frame_offset / 24 else 0.0
    draw = min(1.0, max(0.0, t_sec / max(duration_sec, 0.1)))
    dash = 1200
    offset = dash * (1 - draw)

    labels: list[str] = []
    for i, (x, y, point) in enumerate(coords):
        color = "#C9685F" if point.marker == "AZ5" else "#D8D2C8"
        if i == 0:
            time_y, value_y, lx, anchor = y + 30, y + 52, x, "middle"
        elif i == len(coords) - 1:
            time_y, value_y, lx, anchor = y + 30, y + 52, x - 14, "end"
        else:
            time_y, value_y, lx, anchor = y - 20, y + 25, x, "middle"
        labels.append(
            f"<text class='ptlabel' x='{lx}' y='{time_y:.1f}' fill='{color}' font-size='18' "
            f"text-anchor='{anchor}' font-family='IBM Plex Mono,monospace'>{html.escape(point.t)}</text>"
        )
        if point.label:
            # Controlled labels only; keep ">" literal so ">30.000 MWt*" stays searchable.
            safe_label = html.escape(point.label).replace("&gt;", ">")
            labels.append(
                f"<text class='ptlabel' x='{lx}' y='{value_y:.1f}' fill='#9FC8B4' font-size='16' "
                f"text-anchor='{anchor}' font-family='IBM Plex Mono,monospace'>{safe_label}</text>"
            )
    labels_html = "\n".join(labels)
    points_circle = "".join(
        f"<circle cx='{x:.1f}' cy='{y:.1f}' r='6' fill='#F2EFE8' stroke='#0E1213' stroke-width='3'/>"
        for x, y, _ in coords
    )
    refs_html = "\n".join(
        f"<text class='axis ptlabel' x='112' y='{y_for(ref.value_mwt) - 10:.1f}' "
        f"text-anchor='start' fill='#C99A4E'>{html.escape(ref.label)}</text>"
        for ref in spec.reference_lines
    )
    breaks = " · ".join(spec.axis_breaks)

    return f"""<!doctype html><html><head><meta charset='utf-8'><style>
{_font_css()}
*{{margin:0;padding:0;box-sizing:border-box}} html,body{{width:1920px;height:1080px;overflow:hidden;background:#0E1213;color:#E8E2D8}}
.wrap{{position:absolute;inset:0;padding:118px 110px 90px}}
.kicker{{color:#C99A4E;font:600 19px 'IBM Plex Mono',monospace;letter-spacing:3px;margin-bottom:14px}}
h1{{font:700 46px Inter,Arial,sans-serif;margin-bottom:8px}}
.sub{{font:400 21px 'IBM Plex Mono',monospace;color:#9FC8B4;margin-bottom:18px}}
.warn{{position:absolute;left:110px;bottom:150px;color:#C99A4E;font:500 18px 'IBM Plex Mono',monospace}}
.note{{position:absolute;right:110px;bottom:150px;color:#B9B2A4;font:400 17px 'IBM Plex Mono',monospace;background:rgba(255,255,255,.04);padding:8px 12px;border:1px solid rgba(201,154,78,.25)}}
.axis{{font:400 15px 'IBM Plex Mono',monospace;fill:#9FC8B4}}
.ptlabel{{paint-order:stroke;stroke:#0E1213;stroke-width:5px;stroke-linejoin:round}}
.grid{{stroke:rgba(159,200,180,.14);stroke-width:1}}
</style></head><body><div class='wrap'>
<div class='kicker'>{html.escape(spec.label)} · EIXO X CATEGÓRICO / NÃO PROPORCIONAL</div>
<h1>POTÊNCIA TÉRMICA DO REATOR 4 (RBMK)</h1>
<div class='sub'>Escala logarítmica no eixo Y (MWt) · queda de xenônio → estabilização → AZ-5 → excursão</div>
<svg viewBox='0 0 1100 360' width='1540' height='560'>
<rect x='70' y='30' width='980' height='285' fill='rgba(255,255,255,.018)' stroke='rgba(159,200,180,.22)'/>
<line x1='70' y1='30' x2='70' y2='315' stroke='#6F9E8F' stroke-width='2'/>
<line class='grid' x1='70' y1='{y700:.1f}' x2='1050' y2='{y700:.1f}' stroke-dasharray='7 6'/>
<line class='grid' x1='70' y1='{y3200:.1f}' x2='1050' y2='{y3200:.1f}' stroke-dasharray='7 6'/>
<line x1='{az5_x}' y1='30' x2='{az5_x}' y2='315' stroke='#8F2620' stroke-width='4' opacity='{az5_reveal:.2f}'/>
<text x='{az5_x - 12}' y='62' fill='#E08A80' font-size='20' text-anchor='end' font-family='IBM Plex Mono,monospace' font-weight='600' opacity='{az5_reveal:.2f}'>AZ-5 ACIONADO</text>
<polyline points='{polyline}' fill='none' stroke='#6F9E8F' stroke-width='5' stroke-linecap='round' stroke-linejoin='round' stroke-dasharray='{dash}' stroke-dashoffset='{offset:.1f}'/>
<polyline id='excursion-line' points='{coords[-2][0]:.1f},{coords[-2][1]:.1f} {coords[-1][0]:.1f},{coords[-1][1]:.1f}' fill='none' stroke='#C9685F' stroke-width='4' stroke-dasharray='10 7' opacity='{az5_reveal:.2f}'/>
{refs_html}
<g class='axis'><text x='28' y='290'>10</text><text x='22' y='230'>100</text><text x='16' y='170'>1.000</text><text x='8' y='110'>10.000</text><text x='0' y='52'>100.000</text></g>
{labels_html}
{points_circle}
</svg></div>
<div class='warn'>// intervalos temporais quebrados: {html.escape(breaks)}</div>
<div class='note'>{html.escape(spec.footnote_symbol)} 01:23:44 estimado / perda de telemetria — não é laudo técnico</div>
</body></html>"""


def shot04_html(cards: list[EvidenceCard]) -> str:
    """Short evidence-board frame built from the card contracts."""
    if len(cards) != 3:
        raise ValueError("evidence board slice requires exactly 3 cards")
    positions = [
        "left:160px;top:200px;width:650px;height:300px;transform:rotate(-2.8deg)",
        "left:1020px;top:245px;width:630px;height:275px;transform:rotate(1.9deg);background:#111a1a;color:#ded8ca",
        "left:520px;top:615px;width:820px;height:225px;transform:rotate(-1.1deg)",
    ]
    cards_html = "\n".join(
        f"<div class='card' style='{positions[i]}'>"
        f"<div class='pin'></div><div class='tape'></div>"
        f"<div class='k'>{html.escape(card.eyebrow)}</div>"
        f"<div class='h'>{html.escape(card.title)}</div>"
        f"<div class='b'>{html.escape(card.body)}</div></div>"
        for i, card in enumerate(cards)
    )
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>
{_font_css()}
*{{margin:0;padding:0;box-sizing:border-box}} html,body{{width:1920px;height:1080px;overflow:hidden;background:#100d0a}}
.board{{position:absolute;inset:0;background:#4b3423;box-shadow:inset 0 0 240px rgba(0,0,0,.82)}}
.lamp{{position:absolute;inset:0;background:radial-gradient(ellipse at 34% 22%,rgba(255,210,140,.16),transparent 46%),radial-gradient(ellipse at 72% 78%,rgba(0,0,0,.45),transparent 60%)}}
.card{{position:absolute;color:#26221b;background:#e8dfc8;padding:30px 28px 24px;box-shadow:0 2px 5px rgba(0,0,0,.55),18px 26px 42px rgba(0,0,0,.42);border-radius:3px}}
.pin{{position:absolute;width:24px;height:24px;border-radius:50%;top:-9px;left:50%;margin-left:-12px;background:radial-gradient(circle at 35% 32%,#C9685F,#8F2620 55%,#4A130E);box-shadow:0 5px 9px rgba(0,0,0,.6)}}
.tape{{position:absolute;width:132px;height:36px;top:-17px;left:30px;background:linear-gradient(100deg,rgba(238,225,180,.86),rgba(214,198,150,.68));transform:rotate(-5deg);box-shadow:0 3px 6px rgba(0,0,0,.28)}}
.k{{font:600 19px 'IBM Plex Mono',monospace;letter-spacing:2px;color:#8F2620;margin-bottom:12px}}
.h{{font:700 34px/1.08 Georgia,serif;margin-bottom:14px}}
.b{{font:400 23px/1.48 Georgia,serif;color:#3b352b}}
</style></head><body><div class='board'></div><div class='lamp'></div>
{cards_html}
</body></html>"""
