"""Orquestrador do Code Video Generator: resolução Nolan, manifest, locks e chaos."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from src.video import code_video_generator as gen
from src.video.code_video_audio import NarrationOutcome
from src.video.code_video_contracts import (
    CodeVideoAudioResult,
    CodeVideoRenderResult,
    CodeVideoRequest,
)

GOOD_HTML = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"></head>
<body><div id="s" style="width:1280px;height:720px"></div><script>
window.__SCENE_DURATION__ = 15.0;
window.__timelines = window.__timelines || {};
const tl = gsap.timeline({paused:true});
tl.to("#s",{opacity:1,duration:1});
window.__timelines["main"] = tl;
</script></body></html>"""


def _shotlist_data() -> dict:
    return {
        "episode_id": "EP001",
        "language": "pt-BR",
        "title": "Chernobyl",
        "scenes": [
            {
                "scene": "3",
                "role": "support",
                "asset_source": "broll_archive",
                "duracao_sec": "15",
                "narracao_ptbr": "A usina ficava no norte da Ucrania.",
                "titulo_cena": "A USINA",
                "direcao_visual": "mapa regional",
                "sound_design": {"braam": False},
            }
        ],
    }


def _nolan_data() -> dict:
    return {
        "project_id": "nolan_soviet_glitch",
        "title": "The 1983 Glitch",
        "scenes": [
            {
                "scene_id": 2,
                "audio_text": "Petrov tinha vinte minutos.",
                "estimated_duration_sec": 12.0,
                "sound_design": {"ticking_clock": True, "braam": True},
                "camera_direction": "slow push-in",
                "visual_style_type": "HERO_AI_DUAL_SHOT",
            }
        ],
    }


def test_scene_number_parses_variants() -> None:
    assert gen.scene_number(3) == 3
    assert gen.scene_number("3") == 3
    assert gen.scene_number("scene_03") == 3
    assert gen.scene_number("scene_scene_01") == 1
    assert gen.scene_number(None) is None


def test_resolve_shotlist_ptbr_scene() -> None:
    scene = gen.resolve_scene_from_data(_shotlist_data(), 3)
    assert scene.scene_id == 3
    assert "Ucrania" in scene.narration
    assert scene.duration_sec == 15.0
    assert scene.role == "support"
    assert scene.source == "shotlist_ptbr"


def test_resolve_nolan_manifest_scene() -> None:
    scene = gen.resolve_scene_from_data(_nolan_data(), 2)
    assert scene.scene_id == 2
    assert "Petrov" in scene.narration
    assert scene.duration_sec == 12.0
    assert scene.sound_design.get("ticking_clock") is True
    assert scene.source == "nolan_manifest"


def test_resolve_missing_scene_raises() -> None:
    with pytest.raises(gen.SceneNotFoundError):
        gen.resolve_scene_from_data(_shotlist_data(), 99)


def test_episode_slug_for_known_ids() -> None:
    assert gen.episode_slug_for(_shotlist_data(), None, "") == "ep001"
    assert gen.episode_slug_for(_nolan_data(), None, "") == "nolan_soviet_glitch"
    assert gen.episode_slug_for({}, Path("data/scripts/meu_ep.json"), "") == "meu-ep"
    assert gen.episode_slug_for({}, None, "custom-slug") == "custom-slug"


def test_find_code_video_clip_from_manifest(tmp_path: Path) -> None:
    root = tmp_path / "code_videos"
    scene_dir = root / "ep001" / "scene_03"
    scene_dir.mkdir(parents=True)
    (scene_dir / "scene_visual.mp4").write_bytes(b"VIDEO")
    manifest = {
        "episode_slug": "ep001",
        "script_path": "data/scripts/ep001_chernobyl_ptbr_shotlist.json",
        "scenes": [{"scene_id": 3, "video_path": str(scene_dir / "scene.mp4")}],
    }
    (root / "ep001" / "manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    clip = gen.find_code_video_clip(
        "data/scripts/ep001_chernobyl_ptbr_shotlist.json", 3, output_root=root
    )
    assert clip is not None and clip.name == "scene_visual.mp4"
    assert gen.find_code_video_clip("other.json", 3, output_root=root) is None
    # Sem script casa, glob por cena ainda encontra.
    assert gen.find_code_video_clip(None, 3, output_root=root) is not None


