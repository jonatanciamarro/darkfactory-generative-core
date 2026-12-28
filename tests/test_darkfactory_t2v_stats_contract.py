
from src.video.darkfactory_t2v import DarkFactoryT2VDirector


def test_get_stats_returns_typed_model() -> None:
    d = DarkFactoryT2VDirector()
    stats = d.get_stats()
    assert type(stats).__name__ == "DarkFactoryT2VStats"
    assert stats.total_scenes == 0
    assert stats["pending_shots"] == 0
