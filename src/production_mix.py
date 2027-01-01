"""Production mix contract for DarkFactory episodes.

Defines explicit AI-video/motion/broll-archive budgets so an episode can be
planned and rendered under quota constraints (skeleton-first).
"""

from __future__ import annotations

from typing import Any

DEFAULT_PRODUCTION_MIX = "hybrid_25_40_35"

# Percentages of final episode timeline budget.
PRODUCTION_MIX_PROFILES: dict[str, dict[str, Any]] = {
    "zero_quota": {
        "profile": "zero_quota",
        "label": "Zero-quota offline-first (no AI generation, local/archive motion only)",
        "ai_video_pct": 0,
        "motion_pct": 60,
        "broll_archive_pct": 40,
        "ai_role": "disabled (no Flow/RunningHub/Suno calls)",
        "fallback_mode": "no_ai_shots",
    },
    "hybrid_25_40_35": {
        "profile": "hybrid_25_40_35",
        "label": "Hybrid skeleton-first (recommended for limited Flow quota)",
        "ai_video_pct": 25,
        "motion_pct": 40,
        "broll_archive_pct": 35,
        "ai_role": "hero shots only (hooks, reveals, turning points)",
        "fallback_mode": "no_ai_shots",
    },
    "hybrid_40_30_30": {
        "profile": "hybrid_40_30_30",
        "label": "Hybrid high-AI ceiling (use only with confirmed quota)",
        "ai_video_pct": 40,
        "motion_pct": 30,
        "broll_archive_pct": 30,
        "ai_role": "hero + selected atmospheric shots",
        "fallback_mode": "no_ai_shots",
    },
}

_REQUIRED_KEYS = ("ai_video_pct", "motion_pct", "broll_archive_pct")


def list_production_mix_profiles() -> list[str]:
    return sorted(PRODUCTION_MIX_PROFILES.keys())


def validate_production_mix(mix: dict[str, Any]) -> dict[str, Any]:
    missing = [key for key in _REQUIRED_KEYS if key not in mix]
    if missing:
        raise ValueError(f"Production mix missing keys: {missing}")

    values = {key: int(mix[key]) for key in _REQUIRED_KEYS}
    for key, value in values.items():
        if value < 0 or value > 100:
            raise ValueError(f"Production mix field {key} must be 0..100, got {value}")

    total = sum(values.values())
    if total != 100:
        raise ValueError(f"Production mix must sum to 100, got {total}")

    normalized = dict(mix)
    normalized.update(values)
    return normalized


def get_production_mix(profile: str = DEFAULT_PRODUCTION_MIX) -> dict[str, Any]:
    if profile not in PRODUCTION_MIX_PROFILES:
        raise KeyError(
            f"Unknown production mix profile '{profile}'. "
            f"Available: {list_production_mix_profiles()}"
        )
    return validate_production_mix(dict(PRODUCTION_MIX_PROFILES[profile]))


def music_mode_for_profile(profile: str | None) -> str:
    """Resolve music generation mode for a production profile (ADR-027).

    Zero-quota uses local procedural OST (no Flow/Suno/RunningHub quota).
    """
    if profile == "zero_quota":
        return "procedural"
    return "auto"

def _round_counts(total: int, pcts: dict[str, int]) -> dict[str, int]:
    raw = {k: (total * pct) / 100.0 for k, pct in pcts.items()}
    counts = {k: int(v) for k, v in raw.items()}
    remainder = total - sum(counts.values())
    fracs = sorted(pcts.keys(), key=lambda k: (raw[k] - counts[k]), reverse=True)
    i = 0
    while remainder > 0:
        counts[fracs[i % len(fracs)]] += 1
        remainder -= 1
        i += 1
    return counts


