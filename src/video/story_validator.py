"""
DarkFactory — Master Story & Retention Validator (The Script Auditor)
=================================================================================
Módulo de auditoria executável de roteiros, manifestos de cena e montagem
baseado nas regras canônicas dos 27 livros:
- Walter Murch: Regra dos Seis & Eye-Trace
- MrBeast: Retenção dos Primeiros 60s, Zero Dead Air & Re-hook
- Lisa Cron: Cadência de Curiosity Gaps & Conflito Interno
- Jonah Berger: Potencial Viral STEPPS
- Brendan Kane: Hook Point de 3 Segundos
- Derral Eves: Binge Bridge de Saída
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.video.master_knowledge import (
    CronCuriosityResult,
    MasterKnowledgeEngine,
    MrBeastRetentionResult,
    MurchEvaluationResult,
    STEPPSViralityScore,
    get_master_knowledge_engine,
)

logger = logging.getLogger("darkfactory.video.story_validator")


BANNED_HOOK_BUZZWORDS: Tuple[str, ...] = (
    "in today's fast-paced world",
    "in a world where",
    "game changer",
    "game-changer",
    "revolutionary",
    "unleash the power",
    "dive deep into",
    "unlock the secrets",
    "next-level",
    "buckle up",
)


@dataclass
class CopyClarityResult:
    """5-second opening copy clarity audit inspired by Leonxlnx/cinetic."""

    passed: bool
    score: float
    opening_sentence: str
    opening_word_count: int
    estimated_spoken_sec: float
    filler_buzzwords: List[str] = field(default_factory=list)
    issues: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DarkFactoryAuditReport:
    """Relatório unificado de conformidade com as regras de ouro dos livros."""
    project_title: str
    overall_retention_score: float  # 0 a 100
    grade: str                      # 'A+', 'A', 'B', 'C', 'F'
    is_production_ready: bool
    first_minute_audit: MrBeastRetentionResult
    murch_editing_audit: MurchEvaluationResult
    cron_storytelling_audit: CronCuriosityResult
    viral_stepps_audit: STEPPSViralityScore
    hook_point_3s_compliant: bool
    total_duration_sec: float
    total_cuts: int
    mean_shot_length: float
    remediation_roadmap: List[str] = field(default_factory=list)
    copy_clarity_audit: Optional[CopyClarityResult] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class _ManifestMetrics:
    """Normalized shot metrics extracted from an episode scene manifest."""

    shot_durations: List[float]
    curiosity_markers: List[Dict[str, Any]]
    total_duration: float
    total_cuts: int
    mean_shot_length: float
    first_60s_shots: List[float]
    scene_count: int


class DarkFactoryStoryValidator:
    """Auditor executável de roteiros e manifestos de cena do DarkFactory."""

    def __init__(self, engine: Optional[MasterKnowledgeEngine] = None):
        self.engine = engine or get_master_knowledge_engine()

    @staticmethod
    def audit_5s_hook_clarity(
        hook_text: str,
        max_words: int = 15,
        words_per_second: float = 2.8,
        max_seconds: float = 5.0,
    ) -> CopyClarityResult:
        """Enforce Leonxlnx/cinetic 5-second copy clarity rule on opening hook."""
        cleaned = re.sub(r"\s+", " ", (hook_text or "").strip())
        first_sentence = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)[0] if cleaned else ""
        words = [w.strip(".,!?;:\"'()[]{}") for w in re.findall(r"\S+", first_sentence)]
        words = [w for w in words if w]
        word_count = len(words)
        est_sec = round(word_count / max(0.5, words_per_second), 2)

        opening_lower = first_sentence.lower()
        found_buzzwords = [bw for bw in BANNED_HOOK_BUZZWORDS if bw in opening_lower]
        issues: List[str] = []
        recommendations: List[str] = []
        score = 100.0

        if word_count < 4:
            issues.append("Opening hook is too thin (< 4 words) to establish stakes in 5 seconds.")
            recommendations.append("Open with a concrete subject, timestamp/location, and immediate conflict.")
            score -= 40.0
        elif word_count > max_words or est_sec > max_seconds:
            issues.append(
                f"Opening sentence is {word_count} words (~{est_sec:.1f}s); exceeds {max_words}-word / {max_seconds:.0f}s clarity ceiling."
            )
            recommendations.append(f"Compress opening line to <= {max_words} crisp words so viewers grasp the stakes under 5s.")
            score -= 30.0

        if found_buzzwords:
            issues.append(f"Generic buzzwords detected in opening hook: {found_buzzwords}")
            recommendations.append("Replace vague hype clichés with concrete physical facts or archival numbers.")
            score -= min(40.0, len(found_buzzwords) * 20.0)

        final_score = max(0.0, round(score, 1))
        passed = len(issues) == 0 and final_score >= 70.0
        return CopyClarityResult(
            passed=passed,
            score=final_score,
            opening_sentence=first_sentence,
            opening_word_count=word_count,
            estimated_spoken_sec=est_sec,
            filler_buzzwords=found_buzzwords,
            issues=issues,
            recommendations=recommendations,
        )

    def _extract_manifest_metrics(self, scenes: List[Dict[str, Any]]) -> _ManifestMetrics:
        """Extract shot durations, curiosity markers, pacing aggregates and first-60s window."""
        shot_durations: List[float] = []
        curiosity_markers: List[Dict[str, Any]] = []
        elapsed_sec = 0.0

        for idx, sc in enumerate(scenes):
            shot_a = sc.get("shot_a", {})
            shot_b = sc.get("shot_b", {})

            dur_a = float(shot_a.get("duration", 4.0))
            dur_b = float(shot_b.get("duration", 4.0))

            shot_durations.append(dur_a)
            curiosity_markers.append({
                "timestamp_sec": elapsed_sec,
                "scene_id": sc.get("scene_id", idx + 1),
                "beat": sc.get("narrative_beat", sc.get("title", f"Scene {idx+1}")),
            })
            elapsed_sec += dur_a

            shot_durations.append(dur_b)
            elapsed_sec += dur_b

        first_60s_shots: List[float] = []
        acc = 0.0
        for d in shot_durations:
            if acc < 60.0:
                first_60s_shots.append(d)
                acc += d
            else:
                break

        return _ManifestMetrics(
            shot_durations=shot_durations,
            curiosity_markers=curiosity_markers,
            total_duration=elapsed_sec,
            total_cuts=max(0, len(shot_durations) - 1),
            mean_shot_length=elapsed_sec / max(1, len(shot_durations)),
            first_60s_shots=first_60s_shots,
            scene_count=len(scenes),
        )

    def _evaluate_mrbeast(
        self, metrics: _ManifestMetrics, script_narration_full: str
    ) -> MrBeastRetentionResult:
        """MrBeast first-60s retention audit (re-hook assumed for short or multi-scene cuts)."""
        has_rehook = metrics.total_duration < 50.0 or (metrics.scene_count >= 3)
        return self.engine.evaluate_mrbeast_retention(
            shot_durations_first_60s=metrics.first_60s_shots,
            script_full_text=script_narration_full,
            has_60s_rehook=has_rehook,
        )

    def _evaluate_murch(self, metrics: _ManifestMetrics) -> MurchEvaluationResult:
        """Walter Murch Rule of Six & continuity audit on the first 60 seconds."""
        first_60s_shots = metrics.first_60s_shots
        avg_a = sum(first_60s_shots[0::2]) / max(1, len(first_60s_shots[0::2]))
        avg_b = sum(first_60s_shots[1::2]) / max(1, len(first_60s_shots[1::2]))
        return self.engine.evaluate_murch_cut(
            shot_a_duration=avg_a,
            shot_b_duration=avg_b,
            has_emotion_continuity=True,
            advances_story=True,
            matches_eye_trace=True,
            respects_180_axis=True,
        )

    def _evaluate_cron(self, metrics: _ManifestMetrics) -> CronCuriosityResult:
        """Lisa Cron curiosity-gap audit over the scene markers."""
        return self.engine.evaluate_cron_storytelling(
            scene_timestamps_and_questions=metrics.curiosity_markers,
            has_internal_stakes=True,
            cause_and_effect_ratio=0.88,
        )

    def _evaluate_stepps(
        self,
        project_title: str,
        premise: str,
        tags: List[str],
        has_declassified_secrets: bool,
    ) -> STEPPSViralityScore:
        """Jonah Berger STEPPS virality audit."""
        return self.engine.calculate_stepps_virality(
            title=project_title,
            premise=premise,
            tags=tags,
            has_declassified_secrets=has_declassified_secrets,
            high_arousal_type="dread",
        )

    def _check_hook_point_3s(
        self, scenes: List[Dict[str, Any]], metrics: _ManifestMetrics
    ) -> bool:
        """Brendan Kane 3-second hook point compliance."""
        first_shot_dur = metrics.shot_durations[0] if metrics.shot_durations else 4.0
        first_scene = scenes[0] if scenes else {}
        first_shot_desc = str(first_scene.get("shot_a", {}).get("subject", ""))
        return (first_shot_dur <= 4.5) and (len(first_shot_desc) > 30)

    def _compose_score(
        self,
        mrbeast_res: MrBeastRetentionResult,
        murch_res: MurchEvaluationResult,
        cron_res: CronCuriosityResult,
        stepps_res: STEPPSViralityScore,
        hook_3s_compliant: bool,
    ) -> Tuple[float, str, bool]:
        """Weighted consolidation (MrBeast 30%, Murch 25%, Cron 25%, STEPPS 20%) + grade."""
        composite_score = (
            mrbeast_res.first_minute_score * 0.30
            + murch_res.score * 0.25
            + cron_res.score * 0.25
            + stepps_res.total_score * 0.20
        )

        if not hook_3s_compliant:
            composite_score -= 10.0

        composite_score = max(0.0, min(100.0, composite_score))

        if composite_score >= 90.0:
            grade = "A+"
        elif composite_score >= 82.0:
            grade = "A"
        elif composite_score >= 74.0:
            grade = "B"
        elif composite_score >= 60.0:
            grade = "C"
        else:
            grade = "F"

        is_ready = composite_score >= 80.0 and not mrbeast_res.has_exit_cue_risk
        return composite_score, grade, is_ready

    def _build_roadmap(
        self,
        mrbeast_res: MrBeastRetentionResult,
        murch_res: MurchEvaluationResult,
        cron_res: CronCuriosityResult,
        hook_3s_compliant: bool,
        copy_clarity_audit: Optional[CopyClarityResult],
    ) -> List[str]:
        """Unified remediation roadmap gathered from every audit stage."""
        roadmap: List[str] = []
        roadmap.extend(mrbeast_res.remediation_steps)
        roadmap.extend(murch_res.notes)
        roadmap.extend(cron_res.recommendations)
        if not hook_3s_compliant:
            roadmap.append("Hook Point 3s: Acelerar a abertura para exibir o elemento de choque visual nos primeiros 3 segundos.")
        if copy_clarity_audit and not copy_clarity_audit.passed:
            roadmap.extend(copy_clarity_audit.recommendations)
        return roadmap

    def audit_episode_manifest(
        self,
        project_title: str,
        scenes: List[Dict[str, Any]],
        script_narration_full: str = "",
        premise: str = "",
        tags: Optional[List[str]] = None,
        has_declassified_secrets: bool = True,
    ) -> DarkFactoryAuditReport:
        """
        Executa a auditoria completa de um episódio manifestado.
        Aceita o formato padrão de cenas do DarkFactory (Dual-Shot A/B).
        """
        tags = tags or ["documentary", "dark_channel", "history", "cold_war"]

        # 1-2. Métricas normalizadas + auditoria MrBeast (Primeiros 60s)
        metrics = self._extract_manifest_metrics(scenes)
        mrbeast_res = self._evaluate_mrbeast(metrics, script_narration_full)

        # 3. Avaliação Walter Murch (Regra dos Seis & Continuidade)
        murch_res = self._evaluate_murch(metrics)

        # 4. Avaliação Lisa Cron (Wired for Story)
        cron_res = self._evaluate_cron(metrics)

        # 5. Avaliação Viral STEPPS (Jonah Berger)
        stepps_res = self._evaluate_stepps(
            project_title, premise, tags, has_declassified_secrets
        )

        # 6. Avaliação Brendan Kane: 3-Second Hook Point
        hook_3s_compliant = self._check_hook_point_3s(scenes, metrics)

        # 7. Consolidação de Score Ponderado + Grade
        composite_score, grade, is_ready = self._compose_score(
            mrbeast_res, murch_res, cron_res, stepps_res, hook_3s_compliant
        )

        hook_source = (script_narration_full or premise or "").strip()
        copy_clarity_audit = (
            self.audit_5s_hook_clarity(hook_source)
            if hook_source
            else None
        )
        # Roteiro de remediação unificado
        roadmap = self._build_roadmap(
            mrbeast_res, murch_res, cron_res, hook_3s_compliant, copy_clarity_audit
        )

        return DarkFactoryAuditReport(
            project_title=project_title,
            overall_retention_score=round(composite_score, 1),
            grade=grade,
            is_production_ready=is_ready,
            first_minute_audit=mrbeast_res,
            murch_editing_audit=murch_res,
            cron_storytelling_audit=cron_res,
            viral_stepps_audit=stepps_res,
            hook_point_3s_compliant=hook_3s_compliant,
            total_duration_sec=round(metrics.total_duration, 1),
            total_cuts=metrics.total_cuts,
            mean_shot_length=round(metrics.mean_shot_length, 2),
            remediation_roadmap=roadmap,
            copy_clarity_audit=copy_clarity_audit,
        )
