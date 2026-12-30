"""Contracts for deterministic skeleton-first shotlist planning."""

from __future__ import annotations

from src.production_mix import build_shotlist_plan


def test_build_shotlist_plan_respects_default_mix_counts() -> None:
    plan = build_shotlist_plan(total_scenes=60, profile="hybrid_25_40_35")
    counts = {"ai": 0, "motion": 0, "broll_archive": 0}
    for item in plan:
        counts[item["asset_source"]] += 1
    assert len(plan) == 60
    assert counts["ai"] == 15  # 25%
    assert counts["motion"] == 24  # 40%
    assert counts["broll_archive"] == 21  # 35%
    assert sum(counts.values()) == 60


def test_build_shotlist_plan_places_ai_on_hero_slots() -> None:
    plan = build_shotlist_plan(total_scenes=20, profile="hybrid_25_40_35")
    ai_scenes = [item["scene"] for item in plan if item["asset_source"] == "ai"]
    assert ai_scenes[0] == 1
    assert ai_scenes[-1] == 20
    assert len(ai_scenes) == 5


def test_no_ai_shots_forces_skeleton_sources() -> None:
    plan = build_shotlist_plan(
        total_scenes=20, profile="hybrid_25_40_35", no_ai_shots=True
    )
    assert all(item["asset_source"] != "ai" for item in plan)
    counts = {
        src: sum(1 for i in plan if i["asset_source"] == src)
        for src in ("motion", "broll_archive")
    }
    assert counts["motion"] + counts["broll_archive"] == 20
    assert counts["motion"] >= counts["broll_archive"]


def test_plan_is_deterministic() -> None:
    a = build_shotlist_plan(total_scenes=30, profile="hybrid_40_30_30")
    b = build_shotlist_plan(total_scenes=30, profile="hybrid_40_30_30")
    assert a == b
