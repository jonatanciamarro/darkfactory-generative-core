
from src.kokoro_fallback import KokoroNarrator, KokoroVoiceProfile


def test_map_instruct_returns_typed_profile() -> None:
    profile = KokoroNarrator.map_instruct_to_voice_profile("grim somber documentary")
    assert isinstance(profile, KokoroVoiceProfile)
    assert profile.voice == "bm_george"
    assert profile["voice"] == "bm_george"
    assert profile.get("edge_fallback") == "en-US-EricNeural"


def test_map_instruct_default_is_typed_profile() -> None:
    profile = KokoroNarrator.map_instruct_to_voice_profile("unknown tone")
    assert isinstance(profile, KokoroVoiceProfile)
    assert profile.voice == "bm_george"
    assert profile.matched_style == "Default cinematic documentary narrator"
