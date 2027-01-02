"""Confinamento canônico de caminhos ao workspace (ADR-028, Fatia 2/3).

Toda tool que recebe caminho do agente/MCP deve passar por
:func:`resolve_workspace_path` antes de tocar no disco. Caminhos absolutos
fora da raiz do projeto e travessias (``..``) que escapem do workspace são
rejeitados com :class:`PathConfinementError`.
"""

from __future__ import annotations

from pathlib import Path

# src/agent_surface/paths.py -> agent_surface -> src -> raiz do projeto
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class PathConfinementError(ValueError):
    """Caminho recebido escapa da raiz permitida do workspace."""


def workspace_root() -> Path:
    """Retorna a raiz canônica do workspace DarkFactory."""
    return PROJECT_ROOT


def resolve_workspace_path(
    path: str | Path,
    *,
    root: Path | None = None,
) -> Path:
    """Resolve ``path`` garantindo que ele permaneça dentro de ``root``.

    - Caminhos relativos são ancorados em ``root`` (default: raiz do projeto).
    - O caminho é normalizado com ``resolve(strict=False)``, então travessias
      como ``../../etc`` são detectadas mesmo que o alvo ainda não exista.
    - Não exige que o arquivo exista; quem chama decide a checagem de existência.
    """
    base = (root or PROJECT_ROOT).resolve()
    raw = Path(path)
    candidate = raw if raw.is_absolute() else base / raw
    resolved = candidate.resolve(strict=False)

    try:
        resolved.relative_to(base)
    except ValueError as exc:
        raise PathConfinementError(
            f"path {str(path)!r} escapes the allowed workspace root {base}"
        ) from exc

    return resolved
