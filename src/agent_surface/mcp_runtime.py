"""Runtime compartilhado dos MCP servers agent-native (ADR-028, Fatia 3).

Pequenas utilidades sem estado:

- :func:`run_with_timeout` — executa handler síncrono em thread daemon com
  timeout (a thread não bloqueia a saída do processo);
- :func:`mcp_timeout_seconds` — lê timeout de env var de forma tolerante;
- :func:`resolve_allowed_path` — confina paths de escrita a uma lista de
  raízes permitidas (usado pelo hardening do Google Flow MCP).
"""

from __future__ import annotations

import os
import queue
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from src.agent_surface.paths import PROJECT_ROOT, PathConfinementError


def mcp_timeout_seconds(env_var: str, default: float = 0.0) -> float:
    """Lê ``env_var`` como segundos; valores inválidos/ausentes usam ``default``."""
    raw = os.environ.get(env_var)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(0.0, value)


def run_with_timeout[T](
    func: Callable[..., T],
    timeout: float,
    *args: Any,
    **kwargs: Any,
) -> T:
    """Executa ``func``; levanta ``TimeoutError`` se exceder ``timeout``.

    ``timeout <= 0`` desabilita o limite (execução direta). Em timeout a
    thread remanescente é daemon e não impede o processo de encerrar.
    """
    if not timeout or timeout <= 0:
        return func(*args, **kwargs)

    box: queue.Queue[tuple[str, Any]] = queue.Queue(maxsize=1)

    def _worker() -> None:
        try:
            box.put(("ok", func(*args, **kwargs)))
        except BaseException as exc:  # noqa: BLE001 - repassado à thread chamadora
            box.put(("err", exc))

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()

    try:
        kind, value = box.get(timeout=timeout)
    except queue.Empty as exc:
        raise TimeoutError(f"operation exceeded {timeout:.0f}s timeout") from exc

    if kind == "err":
        raise value  # type: ignore[misc]
    return value  # type: ignore[no-any-return]


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def resolve_allowed_path(
    path: str | Path,
    *,
    allowed_roots: list[Path] | tuple[Path, ...],
    anchor: Path | None = None,
) -> Path:
    """Resolve ``path`` e exige que ele caia dentro de uma das raízes.

    Paths relativos são ancorados em ``anchor`` (default: raiz do projeto);
    paths absolutos são aceitos apenas se estiverem sob uma raiz permitida.
    """
    base = (anchor or PROJECT_ROOT).resolve()
    raw = Path(path)
    candidate = raw if raw.is_absolute() else base / raw
    resolved = candidate.resolve(strict=False)

    roots = [Path(root).resolve() for root in allowed_roots]
    if not any(_is_within(resolved, root) for root in roots):
        raise PathConfinementError(
            f"path {str(path)!r} is outside allowed roots: "
            + ", ".join(str(root) for root in roots)
        )
    return resolved
