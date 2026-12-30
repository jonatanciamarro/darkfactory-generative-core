"""Production mix contract for DarkFactory episodes.

Defines explicit AI-video/motion/broll-archive budgets so an episode can be
planned and rendered under quota constraints (skeleton-first).
"""

from __future__ import annotations

from typing import Any

DEFAULT_PRODUCTION_MIX = "hybrid_25_40_35"

# Percentages of final episode timeline budget.
PRODUCTION_MIX_PROFILES: dict[str, dict[str, Any]] = {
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
