"""Evidence-board investigative motion test (Netflix/BBC reference style).

Single continuous camera move across a 3D cork evidence board (2400x1350
world in a 1920x1080 frame): cards pin in one by one, orbital routes draw
themselves, a typed teletype document reveals line by line, a radar sweep
rotates, red strings connect the evidence, and the camera pushes into the
real archival portrait of Stanislav Petrov. All motion is driven by a
deterministic plain-JS setTime(t) keyframe driver scrubbed frame-by-frame
through Playwright (GSAP timeline seek hung headless Chromium), over
photographic multi-octave noise textures (cork/paper/dark grid),
Archivo/Inter grotesques (closest licensable equivalents to the proprietary
Netflix Sans / restricted BBC Reith), IBM Plex Mono telemetry type, a
film-damage overlay and vignette, then Kodak
grading, synchronized Foley and the Kokoro narration mix at -14 LUFS.

FACT-CHECK NOTE: log timestamps (00:14:26 etc.) are dramatized reconstruction
for this test scene; before any production episode, verify times/designations
against the adopted documentary source. Verified so far (Wikipedia, Petrov
article): Oko/Molniya-orbit sun-glint cause, incident public only in 1998.

Output: data/output/motion_test_board/evidence_board_final.mp4 (not versioned)
"""

from __future__ import annotations

import base64
import io
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.video.argon_documentary_motion import FONTS_DIR
from src.video.cinematic_color import CinematicColorGrader
from src.video.ffmpeg_processor import (
    get_ffmpeg_binary,
    probe_duration_with_ffmpeg,
    probe_video,
)
from src.video.foley_library import FoleyLibrary

WORK_DIR = PROJECT_ROOT / "data" / "output" / "motion_test_board"
PHOTO = PROJECT_ROOT / "data" / "broll" / "stanislav_petrov_2016_enhanced.jpg"
NARRATION = (
    PROJECT_ROOT / "data" / "output" / "motion_test_20s" / "narration_kokoro.wav"
)
FINAL_MP4 = WORK_DIR / "evidence_board_final.mp4"
FPS = 24
DURATION = 21.0
WORLD_W, WORLD_H = 2400, 1350


def _octave_layer(
    w: int, h: int, scale: int, rng: np.random.Generator, amp: float
) -> np.ndarray:
    gw, gh = max(2, w // scale), max(2, h // scale)
    small = rng.normal(0, 1, (gh, gw)).astype(np.float32)
    lo, hi = float(small.min()), float(small.max())
    norm = ((small - lo) / max(hi - lo, 1e-6) * 255).astype(np.uint8)
    resized = Image.fromarray(norm).resize((w, h), Image.Resampling.BILINEAR)
    return (np.asarray(resized, dtype=np.float32) / 255.0 - 0.5) * 2.0 * amp


def _texture_uri(
    w: int,
    h: int,
    base: tuple[int, int, int],
    seed: int,
    speckle: int,
    *,
    dark_grid: bool = False,
    stains: int = 0,
) -> str:
    rng = np.random.default_rng(seed)
    arr = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        arr[..., c] = base[c]
    for scale, amp in ((128, 13.0), (32, 9.0), (8, 6.0), (2, 3.5)):
        arr += _octave_layer(w, h, scale, rng, amp)[..., None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)
    for _ in range(speckle):
        x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
        r = int(rng.integers(1, 4))
        shade = int(rng.integers(-45, 46))
        col = tuple(max(0, min(255, base[i] + shade)) for i in range(3))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=col)
    if dark_grid:
        for gx in range(0, w, 46):
            draw.line([(gx, 0), (gx, h)], fill=(38, 56, 52), width=1)
        for gy in range(0, h, 46):
            draw.line([(0, gy), (w, gy)], fill=(38, 56, 52), width=1)
    if stains:
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        for _ in range(stains):
            x, y = int(rng.integers(0, w)), int(rng.integers(0, h))
            r = int(rng.integers(30, 110))
            od.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=(122, 92, 40, 36))
        overlay = overlay.filter(ImageFilter.GaussianBlur(10))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=84)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _film_uri() -> str:
    rng = np.random.default_rng(41)
    img = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for _ in range(500):
        x, y = int(rng.integers(0, 1920)), int(rng.integers(0, 1080))
        a = int(rng.integers(25, 110))
        draw.point((x, y), fill=(255, 244, 214, a))
    for _ in range(7):
        x = int(rng.integers(0, 1920))
        draw.line([(x, 0), (x, 1080)], fill=(255, 255, 255, 22), width=1)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _font_css() -> str:
    # Netflix Sans (proprietary) and BBC Reith (BBC-agreement only) cannot be
    # used by an independent channel; Archivo/Inter (Google Fonts, OFL) are
    # the closest legitimately licensable grotesques for this title system.
    local_fonts = Path(__file__).resolve().parent / "fonts"
    faces = [
        ("Archivo", local_fonts / "Archivo-800.woff2", "100 900", "normal"),
        ("Inter", local_fonts / "Inter-600.woff2", "100 900", "normal"),
        ("IBM Plex Mono", FONTS_DIR / "ibm-plex-mono-400.woff2", "400", "normal"),
        ("IBM Plex Mono", FONTS_DIR / "ibm-plex-mono-600.woff2", "600", "normal"),
        (
            "Instrument Serif",
            FONTS_DIR / "instrument-serif-italic.woff2",
            "400",
            "italic",
        ),
    ]
    out: list[str] = []
    for fam, path, weight, style in faces:
        if path.is_file():
            b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            out.append(
                f"@font-face{{font-family:'{fam}';font-weight:{weight};"
                f"font-style:{style};src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
            )
    return "".join(out)


