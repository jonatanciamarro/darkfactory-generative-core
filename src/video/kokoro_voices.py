"""Bootstrap e mapeamento de vozes Kokoro v1.0 (PT-BR) — IMP-0037.

O bundle ``voices.bin`` legado (v0.19) contém apenas vozes inglesas. As vozes
PT-BR (``pf_dora``, ``pm_alex``, ``pm_santa``) e o modelo multilíngue v1.0 são
baixados do release oficial ``model-files-v1.0`` do kokoro-onnx, com SHA-256
pinado. O download é único e verificável; em ambiente offline sem arquivos,
a função falha com erro explícito (não silencia para voz inglesa).
"""

from __future__ import annotations

import hashlib
import urllib.request
from collections.abc import Callable
from pathlib import Path

from src.video.code_video_contracts import (
    DEFAULT_KOKORO_VOICE,
    KOKORO_MODEL_FILENAME,
    KOKORO_MODEL_SHA256,
    KOKORO_MODEL_URL,
    KOKORO_VOICES_FILENAME,
    KOKORO_VOICES_SHA256,
    KOKORO_VOICES_URL,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = PROJECT_ROOT / "data" / "models" / "kokoro"

Downloader = Callable[[str, Path], None]


class KokoroVoiceSetupError(RuntimeError):
    """Modelo/vozes Kokoro ausentes ou corrompidos."""


def sha256_file(path: Path, *, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_pinned(path: Path, expected_sha256: str) -> bool:
    """Confere existência e hash de um arquivo pinado."""
    try:
        return path.is_file() and sha256_file(path) == expected_sha256.lower()
    except OSError:
        return False


def _http_download(url: str, destination: Path) -> None:
    """Download streaming com arquivo temporário atômico."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_name(f"{destination.name}.tmp")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, tmp.open("wb") as out:
            while True:
                chunk = response.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
        tmp.replace(destination)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise KokoroVoiceSetupError(
            f"Falha no download de {url}: {exc}. "
            "Baixe manualmente ou use Edge-TTS como fallback."
        ) from exc


def ensure_pinned_file(
    path: Path,
    url: str,
    expected_sha256: str,
    *,
    downloader: Downloader | None = None,
) -> Path:
    """Garante que ``path`` existe com o hash esperado (baixa se preciso)."""
    if verify_pinned(path, expected_sha256):
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    active_downloader = downloader or _http_download
    try:
        active_downloader(url, path)
    except KokoroVoiceSetupError:
        raise
    except Exception as exc:
        raise KokoroVoiceSetupError(
            f"Downloader falhou para {path.name}: {exc}"
        ) from exc

    if not verify_pinned(path, expected_sha256):
        path.unlink(missing_ok=True)
        raise KokoroVoiceSetupError(
            f"Hash SHA-256 inválido para {path.name}; arquivo removido. "
            "Tente novamente ou verifique o download."
        )
    return path


def ensure_kokoro_v1(
    *,
    model_dir: Path | str | None = None,
    model_path: Path | str | None = None,
    voices_path: Path | str | None = None,
    downloader: Downloader | None = None,
) -> tuple[Path, Path]:
    """Garante modelo e vozes v1.0; retorna ``(modelo, voices.bin)``."""
    directory = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
    model = Path(model_path) if model_path else directory / KOKORO_MODEL_FILENAME
    voices = (
        Path(voices_path)
        if voices_path
        else directory / KOKORO_VOICES_FILENAME
    )
    ensure_pinned_file(
        model, KOKORO_MODEL_URL, KOKORO_MODEL_SHA256, downloader=downloader
    )
    ensure_pinned_file(
        voices, KOKORO_VOICES_URL, KOKORO_VOICES_SHA256, downloader=downloader
    )
    return model, voices


# Tabela de prefixos de voz Kokoro (primeira letra = idioma).
_VOICE_LANG_PREFIX: dict[str, str] = {
    "a": "en-us",
    "b": "en-gb",
    "e": "es",
    "f": "fr-fr",
    "h": "hi",
    "i": "it",
    "j": "ja",
    "p": "pt-br",
    "z": "zh",
}

_LANGUAGE_DEFAULT_VOICE: dict[str, str] = {
    "pt": "pf_dora",
    "en": "bm_george",
}


def lang_for_voice(voice: str) -> str:
    """Código de idioma do phonemizer a partir do ID da voz."""
    prefix = (voice or "").strip()[:1].lower()
    return _VOICE_LANG_PREFIX.get(prefix, "en-us")


def voice_for_language(language: str) -> str:
    """Voz Kokoro default para um idioma (pt-BR -> pf_dora)."""
    code = (language or "").strip().lower()
    base = code.split("-", 1)[0]
    return _LANGUAGE_DEFAULT_VOICE.get(base, DEFAULT_KOKORO_VOICE)
