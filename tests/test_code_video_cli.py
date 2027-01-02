"""CLI do Code Video Generator (IMP-0037)."""

from __future__ import annotations

import pytest

from src import generate_code_videos as cli


def test_scene_ids_selection() -> None:
    args = cli.build_parser().parse_args([])
    assert cli._scene_ids(args, 60) == []

    args = cli.build_parser().parse_args(["--scene", "7"])
    assert cli._scene_ids(args, 60) == [7]

    args = cli.build_parser().parse_args(["--scenes", "1, 3 ,5"])
    assert cli._scene_ids(args, 60) == [1, 3, 5]

    args = cli.build_parser().parse_args(["--teaser"])
    assert cli._scene_ids(args, 60) == [1, 2, 3]

    args = cli.build_parser().parse_args(["--limit-scenes", "4"])
    assert cli._scene_ids(args, 60) == [1, 2, 3, 4]

    args = cli.build_parser().parse_args(["--all"])
    assert cli._scene_ids(args, 3) == [1, 2, 3]


def test_list_scripts_lists_ep001(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli.main(["--list-scripts"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "ep001" in out.lower() or "EP001" in out


def test_dry_run_prompt_mode(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli.main(
        [
            "--prompt",
            "Mapa isometrico com linhas vermelhas",
            "--narration",
            "Uma frase.",
            "--duration",
            "8",
            "--dry-run",
            "--output-root",
            str(tmp_path / "out"),
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "dry-run" in out.lower()


def test_dry_run_script_scene(capsys: pytest.CaptureFixture[str]) -> None:
    rc = cli.main(
        [
            "--script",
            "data/scripts/ep001_chernobyl_ptbr_shotlist.json",
            "--scene",
            "1",
            "--dry-run",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "cena 1" in out


def test_missing_source_errors() -> None:
    with pytest.raises(SystemExit):
        cli.main([])