def _install_fakes(monkeypatch: pytest.MonkeyPatch, *, llm_outputs: list[str]):
    calls = {"llm": 0}

    def fake_llm(prompt: str) -> str:
        idx = min(calls["llm"], len(llm_outputs) - 1)
        calls["llm"] += 1
        return llm_outputs[idx]

    def fake_synth(text, work_dir, **kwargs):
        p = Path(work_dir) / "narration.wav"
        p.write_bytes(b"RIFFWAVE")
        return NarrationOutcome(path=p, duration_sec=1.0, engine_used="kokoro")

    def fake_bed(work_dir, **kwargs):
        mix = Path(work_dir) / "scene_mix.wav"
        mix.write_bytes(b"MIX")
        return CodeVideoAudioResult(
            engine_used="kokoro+procedural",
            narration_duration_sec=1.0,
            final_duration_sec=15.0,
        )

    def fake_render(*, html_path, output_mp4, **kwargs):
        Path(output_mp4).write_bytes(b"VISUAL")
        return CodeVideoRenderResult(
            visual_path=str(output_mp4),
            frame_count=360,
            fps=24,
            width=1280,
            height=720,
            duration_sec=15.0,
            render_seconds=0.1,
        )

    def fake_mux(*, visual_path, audio_path, output_path, duration_sec, **kwargs):
        Path(output_path).write_bytes(b"FINAL-MP4")

    monkeypatch.setattr(gen, "synthesize_narration", fake_synth)
    monkeypatch.setattr(gen, "generate_bed_and_mix", fake_bed)
    monkeypatch.setattr(gen, "render_html_to_mp4", fake_render)
    monkeypatch.setattr(gen, "mux_scene_audio", fake_mux)
    return fake_llm, calls


def _prompt_request(tmp_path: Path, **overrides) -> CodeVideoRequest:
    params = dict(
        prompt="Cena abstrata com tipografia cinetica",
        narration="Uma frase de teste.",
        duration_sec=15.0,
        episode_slug="demo-slice",
        output_root=str(tmp_path / "out"),
    )
    params.update(overrides)
    return CodeVideoRequest(**params)


def test_generate_scene_happy_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_llm, calls = _install_fakes(monkeypatch, llm_outputs=[GOOD_HTML])
    result = gen.generate_scene(_prompt_request(tmp_path), llm_call=fake_llm)
    assert result.status == "success"
    assert result.llm_attempts == 1
    assert calls["llm"] == 1
    out = Path(result.output_dir)
    for name in ("scene.html", "brief.json", "timeline.json", "manifest.json", "scene.mp4"):
        assert (out / name).exists(), name
    timeline = json.loads((out / "timeline.json").read_text(encoding="utf-8"))
    assert timeline["cues"][0]["startSec"] >= 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["scenes"][0]["scene_id"] == 1
    assert result.video_path and Path(result.video_path).stat().st_size > 0


def test_generate_scene_retries_then_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_llm, calls = _install_fakes(
        monkeypatch, llm_outputs=["<html>sem contrato</html>", GOOD_HTML]
    )
    result = gen.generate_scene(_prompt_request(tmp_path), llm_call=fake_llm)
    assert result.status == "success"
    assert result.llm_attempts == 2
    assert calls["llm"] == 2


def test_generate_scene_raises_after_repairs_exhausted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_llm, calls = _install_fakes(
        monkeypatch, llm_outputs=["<html>ainda ruim</html>"]
    )
    request = _prompt_request(tmp_path, max_repair_attempts=1)
    with pytest.raises(gen.CodeVideoGeneratorError):
        gen.generate_scene(request, llm_call=fake_llm)
    # 1 tentativa inicial + 1 reparo.
    assert calls["llm"] == 2


def test_dry_run_does_not_invoke_llm_or_render(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*a, **k):
        raise AssertionError("não deveria chamar")

    monkeypatch.setattr(gen, "render_html_to_mp4", boom)
    result = gen.plan_scene(_prompt_request(tmp_path))
    assert result.status == "dry_run"
    assert result.episode_slug == "demo-slice"


def test_chaos_vuln_001_1_concurrent_scene_generation_lock_and_registry() -> None:
    # O mesmo slug/cena compartilha um RLock; chaves diferentes, locks diferentes.
    lock_a = gen.scene_lock("ep001", 3)
    lock_b = gen.scene_lock("ep001", 3)
    lock_c = gen.scene_lock("ep001", 4)
    assert lock_a is lock_b
    assert lock_a is not lock_c

    counter = {"value": 0}

    def hammer() -> None:
        for _ in range(200):
            with gen.scene_lock("chaos", 1):
                counter["value"] += 1

    threads = [threading.Thread(target=hammer) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert counter["value"] == 8 * 200

    key = "chaos:scene:9"
    assert gen.begin_in_flight(key) is True
    assert gen.begin_in_flight(key) is False
    gen.end_in_flight(key)
    assert gen.begin_in_flight(key) is True
    gen.end_in_flight(key)
