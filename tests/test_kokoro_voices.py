"""Kokoro v1.0 PT-BR voice bootstrap and language/voice mapping (IMP-0037)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from src.video import kokoro_voices
from src.video.kokoro_voices import (
    KokoroVoiceSetupError,
    ensure_kokoro_v1,
    ensure_pinned_file,
    lang_for_voice,
    voice_for_language,
)


def test_voice_and_language_mapping() -> None:
    assert voice_for_language("pt-BR") == "pf_dora"
    assert voice_for_language("pt") == "pf_dora"
    assert voice_for_language("en-GB") == "bm_george"
    assert lang_for_voice("pf_dora") == "pt-br"
    assert lang_for_voice("pm_alex") == "pt-br"
    assert lang_for_voice("bm_george") == "en-gb"
    assert lang_for_voice("af_sky") == "en-us"
    assert lang_for_voice("xx_unknown") == "en-us"


def test_ensure_pinned_file_downloads_when_missing(tmp_path: Path) -> None:
    target = tmp_path / "model.bin"
    payload = b"kokoro-bytes"
    expected = hashlib.sha256(payload).hexdigest()
    calls: list[str] = []

    def fake_download(url: str, dest: Path) -> None:
        calls.append(url)
        dest.write_bytes(payload)

    result = ensure_pinned_file(
        target, "https://example.invalid/model", expected, downloader=fake_download
    )
    assert result == target
    assert calls == ["https://example.invalid/model"]
    assert target.read_bytes() == payload

    # Second call: hash valido, nao baixa de novo.
    again = ensure_pinned_file(
        target, "https://example.invalid/model", expected, downloader=fake_download
    )
    assert again == target
    assert len(calls) == 1


def test_ensure_pinned_file_rejects_hash_mismatch(tmp_path: Path) -> None:
    target = tmp_path / "voices.bin"

    def bad_download(url: str, dest: Path) -> None:
        dest.write_bytes(b"corrupt")

    with pytest.raises(KokoroVoiceSetupError):
        ensure_pinned_file(
            target, "https://example.invalid/v", "0" * 64, downloader=bad_download
        )


def test_ensure_kokoro_v1_wires_both_pinned_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, str]] = []

    def fake_ensure(path: Path, url: str, sha: str, downloader=None) -> Path:
        calls.append((path.name, url))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"ok")
        return path

    monkeypatch.setattr(kokoro_voices, "ensure_pinned_file", fake_ensure)
    model, voices = ensure_kokoro_v1(model_dir=tmp_path)
    assert model.name == "kokoro-v1.0.onnx"
    assert voices.name == "voices-v1.0.bin"
    assert [name for name, _ in calls] == ["kokoro-v1.0.onnx", "voices-v1.0.bin"]
    assert all(url.startswith("https://") for _, url in calls)
