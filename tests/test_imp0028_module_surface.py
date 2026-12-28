"""IMP-0028: __all__ must not advertise src-unwired test-only video modules."""

from src.video import __all__ as video_all


def test_video_all_excludes_unwired_library_modules() -> None:
    # These modules exist but have no src/ consumer; keep as libraries, not public surface.
    for name in ("cinematography_dop", "color_psychology", "shot_cards"):
        assert name not in video_all, f"{name} should not be advertised in src.video.__all__"


def test_unwired_library_modules_remain_importable() -> None:
    from src.video import cinematography_dop, color_psychology, shot_cards

    assert cinematography_dop is not None
    assert color_psychology is not None
    assert shot_cards is not None