def _hero_slots(total_scenes: int, n: int) -> list[int]:
    if n <= 0 or total_scenes <= 0:
        return []
    if n >= total_scenes:
        return list(range(1, total_scenes + 1))
    if n == 1:
        return [1]
    slots = {1, total_scenes}
    if n > 2:
        inner = n - 2
        for i in range(1, inner + 1):
            pos = 1 + round(i * (total_scenes - 1) / (inner + 1))
            slots.add(int(pos))
    ordered = sorted(slots)
    while len(ordered) < n:
        best = None
        best_gap = -1
        for idx in range(len(ordered) - 1):
            gap = ordered[idx + 1] - ordered[idx]
            if gap > best_gap:
                best_gap = gap
                best = idx
        if best is None or best_gap <= 1:
            for cand in range(1, total_scenes + 1):
                if cand not in ordered:
                    ordered.append(cand)
                    ordered.sort()
                    if len(ordered) >= n:
                        break
            break
        mid = ordered[best] + best_gap // 2
        if mid not in slots:
            ordered.insert(best + 1, mid)
            slots.add(mid)
        else:
            for cand in range(1, total_scenes + 1):
                if cand not in slots:
                    ordered.append(cand)
                    slots.add(cand)
                    ordered.sort()
                    break
    return sorted(ordered)[:n]


def build_shotlist_plan(
    total_scenes: int,
    profile: str = DEFAULT_PRODUCTION_MIX,
    *,
    no_ai_shots: bool = False,
) -> list[dict[str, Any]]:
    """Build a deterministic shotlist plan with asset_source per scene.

    asset_source: ai | motion | broll_archive
    """
    if total_scenes <= 0:
        raise ValueError("total_scenes must be > 0")
    mix = get_production_mix(profile)

    if no_ai_shots:
        # redistribute AI budget proportionally across motion and broll
        motion_share = mix["motion_pct"]
        broll_share = mix["broll_archive_pct"]
        denom = max(motion_share + broll_share, 1)
        pcts = {
            "motion": round(100 * motion_share / denom),
            "broll_archive": 100 - round(100 * motion_share / denom),
        }
        counts = _round_counts(total_scenes, pcts)
        motion_target = counts.get("motion", 0)
        skeleton_plan: list[dict[str, Any]] = []
        for scene in range(1, total_scenes + 1):
            source = "motion" if scene <= motion_target else "broll_archive"
            skeleton_plan.append({"scene": scene, "asset_source": source, "role": "skeleton"})
        return skeleton_plan

    pcts = {
        "ai": mix["ai_video_pct"],
        "motion": mix["motion_pct"],
        "broll_archive": mix["broll_archive_pct"],
    }
    counts = _round_counts(total_scenes, pcts)
    ai_slots = set(_hero_slots(total_scenes, counts["ai"]))

    plan: list[dict[str, Any]] = []
    for scene in range(1, total_scenes + 1):
        if scene in ai_slots:
            plan.append({"scene": scene, "asset_source": "ai", "role": "hero"})
        else:
            plan.append({"scene": scene, "asset_source": "broll_archive", "role": "support"})

    non_ai_indices = [i for i, item in enumerate(plan) if item["asset_source"] != "ai"]
    motion_n = counts["motion"]
    if motion_n > 0 and non_ai_indices:
        for k in range(motion_n):
            idx = non_ai_indices[round(k * (len(non_ai_indices) - 1) / max(motion_n - 1, 1))]
            plan[idx]["asset_source"] = "motion"
            plan[idx]["role"] = "explainer"

    current_motion = [i for i, item in enumerate(plan) if item["asset_source"] == "motion"]
    if len(current_motion) > motion_n:
        for i in current_motion[motion_n:]:
            plan[i]["asset_source"] = "broll_archive"
            plan[i]["role"] = "support"
    elif len(current_motion) < motion_n:
        for i in non_ai_indices:
            if plan[i]["asset_source"] == "broll_archive":
                plan[i]["asset_source"] = "motion"
                plan[i]["role"] = "explainer"
                if sum(1 for it in plan if it["asset_source"] == "motion") >= motion_n:
                    break

    return plan
