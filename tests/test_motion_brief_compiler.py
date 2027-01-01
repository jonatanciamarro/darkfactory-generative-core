"""Shift-left contracts for the Motion Brief Compiler (ADR-027 / Fatia 1).

The compiler turns the PT-BR shotlist (and the legacy Nolan scene schema)
into validated, engine-agnostic motion briefs, prompt sheets and engine DTO
adapters.  Everything here is deterministic and offline-first: no network,
no LLM in the default ``zero_quota`` profile.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.video.motion_adapters import (
    brief_to_argon_config,
    brief_to_cinetic_config,
    brief_to_hyperframes_template,
    brief_to_netflix_dto,
)
from src.video.motion_brief_compiler import (
    COMPILER_VERSION,
    compile_episode,
    compile_shotlist_file,
    normalize_duration,
    normalize_scene_id,
    render_motion_prompt,
    render_plan_markdown,
    write_plan_outputs,
)
from src.video.motion_contracts import (
    BriefArchetype,
    CameraRig,
    EpisodeMotionPlan,
    SceneMotionBrief,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
REAL_SHOTLIST = REPO_ROOT / "data" / "scripts" / "ep001_chernobyl_ptbr_shotlist.json"

FORBIDDEN_TEMPLATE_TOKENS = ("PETROV", "SERPUKHOV", "MISSILE", "DEFCON", "1983", "OKO")


def _brief(plan: EpisodeMotionPlan, scene_id: int) -> SceneMotionBrief:
    """Lookup que estreita ``SceneMotionBrief | None`` para o mypy do CI."""
    brief = plan.brief_for(scene_id)
    assert brief is not None, f"missing motion brief for scene {scene_id}"
    return brief


def _canonical_shotlist() -> dict:
    """Small stratified sample of the EP001 PT-BR shotlist schema."""
    return {
        "episode_id": "EPTEST",
        "language": "pt-BR",
        "title": "Chernobyl 1986: Teste do Reator 4",
        "topic": "Acidente nuclear de Chernobyl (1986)",
        "target_duration_sec": 120,
        "scenes": [
            {
                "scene": 1,
                "role": "hero",
                "asset_source": "ai",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "Na madrugada de 26 de abril de 1986, uma rotina de teste "
                    "saiu do controle e virou um desastre industrial."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: IAEA INSAG-7; WNA Chernobyl 1986.",
            },
            {
                "scene": 2,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "Chernobyl foi uma sequencia de decisoes, falhas de projeto "
                    "e silencios institucionais."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: IAEA INSAG-7.",
            },
            {
                "scene": 3,
                "role": "support",
                "asset_source": "broll_archive",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "A Usina Nuclear de Chernobyl ficava no norte da Ucrania, "
                    "entao parte da Uniao Sovietica."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: WNA.",
            },
            {
                "scene": 7,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "Reduzir potencia em um reator RBMK exigia cuidado extremo; "
                    "o xenonio sufocava a reacao."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: INSAG-7.",
            },
            {
                "scene": 16,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "A 1 hora, 23 minutos e 04 segundos, o experimento comecou. "
                    "As valvulas de vapor para as turbinas foram fechadas."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: INSAG-7.",
            },
            {
                "scene": 19,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "Os operadores acionaram o botao de desligamento de "
                    "emergencia, o AZ-5. As barras de controle comecaram a descer."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: INSAG-7.",
            },
            {
                "scene": 29,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "A cidade vizinha de Pripyat acordou sob uma manha normal, "
                    "sem saber da nuvem invisivel de radiacao."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: UNSCEAR 2008.",
            },
            {
                "scene": 32,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "Leituras de radiacao em pontos especificos mostravam "
                    "150 mSv em minutos, niveis alarmantes."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: UNSCEAR 2008.",
            },
            {
                "scene": 34,
                "role": "explainer",
                "asset_source": "motion",
                "duracao_sec": 15,
                "titulo_cena": "",
                "narracao_ptbr": (
                    "Onibus formaram filas longas. Familias deixaram casas e "
                    "rotinas; Pripyat comecou a se esvaziar em silencio."
                ),
                "texto_tela_ptbr": "",
                "direcao_visual": "",
                "fonte_evidencia": "Fontes: WNA.",
            },
        ],
    }


def _legacy_shotlist() -> dict:
    return {
        "title": "Soviet Glitch Legacy",
        "scenes": [
            {
                "scene_id": 1,
                "visual_style_type": "TACTICAL_MAP_MOTION",
                "estimated_duration_sec": 4.0,
                "timestamp_marker": "00:00 | FLIGHT PATH",
                "narration_pt": "Mapa de trajetoria entre silos e Serpukhov.",
            },
            {
                "scene_id": 2,
                "visual_style_type": "DECLASSIFIED_DOSSIER",
                "estimated_duration_sec": 5.0,
                "timestamp_marker": "00:15 | DOSSIER",
                "narration_pt": "Dossie classificado com ordem operacional.",
            },
            {
                "scene_id": 3,
                "visual_style_type": "ANATOMY_ISOMETRIC",
                "estimated_duration_sec": 6.0,
                "timestamp_marker": "00:30 | REACTOR",
                "narration_pt": "Diagrama isometrico do nucleo.",
            },
        ],
    }


@pytest.fixture()
def plan() -> EpisodeMotionPlan:
    return compile_episode(_canonical_shotlist())


class TestNormalization:
    def test_scene_id_accepts_canonical_legacy_and_dirty_values(self) -> None:
        assert normalize_scene_id({"scene": 7}, 1) == 7
        assert normalize_scene_id({"scene_id": "12"}, 1) == 12
        assert normalize_scene_id({"scene": "Scene 3"}, 9) == 3
        assert normalize_scene_id({}, 4) == 4

    def test_duration_precedence_and_default(self) -> None:
        assert normalize_duration({"duracao_sec": 15}) == 15.0
        assert (
            normalize_duration({"estimated_duration_sec": 4, "duracao_sec": 15}) == 4.0
        )
        assert normalize_duration({}) == 6.0
        assert normalize_duration({"duracao_sec": "bad"}) == 6.0

    def test_empty_scenes_raise(self) -> None:
        with pytest.raises(ValueError):
            compile_episode({"title": "vazio", "scenes": []})


class TestCanonicalCompilation:
    def test_plan_metadata_and_totals(self, plan: EpisodeMotionPlan) -> None:
        assert plan.scene_count == 9
        assert len(plan.briefs) == 9
        assert plan.total_duration_sec == pytest.approx(135.0)
        assert plan.episode_id == "EPTEST"
        assert plan.language == "pt-BR"
        assert plan.compiler_version == COMPILER_VERSION
        assert [b.scene_id for b in plan.briefs] == [1, 2, 3, 7, 16, 19, 29, 32, 34]

    def test_every_brief_has_safe_display_copy(self, plan: EpisodeMotionPlan) -> None:
        for brief in plan.briefs:
            assert brief.on_screen.headline.strip()
            assert 1 <= len(brief.on_screen.headline) <= 64
            assert brief.on_screen.headline == brief.on_screen.headline.upper()
            assert brief.on_screen.accent in brief.on_screen.headline
            assert brief.on_screen.kicker
            assert brief.on_screen.telemetry_code
            assert brief.on_screen.stamp
            assert brief.duration_sec > 0
            assert isinstance(brief.camera.rig, CameraRig)

    def test_timecode_scene_extracts_clock_and_headline(
        self, plan: EpisodeMotionPlan
    ) -> None:
        brief = _brief(plan, 16)
        assert brief is not None
        assert any(s.startswith("timecode:") for s in brief.signals)
        assert brief.timecode == "01:23:04"
        assert "01:23:04" in brief.on_screen.telemetry_code
        assert "EXPERIMENTO" in brief.on_screen.headline
        assert brief.archetype == BriefArchetype.RADAR_TELEMETRY

    def test_mechanism_scene_becomes_blueprint(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 19)
        assert brief is not None
        assert "term:az-5" in brief.signals
        assert brief.archetype == BriefArchetype.ISOMETRIC_BLUEPRINT

    def test_geo_scene_becomes_osint_with_place(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 29)
        assert brief is not None
        assert brief.archetype == BriefArchetype.OSINT_DESKTOP
        assert brief.map_spec is not None
        assert any(
            p.name == "PRIPYAT" and p.lat is not None for p in brief.map_spec.places
        )

    def test_evacuation_scene_becomes_evidence_board(
        self, plan: EpisodeMotionPlan
    ) -> None:
        brief = _brief(plan, 34)
        assert brief is not None
        assert brief.archetype == BriefArchetype.EVIDENCE_BOARD

    def test_institutional_scene_becomes_dossier(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 2)
        assert brief is not None
        assert brief.archetype == BriefArchetype.CLASSIFIED_DOSSIER

    def test_support_scene_becomes_ken_burns(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 3)
        assert brief is not None
        assert brief.archetype == BriefArchetype.KEN_BURNS_ARCHIVE

    def test_hero_scene_gets_zero_quota_fallback_warning(
        self, plan: EpisodeMotionPlan
    ) -> None:
        brief = _brief(plan, 1)
        assert brief is not None
        assert brief.archetype == BriefArchetype.EVIDENCE_BOARD
        assert any("hero_ai" in w for w in brief.warnings)

    def test_explicit_metric_is_extracted_with_source_span(
        self, plan: EpisodeMotionPlan
    ) -> None:
        brief = _brief(plan, 32)
        assert brief is not None
        assert brief.metrics
        metric = next(m for m in brief.metrics if m.unit == "mSv")
        assert metric.value == "150"
        assert "150 mSv" in metric.source_span

    def test_evidence_graph_is_complete(self, plan: EpisodeMotionPlan) -> None:
        for brief in plan.briefs:
            kinds = {e.item_type for e in brief.evidence}
            assert {"photo", "note", "document"} <= kinds
            ids = {e.item_id for e in brief.evidence}
            for conn in brief.connections:
                assert conn.from_item_id in ids
                assert conn.to_item_id in ids
            note = next(e for e in brief.evidence if e.item_type == "note")
            assert note.note_text

    def test_generated_copy_has_no_petrov_template_leak(
        self, plan: EpisodeMotionPlan
    ) -> None:
        for brief in plan.briefs:
            generated = (
                f"{brief.on_screen.headline} {brief.on_screen.accent} "
                f"{brief.on_screen.kicker} {brief.on_screen.telemetry_code} "
                f"{brief.on_screen.stamp} {brief.episode_code}"
            ).upper()
            for token in FORBIDDEN_TEMPLATE_TOKENS:
                assert token not in generated, (
                    f"{token} leaked into scene {brief.scene_id}"
                )


class TestLegacySchema:
    def test_visual_style_types_map_to_archetypes(self) -> None:
        plan = compile_episode(_legacy_shotlist())
        assert _brief(plan, 1).archetype == BriefArchetype.TACTICAL_MAP
        assert _brief(plan, 2).archetype == BriefArchetype.CLASSIFIED_DOSSIER
        assert _brief(plan, 3).archetype == BriefArchetype.ISOMETRIC_BLUEPRINT

    def test_legacy_timestamp_marker_feeds_telemetry(self) -> None:
        plan = compile_episode(_legacy_shotlist())
        brief = _brief(plan, 1)
        assert (
            "FLIGHT PATH" in brief.on_screen.telemetry_code
            or "00:00" in brief.on_screen.telemetry_code
        )


class TestPromptViews:
    def test_markdown_contains_summary_and_both_views(
        self, plan: EpisodeMotionPlan
    ) -> None:
        md = render_plan_markdown(plan)
        assert "Chernobyl 1986" in md
        assert "Motion Prompt" in md
        assert "T2V" in md
        assert "Cena 16" in md

    def test_motion_direction_view(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 16)
        text = render_motion_prompt(brief, target="motion_direction")
        assert "radar_telemetry" in text
        assert "01:23:04" in text
        assert "inkStage" in text

    def test_t2v_view_uses_five_cinematic_layers(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 16)
        text = render_motion_prompt(brief, target="t2v")
        for section in ("Camera", "Physics", "Lens", "Lighting", "Temporal"):
            assert section in text
        assert brief.on_screen.headline in text

    def test_unknown_target_raises(self, plan: EpisodeMotionPlan) -> None:
        with pytest.raises(ValueError):
            render_motion_prompt(plan.briefs[0], target="runway")


class TestAdapters:
    def test_cinetic_adapter_maps_copy_and_overrides(
        self, plan: EpisodeMotionPlan
    ) -> None:
        brief = _brief(plan, 16)
        cfg = brief_to_cinetic_config(brief)
        assert cfg.scene_id == 16
        assert cfg.headline == brief.on_screen.headline
        assert cfg.accent_word == brief.on_screen.accent
        assert cfg.duration_sec == 15.0
        assert cfg.timecode == "01:23:04"
        assert "SERPUKHOV" not in cfg.telemetry
        assert "SOVIET-ARCHIVE" not in cfg.dossier_code

        overridden = brief_to_cinetic_config(brief, duration_sec=9.0)
        assert overridden.duration_sec == 9.0

    def test_argon_adapter_is_data_driven(self, plan: EpisodeMotionPlan) -> None:
        brief = _brief(plan, 32)
        cfg = brief_to_argon_config(brief, fps=24, width=1280, height=720)
        assert cfg.scene_id == 32
        assert cfg.title == brief.on_screen.headline
        assert cfg.fps == 24
        assert cfg.width == 1280
        assert cfg.metrics == {"RADIACAO": "150 mSv"}
        assert "DEFCON" not in cfg.metrics
        assert cfg.telemetry_code == brief.on_screen.telemetry_code

    def test_netflix_adapter_routes_archetypes(self, plan: EpisodeMotionPlan) -> None:
        from src.video.netflix_investigative_motion import MotionArchetype

        board = brief_to_netflix_dto(_brief(plan, 34))
        assert board.archetype == MotionArchetype.CORKBOARD_CONSPIRACY
        assert len(board.corkboard_items) >= 3
        item_ids = {i.item_id for i in board.corkboard_items}
        for conn in board.red_strings:
            assert conn.from_item_id in item_ids
            assert conn.to_item_id in item_ids

        dossier = brief_to_netflix_dto(_brief(plan, 2))
        assert dossier.archetype == MotionArchetype.TACTILE_CLASSIFIED_DOSSIER
        assert dossier.dossier_config is not None
        assert "1983" not in dossier.dossier_config.case_number

        radar = brief_to_netflix_dto(_brief(plan, 16))
        assert radar.archetype == MotionArchetype.NETFLIX_OSINT_DESKTOP
        assert radar.osint_windows

        geo = brief_to_netflix_dto(_brief(plan, 29))
        assert geo.archetype == MotionArchetype.NETFLIX_OSINT_DESKTOP

        blueprint = brief_to_netflix_dto(_brief(plan, 19))
        assert blueprint.archetype == MotionArchetype.TACTILE_CLASSIFIED_DOSSIER

        archive = brief_to_netflix_dto(_brief(plan, 3))
        assert archive.archetype == MotionArchetype.CORKBOARD_CONSPIRACY

    def test_hyperframes_template_mapping(self, plan: EpisodeMotionPlan) -> None:
        assert brief_to_hyperframes_template(_brief(plan, 19)) == "anatomy_mechanical"
        legacy = compile_episode(_legacy_shotlist())
        # ANATOMY_ISOMETRIC maps to the mechanical template (pipeline convention).
        assert brief_to_hyperframes_template(_brief(legacy, 3)) == "anatomy_mechanical"
        assert (
            brief_to_hyperframes_template(_brief(legacy, 2)) == "declassified_dossier"
        )
        blueprint = compile_episode(
            {
                "scenes": [
                    {
                        "scene_id": 9,
                        "visual_style_type": "CAD_BLUEPRINT",
                        "estimated_duration_sec": 3,
                        "narration_pt": "Diagrama tecnico.",
                    }
                ]
            }
        )
        assert (
            brief_to_hyperframes_template(_brief(blueprint, 9)) == "blueprint_notebook"
        )


class TestFileOutputs:
    def test_write_and_reload_plan(
        self, tmp_path: Path, plan: EpisodeMotionPlan
    ) -> None:
        json_path, md_path = write_plan_outputs(plan, tmp_path)
        assert json_path.is_file() and md_path.is_file()
        reloaded = EpisodeMotionPlan.model_validate(
            json.loads(json_path.read_text(encoding="utf-8"))
        )
        assert reloaded.scene_count == plan.scene_count
        assert "Cena 16" in md_path.read_text(encoding="utf-8")

    def test_compile_shotlist_file(self, tmp_path: Path) -> None:
        shot = tmp_path / "shot.json"
        shot.write_text(json.dumps(_canonical_shotlist()), encoding="utf-8")
        plan = compile_shotlist_file(shot)
        assert plan.scene_count == 9


class TestRealEP001Shotlist:
    @pytest.mark.skipif(
        not REAL_SHOTLIST.is_file(), reason="EP001 shotlist not present"
    )
    def test_all_60_scenes_compile_without_template_leak(self) -> None:
        plan = compile_shotlist_file(REAL_SHOTLIST)
        assert plan.scene_count == 60
        assert plan.total_duration_sec == pytest.approx(900.0)
        for brief in plan.briefs:
            assert brief.on_screen.headline
            generated = (
                f"{brief.on_screen.headline} "
                f"{brief.on_screen.telemetry_code} {brief.on_screen.stamp}"
            ).upper()
            for token in ("PETROV", "SERPUKHOV", "DEFCON", "MISSILE"):
                assert token not in generated
        # Rule coverage on the real script.
        assert any(b.archetype == BriefArchetype.RADAR_TELEMETRY for b in plan.briefs)
        assert any(b.archetype == BriefArchetype.OSINT_DESKTOP for b in plan.briefs)
        assert any(
            b.archetype == BriefArchetype.ISOMETRIC_BLUEPRINT for b in plan.briefs
        )


class TestPipelineWiring:
    def test_pipeline_uses_brief_behind_flag(self, tmp_path: Path) -> None:
        from src.generate_motion_assets import MotionAssetPipeline

        shot = tmp_path / "ep001.json"
        shot.write_text(json.dumps(_canonical_shotlist()), encoding="utf-8")
        plan_dir = tmp_path / "plans"

        pipeline = MotionAssetPipeline(
            output_dir=tmp_path / "out",
            broll_dir=tmp_path / "broll",
            dry_run=True,
            force=True,
            use_motion_brief=True,
            motion_plan_dir=plan_dir,
        )
        results = pipeline.process_all_scenes(shot)
        assert results["scenes_processed"] == 9
        assert (plan_dir / "ep001_motion_plan.json").is_file()
        assert (plan_dir / "ep001_motion_prompts.md").is_file()

        argon_cfg = pipeline._build_argon_config({"scene": 16}, 16, 15.0)
        assert argon_cfg.title
        assert "DEFCON" not in json.dumps(argon_cfg.metrics)

        netflix_dto = pipeline._build_netflix_scene_dto({"scene": 16}, 16, 15.0)
        dumped = netflix_dto.model_dump_json()
        assert "5 MISSILES" not in dumped
        assert "1983-SOVIET" not in dumped

    def test_flag_off_keeps_legacy_builders(self, tmp_path: Path) -> None:
        from src.generate_motion_assets import MotionAssetPipeline

        pipeline = MotionAssetPipeline(
            output_dir=tmp_path / "out",
            broll_dir=tmp_path / "broll",
            dry_run=True,
        )
        assert pipeline._briefs_by_scene == {}
        legacy_cfg = pipeline._build_argon_config({"scene": 1}, 1, 6.0)
        assert "DEFCON" in json.dumps(legacy_cfg.metrics)


class TestCliMotionBriefDefault:
    @staticmethod
    def _capture_pipeline_kwargs(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path, argv: list[str]
    ) -> dict[str, object]:
        import sys

        import src.generate_motion_assets as gma

        captured: dict[str, object] = {}

        class _FakePipeline:
            def __init__(self, **kwargs: object) -> None:
                captured.update(kwargs)

            def process_all_scenes(
                self, script_path: Path, limit: int = 0
            ) -> dict[str, object]:
                return {
                    "scenes_processed": 0,
                    "maps_rendered": 0,
                    "hyperframes_rendered": 0,
                    "photos_4k_upscaled": 0,
                    "overlays_rendered": 0,
                    "render_jobs_planned": 0,
                    "render_estimate_expected_sec": 0.0,
                    "render_estimate_low_sec": 0.0,
                    "render_estimate_high_sec": 0.0,
                    "render_skipped_cached": 0,
                }

        monkeypatch.setattr(gma, "MotionAssetPipeline", _FakePipeline)
        monkeypatch.setattr(
            gma, "resolve_script_path", lambda _value: tmp_path / "script.json"
        )
        monkeypatch.setattr(sys, "argv", ["generate_motion_assets.py", *argv])
        gma.main()
        return captured

    def test_cli_enables_motion_brief_by_default(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        kwargs = self._capture_pipeline_kwargs(monkeypatch, tmp_path, [])
        assert kwargs["use_motion_brief"] is True

    def test_cli_no_motion_brief_restores_legacy_builders(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        kwargs = self._capture_pipeline_kwargs(
            monkeypatch, tmp_path, ["--no-motion-brief"]
        )
        assert kwargs["use_motion_brief"] is False

    def test_cli_explicit_use_motion_brief_still_enabled(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        kwargs = self._capture_pipeline_kwargs(
            monkeypatch, tmp_path, ["--use-motion-brief"]
        )
        assert kwargs["use_motion_brief"] is True
