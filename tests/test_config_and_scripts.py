"""Tests for series configuration, cast setup, and starter episode scripts."""

from __future__ import annotations

from pathlib import Path

from the4.config import find_repo_root, load_cast_config, load_series_config
from the4.script_tools import export_prompt_pack, scaffold_episode, validate_episode


def test_series_and_cast_config_load() -> None:
    repo = find_repo_root()
    series = load_series_config(repo)
    cast = load_cast_config(repo)

    assert series.series.name == "The4(four)"
    assert set(cast.characters.keys()) == {"mubz", "kael", "zuri", "bode"}
    assert "midnight_hq_living_room" in cast.locations


def test_starter_episodes_validate() -> None:
    repo = find_repo_root()
    for ep in ("ep001", "ep002", "ep003"):
        report = validate_episode(ep, repo)
        assert report.ok, f"{ep} failed validation: {report.errors}"
        assert report.clip_count >= 2
        assert report.line_count >= 15


def test_scaffold_and_prompt_pack_in_temp_repo(tmp_path: Path) -> None:
    import shutil

    for folder in ("config", "templates"):
        shutil.copytree(find_repo_root() / folder, tmp_path / folder)
    (tmp_path / "episodes").mkdir()

    ep_dir = scaffold_episode(99, "Test Automation Episode", root=tmp_path)
    assert (ep_dir / "script.yaml").exists()

    report = validate_episode("99", root=tmp_path)
    assert report.ok

    prompts_md = export_prompt_pack("ep099", root=tmp_path)
    assert prompts_md.exists()
    content = prompts_md.read_text(encoding="utf-8")
    assert "Mubz" in content
    assert "Kael" in content
