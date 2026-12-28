
from src.generate_pilot_audio import PilotAudioPipelineResult


def test_pilot_audio_pipeline_result_dict_compat() -> None:
    r = PilotAudioPipelineResult(voice='v', wav='a.wav', mp3='a.mp3', srt='a.srt', durations=[1.0])
    assert r.voice == 'v'
    assert r["mp3"] == 'a.mp3'
    assert r.get("srt") == 'a.srt'