def _plate_uri(
    path: Path,
    *,
    crop: tuple[float, float, float, float] | None = None,
    max_w: int = 1600,
    brightness: float = 1.0,
    saturation: float = 1.0,
    blur_radius: float = 0.0,
) -> str | None:
    """Encode a photographic plate (Pexels, data/broll/) as a data URI."""
    if not path.is_file():
        return None
    img = Image.open(path).convert("RGB")
    if brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if saturation != 1.0:
        img = ImageEnhance.Color(img).enhance(saturation)
    if blur_radius > 0:
        img = img.filter(ImageFilter.GaussianBlur(blur_radius))
    if crop:
        w, h = img.size
        img = img.crop(
            (int(w * crop[0]), int(h * crop[1]), int(w * crop[2]), int(h * crop[3]))
        )
    if img.width > max_w:
        img = img.resize(
            (max_w, int(img.height * max_w / img.width)), Image.Resampling.LANCZOS
        )
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_html() -> str:
    photo_b64 = base64.b64encode(PHOTO.read_bytes()).decode("ascii")
    broll = PROJECT_ROOT / "data" / "broll"
    # Pexels photographic plates (fetched via fetch_pexels.py; local, gitignored).
    # Cork plate is cropped to the empty board interior (drops hand/frame/palms).
    cork_plate = _plate_uri(
        broll / "pexels_cork.jpg",
        crop=(0.315, 0.255, 0.775, 0.755),
        max_w=1600,
        brightness=0.40,
        saturation=0.62,
    )
    desk_plate = _plate_uri(broll / "pexels_desk.jpg", max_w=1600, blur_radius=4.0)
    papers_plate = _plate_uri(broll / "pexels_papers.jpg", max_w=1200)
    plate_css = ""
    if desk_plate:
        plate_css += (
            "#viewport{background:"
            f"linear-gradient(rgba(10,8,5,.88),rgba(10,8,5,.91)),url({desk_plate}) center/cover;}}"
        )
    if papers_plate:
        plate_css += (
            ".news-card{background-image:"
            "linear-gradient(rgba(243,236,220,.90),rgba(243,236,220,.94)),"
            f"url({papers_plate});background-size:cover;}}"
        )
    cork_uri = cork_plate or _texture_uri(
        1200, 675, (122, 82, 48), seed=7, speckle=1600
    )
    paper_uri = _texture_uri(800, 600, (214, 206, 190), seed=11, speckle=500, stains=4)
    dark_uri = _texture_uri(
        900, 600, (16, 22, 24), seed=23, speckle=300, dark_grid=True
    )
    film_uri = _film_uri()
    font_css = _font_css()
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'>
<style>
  {font_css}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html,body {{ width:1920px; height:1080px; overflow:hidden; background:#14100c; }}
  #viewport {{ width:1920px; height:1080px; overflow:hidden; perspective:1400px; }}
  #stage {{ width:{WORLD_W}px; height:{WORLD_H}px; position:absolute; left:-240px; top:-135px;
            transform-origin:1200px 675px; transform-style:preserve-3d; }}
  .board {{ position:absolute; inset:0; border-radius:18px;
    background:
      radial-gradient(ellipse at 30% 20%, rgba(255,214,150,.20), transparent 55%),
      radial-gradient(ellipse at 78% 82%, rgba(0,0,0,.45), transparent 60%),
      url({cork_uri}) center/cover no-repeat,
      #7a5230;
    box-shadow: inset 0 0 180px rgba(0,0,0,.75), inset 0 0 40px rgba(0,0,0,.6);
    transform: translateZ(0px);
  }}
  #vignette {{ position:absolute; inset:0; pointer-events:none;
    background: radial-gradient(ellipse at 50% 46%, transparent 68%, rgba(8,5,2,.22) 100%); }}
  #filmfx {{ position:absolute; inset:0; width:1920px; height:1080px; pointer-events:none; opacity:.10; }}
  .frame {{ position:absolute; inset:0; border:26px solid #4a3421; border-radius:18px;
            box-shadow: inset 0 0 0 3px #2e1f13; transform: translateZ(10px); pointer-events:none; }}
  .card {{ position:absolute; background-color:#f2ead8; background-image:url({paper_uri});
           background-size:cover; color:#26221b; padding:34px 20px 14px;
           box-shadow: 0 2px 4px rgba(0,0,0,.55), 0 18px 34px rgba(0,0,0,.42),
                       inset 0 0 0 1px rgba(90,70,40,.18);
           transform-style:preserve-3d; }}
  .card .cap {{ font-family:'IBM Plex Mono',Consolas,monospace; font-size:19px; letter-spacing:2px; }}
  .pin {{ position:absolute; width:26px; height:26px; border-radius:50%; top:-6px; left:50%;
          margin-left:-13px; transform: translateZ(46px);
          background: radial-gradient(circle at 35% 32%, #C9685F, #8F2620 55%, #4A130E);
          box-shadow: 0 6px 10px rgba(0,0,0,.6), inset 0 -3px 6px rgba(0,0,0,.5); }}
  .photo-card {{ right:150px; top:170px; width:480px; transform: rotate(2.2deg); }}
  .photo-card img {{ width:100%; display:block; filter: sepia(.28) contrast(1.05); }}
  .map-card {{ left:200px; top:170px; width:760px; background-image:url({dark_uri});
             background-size:cover; background-color:#101618; color:#CFC9BC;
             border:10px solid #CFC9BC; }}
  .doc-card {{ left:220px; bottom:230px; width:620px; transform: rotate(-1.6deg); }}
  .radar-card {{ right:160px; bottom:36px; width:500px; background-image:url({dark_uri});
               background-size:cover; background-color:#101618; color:#9FC8B4;
               border:10px solid #CFC9BC; }}
  .tape {{ position:absolute; width:150px; height:42px; top:-20px; left:36px; opacity:.75;
           background:linear-gradient(100deg, rgba(238,225,180,.85), rgba(220,205,160,.65));
           transform: rotate(-4deg); box-shadow:0 3px 6px rgba(0,0,0,.3); }}
  .tele {{ overflow:hidden; white-space:nowrap; width:0; font-family:'IBM Plex Mono',Consolas,monospace;
           font-size:24px; line-height:1.55; letter-spacing:1px; }}
  .tele b {{ color:#a31212; }}
  .radar {{ position:relative; width:300px; height:300px; margin:10px auto 4px; border-radius:50%;
            border:3px solid #2c5c38; overflow:hidden;
            background: radial-gradient(circle, transparent 0 18%, rgba(70,255,140,.10) 19% 20%, transparent 21% 38%, rgba(70,255,140,.10) 39% 40%, transparent 41% 58%, rgba(70,255,140,.10) 59% 60%, transparent 61% 78%, rgba(70,255,140,.10) 79% 80%, transparent 81%); }}
  #sweep {{ position:absolute; inset:0; border-radius:50%;
            background: conic-gradient(from 0deg, rgba(111,158,143,.55), transparent 24%); }}
  .counter {{ font-family:'Archivo','Arial Black',Arial; font-weight:900;
              font-size:64px; text-align:center; color:#9FC8B4; }}
  .counter span {{ display:none; }}
  #strings {{ position:absolute; inset:0; pointer-events:none; }}
  .str {{ fill:none; stroke:#8F2620; stroke-width:5; stroke-linecap:round;
          filter: drop-shadow(3px 6px 3px rgba(0,0,0,.48)); }}
  .spot {{ position:absolute; width:1500px; height:1100px; pointer-events:none;
           background: radial-gradient(ellipse, rgba(255,226,170,.22), transparent 65%);
           transform: translateZ(120px); }}
  .dust {{ position:absolute; width:5px; height:5px; border-radius:50%; background:rgba(255,240,200,.7);
           transform: translateZ(150px); }}
  #headline {{ position:absolute; left:70px; bottom:72px; transform: translateZ(200px); color:#f5efe2; }}
  #headline .brand {{ font-family:'Inter',Arial,sans-serif; font-weight:600; font-size:22px; letter-spacing:6px; color:#C99A4E; }}
  #headline h1 {{ font-family:'Archivo','Arial Black',Arial; font-weight:800;
                  font-size:92px; letter-spacing:1px; line-height:.98;
                  text-shadow: 0 6px 18px rgba(0,0,0,.8); }}
  #headline h1 .w {{ display:inline-block; opacity:0; }}
  #thesis {{ position:absolute; right:60px; top:36px; width:640px; text-align:right;
             font-family:'Instrument Serif',Georgia,serif; font-style:italic; font-size:38px; color:#efe6d2;
             text-shadow:0 4px 12px rgba(0,0,0,.85); }}
  #thesis .w {{ opacity:0; }}
  .news-card {{ left:1150px; top:150px; width:500px; transform: rotate(-2deg);
               clip-path: polygon(0.6% 1.2%, 24% 0%, 61% 1.4%, 99% 0.4%, 100% 38%, 99.4% 97%, 62% 99.3%, 26% 98.4%, 0.4% 99.6%, 0% 52%); }}
  .news-card .headline {{ font-family:'Instrument Serif',Georgia,serif; font-weight:bold; font-size:34px;
                          border-bottom:3px double #26221b; padding-bottom:8px; margin-bottom:10px; }}
  .news-card .cols {{ display:flex; gap:16px; }}
  .news-card .col {{ flex:1; font-family:'Instrument Serif',Georgia,serif; font-size:15.5px;
                     line-height:1.5; color:#3A352C; opacity:.88; text-align:justify; hyphens:auto; }}
  .news-card .hl {{ background-image:linear-gradient(rgba(201,138,46,.50),rgba(201,138,46,.50));
                    background-repeat:no-repeat; background-position:0 55%; background-size:0% 45%; }}
  .diag-card {{ left:1020px; bottom:170px; width:580px; background-image:url({dark_uri});
              background-size:cover; background-color:#101618; color:#CFC9BC;
              border:10px solid #CFC9BC; }}
  .map-card,.diag-card,.radar-card {{ padding-top:40px; }}

  .marker-label {{ font-family:'IBM Plex Mono',monospace; font-size:20px; fill:#CFC9BC;
                   letter-spacing:2px; paint-order:stroke; stroke:#101618;
                   stroke-width:6px; stroke-linejoin:round; }}
  .route {{ fill:none; stroke:#6F9E8F; stroke-width:5; stroke-linecap:round;
            filter: drop-shadow(0 0 8px rgba(111,158,143,.8)); }}
  .route2 {{ fill:none; stroke:#C99A4E; stroke-width:4; stroke-dasharray:14 10; opacity:.9; }}
  {plate_css}
</style></head><body>
<div id='viewport'><div id='stage'>
  <div class='board' id='boardbg'></div><div class='frame'></div>

  <div class='card map-card' id='mapcard'>
    <div class='pin' data-pin='map'></div>
    <div class='cap' style='color:#CFC9BC;opacity:.9'>OKO-4 · ORBITAL TRACK — 26 SEP 1983 · 00:14:26</div>
    <svg width='720' height='430' viewBox='0 0 740 430'>
      <defs><pattern id='g' width='46' height='46' patternUnits='userSpaceOnUse'>
        <path d='M46 0H0V46' fill='none' stroke='rgba(111,158,143,.16)' stroke-width='1'/></pattern></defs>
      <rect width='740' height='430' fill='url(#g)'/>
      <path class='route2' d='M62 330 Q 330 60 640 170'/>
      <path id='route1' class='route' d='M62 340 Q 340 40 650 160'/>
      <circle cx='62' cy='340' r='9' fill='#6F9E8F'/>
      <text class='marker-label' x='110' y='336'>MALMSTROM AFB</text>
      <g id='target'><circle cx='650' cy='160' r='13' fill='none' stroke='#C99A4E' stroke-width='4'/>
      <circle cx='650' cy='160' r='5' fill='#C99A4E'/></g>
      <text class='marker-label' x='428' y='114' fill='#C99A4E'>SERPUKHOV-15</text>
    </svg>
    <div class='cap'>SUN-GLINT REFLECTION — FALSE ALARM</div>
  </div>

  <div class='card photo-card' id='photocard'>
    <div class='pin' data-pin='photo'></div><div class='tape'></div>
    <img src='data:image/jpeg;base64,{photo_b64}'/>
    <div class='cap'>STANISLAV PETROV — DUTY OFFICER, SERPUKHOV-15</div>
  </div>

  <div class='card doc-card' id='doccard'>
    <div class='pin' data-pin='doc'></div>
    <div class='cap' style='color:#8F2620'>EARLY WARNING LOG — 26 SEP 1983</div>
    <div class='tele' id='t1'>00:14:26  <b>LAUNCH DETECTED</b> ×5</div>
    <div class='tele' id='t2'>00:15:02  ASSESSMENT .......... <b>DOUBT</b></div>
    <div class='tele' id='t3'>00:20:00  REPORTED AS FALSE ALARM</div>
  </div>

  <div class='card radar-card' id='radarcard'>
    <div class='pin' data-pin='radar' style='left:92%'></div>
    <div class='cap' style='text-align:center'>SATELLITE SWEEP · OKO-4</div>
    <div class='radar'><div id='sweep'></div></div>
    <div class='counter'>
      <span id='c0'>0</span><span id='c1'>1</span><span id='c2'>2</span><span id='c3'>3</span><span id='c4'>4</span><span id='c5'>5</span>
    </div>
    <div class='cap' style='text-align:center'>SIGNALS REPORTED</div>
  </div>

  <div class='card news-card' id='newscard'>
    <div class='pin' data-pin='news'></div>
    <div class='headline'>SATELLITE FALSE ALARM?</div>
    <div class='cols'>
      <div class='col'>MOSCOW — The September 1983 alert came from the Soviet Union's Oko early-warning network. Its satellites reported five launches from the northern United States, yet ground radars showed nothing approaching.</div>
      <div class='col'>Years later, investigators attributed the signature to <span class='hl' id='hl'>sunlight reflected from high-altitude clouds</span> aligned with the satellites' Molniya orbits. The incident remained classified until 1998, when the duty officer's name was finally made public.</div>
    </div>
    <div class='cap' style='margin-top:8px;font-size:12px;opacity:.65'>PRESS ARCHIVE — EDITORIAL RECONSTRUCTION · 1998</div>
  </div>

  <div class='card diag-card' id='diagcard'>
    <div class='pin' data-pin='diag'></div>
    <div class='cap' style='color:#CFC9BC;opacity:.9'>OKO-4 · SUN-GLINT GEOMETRY</div>
    <svg width='540' height='250' viewBox='0 0 560 250'>
      <ellipse cx='280' cy='125' rx='230' ry='86' fill='none' stroke='#6F9E8F' stroke-width='3'/>
      <ellipse cx='280' cy='125' rx='230' ry='86' fill='none' stroke='#C99A4E' stroke-width='2' stroke-dasharray='10 8' transform='rotate(-14 280 125)'/>
      <circle cx='280' cy='125' r='26' fill='#22354d' stroke='#8FB5A6' stroke-width='3'/>
      <text class='marker-label' x='268' y='170'>EARTH</text>
      <circle cx='468' cy='78' r='8' fill='#6F9E8F'/>
      <text class='marker-label' x='342' y='30'>MOLNIYA ORBIT</text>
      <circle cx='96' cy='168' r='7' fill='#C99A4E'/>
      <text class='marker-label' x='30' y='200'>GLINT</text>
    </svg>
    <div class='cap'>REFLECTION → SERPUKHOV-15 SENSORS</div>
  </div>

  <div class='spot' id='spot'></div>
  <div id='headline'><div class='brand'>DECLASSIFIED — EVIDENCE BOARD</div>
    <h1><span class='w'>SEPTEMBER</span> <span class='w'>26,</span> <span class='w'>1983</span></h1></div>
</div>
<div id='thesis'><span class='w'>He </span><span class='w'>chose </span><span class='w'>doubt.</span></div>
<svg id='strings' width='1920' height='1080' viewBox='0 0 1920 1080'>
  <defs><filter id='roughen' x='-5%' y='-5%' width='110%' height='110%'><feTurbulence type='fractalNoise' baseFrequency='0.015' numOctaves='2' seed='7' result='n'/><feDisplacementMap in='SourceGraphic' in2='n' scale='1.6'/></filter></defs>
  <g filter='url(#roughen)'>
    <path id='str1' class='str' d=''/>
    <path id='str2' class='str' d=''/>
    <path id='str3' class='str' d=''/>
    <path id='str4' class='str' d=''/>
    <path id='str5' class='str' d=''/>
  </g>
  <g class='pindot' id='dot-map'><circle r='8' fill='#8F2620'/><circle cx='-2.5' cy='-2.5' r='3' fill='#C9685F'/></g>
  <g class='pindot' id='dot-news'><circle r='8' fill='#8F2620'/><circle cx='-2.5' cy='-2.5' r='3' fill='#C9685F'/></g>
  <g class='pindot' id='dot-photo'><circle r='8' fill='#8F2620'/><circle cx='-2.5' cy='-2.5' r='3' fill='#C9685F'/></g>
  <g class='pindot' id='dot-doc'><circle r='8' fill='#8F2620'/><circle cx='-2.5' cy='-2.5' r='3' fill='#C9685F'/></g>
  <g class='pindot' id='dot-diag'><circle r='8' fill='#8F2620'/><circle cx='-2.5' cy='-2.5' r='3' fill='#C9685F'/></g>
  <g class='pindot' id='dot-radar'><circle r='8' fill='#8F2620'/><circle cx='-2.5' cy='-2.5' r='3' fill='#C9685F'/></g>
</svg>
<img id='filmfx' src='{film_uri}' alt=''/><div id='vignette'></div></div>
<script>
(function(){{
  const svgPaths = ['route1'];
  svgPaths.forEach(id=>{{
    const p = document.getElementById(id);
    const L = p.getTotalLength();
    p.style.strokeDasharray = L; p.style.strokeDashoffset = L;
    p.dataset.len = L;
  }});
  // deterministic dust field (seeded pseudo-random from index)
  const stage = document.getElementById('stage');
  for (let i=0;i<26;i++){{
    const d = document.createElement('div'); d.className='dust';
    const x = (i*373)%2300+40, y=(i*521)%1250+40, s=3+(i%4);
    d.style.left=x+'px'; d.style.top=y+'px'; d.style.width=s+'px'; d.style.height=s+'px';
    d.dataset.i=i; stage.appendChild(d);
  }}
}})();
</script>
<script>
(function(){{
  const $ = id => document.getElementById(id);
  const clamp01 = v => Math.max(0, Math.min(1, v));
  const smooth = v => {{ v = clamp01(v); return v*v*(3-2*v); }};
  const seg = (t,a,b) => smooth((t-a)/(b-a));
  const lerp = (a,b,k) => a+(b-a)*k;
  const stage = $('stage');
  const CAM = [[0,.66,0,0,1,-1],[5.1,.92,390,190,1,2],[7.8,.90,323,-266,0,0],[11.6,.95,-490,165,-2,-4],[15.2,.68,0,0,1,1],[18.6,.95,-411,-350,-1,-2],[21,.68,0,0,0,0]];
  function camAt(t) {{
    for (let i=0;i<CAM.length-1;i++) {{
      const a=CAM[i], b=CAM[i+1];
      if (t<=b[0] || i===CAM.length-2) {{
        const k=smooth((t-a[0])/(b[0]-a[0]));
        return [lerp(a[1],b[1],k), lerp(a[2],b[2],k), lerp(a[3],b[3],k), lerp(a[4],b[4],k), lerp(a[5],b[5],k)];
      }}
    }}
    const l=CAM[CAM.length-1]; return [l[1],l[2],l[3],l[4],l[5]];
  }}
  function setTime(t) {{
    const c=camAt(t);
    stage.style.transform = `translate(${{c[1]}}px,${{c[2]}}px) scale(${{c[0]}}) rotateX(${{c[3]}}deg) rotateY(${{c[4]}}deg)`;
    document.querySelectorAll('#headline .w').forEach((el,i)=>{{
      const k=seg(t,0.4+i*0.35,0.9+i*0.35);
      el.style.opacity=k; el.style.transform=`translateY(${{(1-k)*44}}px)`;
    }});
    const FOCUS={{mapcard:[0,5.1],doccard:[5.2,7.8],photocard:[8.2,11.6],newscard:[2.8,8.2],diagcard:[12.0,15.2],radarcard:[15.2,21]}};
    Object.entries(FOCUS).forEach(([id,w])=>{{
      const fw=(t>12.0&&t<15.2)?0.85:seg(t,w[0],w[0]+0.9)*(1-seg(t,w[1]-0.9,w[1]));
      const mx=id==='newscard'?0.6:1.1;
      $(id).style.filter=`blur(${{((1-fw)*mx).toFixed(2)}}px)`;
    }});
    const mk=seg(t,1.2,2.0), mc=$('mapcard');
    mc.style.opacity=mk; mc.style.transform=`translateZ(30px) translateY(${{(1-mk)*-90}}px) rotate(${{(1-mk)*-3}}deg)`;
    const r1=$('route1'); r1.style.strokeDashoffset=r1.dataset.len*(1-seg(t,1.8,4.4));
    const pulseK=clamp01((t-4.2)/0.4)*(t<7?1:0);
    const pulse=1+0.25*Math.sin(Math.max(0,t-4.2)*10)*pulseK;
    const tg=$('target'); tg.style.transform=`scale(${{pulse}})`; tg.style.transformOrigin='650px 160px';
    const dk=clamp01((t-4.6)/0.7);
    const bounce=dk<1?Math.sin(dk*Math.PI*0.9)*(1-dk)*40:0;
    const dc=$('doccard'); dc.style.opacity=seg(t,4.6,5.0);
    dc.style.transform=`translateZ(50px) translateY(${{(1-smooth(dk))*-160+bounce}}px) rotate(${{lerp(3,-1.6,smooth(dk))}}deg)`;
    $('t1').style.width=(seg(t,5.2,6.3)*100)+'%';
    $('t2').style.width=(seg(t,6.4,7.5)*100)+'%';
    $('t3').style.width=(seg(t,7.6,8.7)*100)+'%';
    const nk=seg(t,2.8,3.7), nc=$('newscard');
    nc.style.opacity=nk; nc.style.transform=`translateZ(40px) translateY(${{(1-nk)*-70}}px) rotate(${{lerp(2.5,-2,nk)}}deg)`;
    const pk=seg(t,8.8,9.7), pc=$('photocard');
    pc.style.opacity=pk; pc.style.transform=`scale(${{lerp(1.35,1,pk)}}) rotate(${{lerp(6,2.2,pk)+Math.sin(t*0.9)*0.5*pk}}deg) translateZ(90px)`;
    const gk=seg(t,10.8,11.7), gc=$('diagcard');
    gc.style.opacity=gk; gc.style.transform=`translateZ(60px) translateY(${{(1-gk)*90}}px) rotate(${{lerp(-3,0,gk)}}deg)`;

    const radk=seg(t,13.6,14.3), rc=$('radarcard');
    rc.style.opacity=radk; rc.style.transform=`translateZ(70px) translateY(${{(1-radk)*120}}px) rotate(${{lerp(2,0,radk)}}deg)`;
    $('sweep').style.transform=`rotate(${{lerp(0,340,clamp01((t-13.8)/3.4))}}deg)`;
    const ci=t<14.0?-1:Math.min(5,Math.floor((t-14.0)/0.35));
    for(let k=0;k<=5;k++) $('c'+k).style.display=(k===ci?'inline':'none');
    document.querySelectorAll('#thesis .w').forEach((el,i)=>{{ el.style.opacity=seg(t,17.4+i*0.5,17.9+i*0.5); }});
    const hl=$('hl'); if(hl) hl.style.backgroundSize=(seg(t,17.2,18.2)*100)+'% 45%';
    const sk=seg(t,9.0,15.0);
    $('spot').style.transform=`translate(${{lerp(-500,700,sk)}}px,${{lerp(-200,160,sk)}}px)`;
    $('filmfx').style.opacity = 0.07+0.035*Math.sin(t*2.3)+0.02*Math.sin(t*7.1);
    document.querySelectorAll('.dust').forEach((d,i)=>{{
      const dx=(((i*137)%160)-80)*(t/21), dy=(((i*89)%120)-60)*(t/21);
      d.style.transform=`translate(${{dx}}px,${{dy}}px)`;
    }});
    const TRANS=[[0.6,5.1],[5.2,7.8],[8.2,11.6],[12.0,15.2],[15.2,18.6]];
    let blur=0;
    TRANS.forEach(([a,b])=>{{ if(t>a&&t<b) blur=Math.max(blur, Math.sin(Math.PI*(t-a)/(b-a))*1.6); }});
    $('boardbg').style.filter = blur>0.05 ? `blur(${{blur.toFixed(2)}}px)` : '';
    updateThreads(t, {{map:mk, news:nk, photo:pk, doc:seg(t,4.6,5.0), diag:gk, radar:radk}});
  }}
  const THREADS={{str1:['map','news',1,0,0,0.45],str2:['news','photo',1,0,0,0.45],str3:['doc','diag',1,0,-70],str4:['diag','radar',1,0,30],str5:['photo','radar',1,320,40]}};
  function pinPos(key) {{
    const el=document.querySelector(`[data-pin="${{key}}"]`);
    const r=el.getBoundingClientRect();
    return {{ x:r.left+r.width/2, y:r.top+r.height/2 }};
  }}
  function updateThreads(t, opac) {{
    const pts={{}};
    ['map','news','photo','doc','diag','radar'].forEach(k=>{{ pts[k]=pinPos(k); }});
    Object.entries(THREADS).forEach(([id,c],idx)=>{{
      const pa=pts[c[0]], pb=pts[c[1]], sg=c.length>2?c[2]:1, lat=c.length>3?c[3]:0, dy=c.length>4?c[4]:0;
      const dist=Math.hypot(pb.x-pa.x,pb.y-pa.y), sag=Math.min(46,dist*0.10)*sg*(c.length>5?c[5]:1)+dy;
      const d=`M ${{pa.x.toFixed(1)}} ${{pa.y.toFixed(1)}} Q ${{((pa.x+pb.x)/2+lat).toFixed(1)}} ${{((pa.y+pb.y)/2+sag).toFixed(1)}} ${{pb.x.toFixed(1)}} ${{pb.y.toFixed(1)}}`;
      const k=seg(t,10.2+idx*0.55,11.7+idx*0.55);
      [id].forEach(pid=>{{
        const p=$(pid); p.setAttribute('d',d);
        const L=p.getTotalLength();
        p.style.strokeDasharray=L; p.style.strokeDashoffset=L*(1-k); p.dataset.len=L;
      }});
    }});
    Object.entries(pts).forEach(([key,p])=>{{
      const g=$('dot-'+key);
      if(g) {{ g.style.transform=`translate(${{p.x}}px,${{p.y}}px)`; g.style.opacity=(opac&&opac[key]!==undefined)?opac[key]:1; }}
    }});
  }}
  window.__setTime=setTime; setTime(0);
}})();
</script>
</body></html>"""


def render_board() -> Path:
    from playwright.sync_api import sync_playwright

    html = build_html()
    # Shift-left asserts (Dark Evidence Board spec): no skeleton bars, no
    # generic press label, no unverified orbit designation, no "//" headers,
    # and every thread endpoint pin must exist in the markup.
    for banned in (
        "WESTERN PRESS",
        "COSMOS-1374",
        "class='bar'",
        "// ORBITAL",
        "// EVIDENCE",
        "// SUN-GLINT",
        "// OKO-4",
        "LOG //",
        "26 SET",
    ):
        if banned in html:
            raise RuntimeError(
                f"board validation failed: banned content present: {banned}"
            )
    for pin_key in ("map", "news", "photo", "doc", "diag", "radar"):
        if f"data-pin='{pin_key}'" not in html:
            raise RuntimeError(f"board validation failed: missing pin {pin_key}")
    html_path = WORK_DIR / "evidence_board.html"
    html_path.write_text(html, encoding="utf-8")
    out_mp4 = WORK_DIR / "evidence_board_silent.mp4"
    ffmpeg = get_ffmpeg_binary()
    total_frames = int(DURATION * FPS)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.set_default_timeout(30000)
        page.set_content(html, wait_until="domcontentloaded", timeout=60000)
        cmd = [
            ffmpeg,
            "-y",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            str(out_mp4),
        ]
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        assert proc.stdin is not None
        for frame in range(total_frames):
            t = frame / FPS
            page.evaluate(
                "(t)=>{window.__setTime(t); return new Promise(r=>"
                "requestAnimationFrame(()=>requestAnimationFrame(r)));}",
                t,
            )
            png = page.screenshot(type="png")
            try:
                proc.stdin.write(png)
            except (BrokenPipeError, OSError):
                break
        proc.stdin.close()
        proc.wait()
        browser.close()
    return out_mp4


def pick_catalog_sfx(query: str, preferred: str) -> Path | None:
    """Resolve a real cataloged SFX file by query + preferred name fragment."""
    try:
        from src.video.sfx_manager import SFXManager

        items = SFXManager().search(query, limit=20)
    except Exception:  # noqa: BLE001
        return None
    for item in items:
        if preferred.lower() in item.name.lower() and item.absolute_path:
            path = Path(item.absolute_path)
            if path.is_file():
                return path
    for item in items:
        if not item.absolute_path:
            continue
        path = Path(item.absolute_path)
        if path.is_file():
            return path
    return None


def make_foley() -> dict[str, Path]:
    library = FoleyLibrary()
    stems: dict[str, Path] = {}
    for name in ("stamp_slam", "whoosh_subtle", "radar_ping", "paper_rustle"):
        pcm = library.synthesize_sfx(name)
        if len(pcm):
            path = WORK_DIR / f"foley_{name}.wav"
            sf.write(str(path), pcm, 44100)
            stems[name] = path
    return stems


def final_mix(ffmpeg: str, graded: Path, stems: dict[str, Path]) -> Path:
    # (source, delay_s, gain, trim_end_s or 0) — real catalog files first,
    # synthesized stems as fallback for beats with no suitable real file.
    raw_events: list[tuple[Path | None, float, float, float]] = [
        (pick_catalog_sfx("paper", "Paper_1"), 4.7, 0.50, 1.2),
        (pick_catalog_sfx("swoosh", "High fast swoosh"), 0.7, 0.35, 0.6),
        (pick_catalog_sfx("swoosh", "High fast swoosh"), 8.3, 0.30, 0.6),
        (pick_catalog_sfx("shutter", "camera-shutter-hard-click"), 9.4, 0.50, 0.6),
        (stems.get("stamp_slam"), 10.3, 0.80, 0.0),
        (pick_catalog_sfx("ping", "notification-ping"), 14.3, 0.50, 0.8),
        (pick_catalog_sfx("ping", "notification-ping"), 16.0, 0.40, 0.8),
        (stems.get("whoosh_subtle"), 15.2, 0.22, 0.0),
    ]
    events = [e for e in raw_events if e[0] is not None]
    cmd = [ffmpeg, "-y", "-i", str(graded), "-i", str(NARRATION)]
    for path, _d, _g, _t in events:
        cmd += ["-i", str(path)]
    delays = "".join(
        (
            f"[{i + 2}:a]atrim=end={trim:.2f},asetpts=PTS-STARTPTS,"
            f"adelay={int(d * 1000)}|{int(d * 1000)},volume={g}[s{i}];"
            if trim > 0
            else f"[{i + 2}:a]adelay={int(d * 1000)}|{int(d * 1000)},volume={g}[s{i}];"
        )
        for i, (_p, d, g, trim) in enumerate(events)
    )
    graph = (
        "[1:a]adelay=300|300[narr];"
        + delays
        + f"[narr]{''.join(f'[s{i}]' for i in range(len(events)))}"
        + f"amix=inputs={1 + len(events)}:normalize=0:dropout_transition=0,"
        "loudnorm=I=-14:TP=-1.0:LRA=11,alimiter=limit=0.89,apad[a]"
    )
    cmd += [
        "-filter_complex",
        graph,
        "-map",
        "0:v",
        "-map",
        "[a]",
        "-t",
        "21",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(FINAL_MP4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"final mix failed:\n{proc.stderr[-2000:]}")
    return FINAL_MP4


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg = get_ffmpeg_binary()
    silent = render_board()
    print(f"[1/4] board rendered: {silent}")
    grader = CinematicColorGrader(ffmpeg)
    graded = WORK_DIR / "graded_silent.mp4"
    ok = grader.apply_grade(silent, graded)
    print(f"[2/4] kodak grade+grain ok={ok}")
    vignetted = WORK_DIR / "graded_vignette.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(graded),
            "-vf",
            "eq=gamma=1.18,vignette=angle=0.95",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            str(vignetted),
        ],
        check=True,
        capture_output=True,
        timeout=600,
    )
    stems = make_foley()
    print(f"[3/4] foley stems: {sorted(stems)}")
    final = final_mix(ffmpeg, vignetted, stems)
    props = probe_video(final)
    print(f"[4/4] FINAL {final}")
    print(
        f"SPECS {props.width}x{props.height} @{props.fps}fps {props.duration_seconds}s "
        f"{props.video_codec}+{props.audio_codec} {props.filesize_bytes / 1048576:.2f}MB "
        f"narr={probe_duration_with_ffmpeg(NARRATION):.2f}s"
    )
    for t in (2, 6, 11, 16, 20):
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-v",
                "error",
                "-ss",
                str(t),
                "-i",
                str(final),
                "-frames:v",
                "1",
                str(WORK_DIR / f"frame_{t}s.jpg"),
            ],
            timeout=120,
            check=False,
        )


if __name__ == "__main__":
    main()
