"""Recovery checkpoints for the DarkFactory pilot pipeline (IMP-0015 / ADR-025).

Persists per-step completion state so a crashed or interrupted pipeline can be
resumed with ``--resume`` without re-running expensive steps (renders, vocal
warp). A checkpoint is only reused when the step *and* its relevant arguments
match, which makes re-execution idempotent by signature.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("darkfactory.pipeline_checkpoints")

_CHECKPOINT_VERSION = 1


class PipelineCheckpointStore:
    """JSON-backed store of per-step checkpoint entries."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._data: Dict[str, Any] = self._load()

    # ------------------------------------------------------------------ io
    def _load(self) -> Dict[str, Any]:
        if not self.path.is_file():
            return {"version": _CHECKPOINT_VERSION, "steps": {}}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Corrupted checkpoint file ignored (%s): %s", self.path, exc)
            return {"version": _CHECKPOINT_VERSION, "steps": {}}
        if not isinstance(raw, dict) or not isinstance(raw.get("steps"), dict):
            return {"version": _CHECKPOINT_VERSION, "steps": {}}
        return raw

    def _save(self) -> None:
        """Atomically persist the checkpoint file (tmp + replace)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = self.path.with_suffix(f".tmp.{os.getpid()}")
        tmp_file.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        tmp_file.replace(self.path)

    # ------------------------------------------------------------- signature
    @staticmethod
    def signature(
        step: str, extra_args: Optional[List[str]] = None, dry_run: bool = False
    ) -> str:
        """Stable short hash of the step and every input that changes its output."""
        payload = json.dumps(
            {"step": step, "args": extra_args or [], "dry_run": dry_run},
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    # ----------------------------------------------------------------- api
    def is_completed(self, step: str, signature: str) -> bool:
        entry = self._data["steps"].get(step)
        return bool(
            entry
            and entry.get("status") == "completed"
            and entry.get("signature") == signature
        )

    def mark_completed(
        self, step: str, signature: str, duration_sec: float = 0.0
    ) -> None:
        self._data["steps"][step] = {
            "status": "completed",
            "signature": signature,
            "duration_sec": round(duration_sec, 2),
            "error": "",
        }
        self._save()

    def mark_failed(self, step: str, signature: str, error: str = "") -> None:
        self._data["steps"][step] = {
            "status": "failed",
            "signature": signature,
            "duration_sec": 0.0,
            "error": str(error)[:500],
        }
        self._save()

    def completed_steps(self) -> List[str]:
        return sorted(
            step
            for step, entry in self._data["steps"].items()
            if entry.get("status") == "completed"
        )

    def reset(self) -> None:
        self._data = {"version": _CHECKPOINT_VERSION, "steps": {}}
        self._save()
