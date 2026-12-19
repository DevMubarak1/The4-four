"""End-to-end FFmpeg + Pillow + audio smoke test inside an isolated temp repo."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from the4.branding import generate_animated_intro, generate_social_branding_assets
from the4.config import find_repo_root
from the4.metadata import generate_platform_metadata
from the4.script_tools import scaffold_episode
from the4.tts import render_episode_audio
from the4.video import build_episode_videos


def _ffprobe_dimensions(path: Path) -> tuple[int, int, bool]:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    streams = json.loads(res.stdout)["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in streams)
    return int(video["width"]), int(video["height"]), has_audio


def test_branding_and_intro_generation(tmp_path: Path) -> None:
    repo = find_repo_root()
    for folder in ("config", "templates"):
        shutil.copytree(repo / folder, tmp_path / folder)
    brand_dir = tmp_path / "assets" / "branding"
    brand_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (512, 512), (20, 30, 50)).save(brand_dir / "logo_master.png")
    Image.new("RGB", (1280, 720), (15, 25, 45)).save(brand_dir / "banner_master.png")

    social = generate_social_branding_assets(root=tmp_path)
    assert social["profile"].exists()
    assert social["youtube_banner"].exists()
    assert social["facebook_banner"].exists()
    with Image.open(social["youtube_banner"]) as yt_b:
        assert yt_b.size == (2560, 1440)
    with Image.open(social["facebook_banner"]) as fb_b:
        assert fb_b.size == (1640, 624)

    intro = generate_animated_intro(root=tmp_path, duration_sec=0.8, encoder="libx264")
    w16, h16, aud16 = _ffprobe_dimensions(intro["intro_16x9"])
    assert (w16, h16, aud16) == (1920, 1080, True)
    w9, h9, aud9 = _ffprobe_dimensions(intro["intro_9x16"])
    assert (w9, h9, aud9) == (1080, 1920, True)


def test_end_to_end_smoke_render(tmp_path: Path) -> None:
    repo = find_repo_root()
    for folder in ("config", "templates"):
        shutil.copytree(repo / folder, tmp_path / folder)
    for folder in ("assets/characters", "assets/backgrounds", "assets/audio", "models", "episodes"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)

    scaffold_episode(10, "Smoke Test Episode", root=tmp_path)

    audio_res = render_episode_audio("ep010", tts_engine="synth", root=tmp_path)
    assert audio_res.dialogue_wav.exists()
    assert audio_res.total_duration_sec > 2.0
    assert len(audio_res.timings) == 4

    artifacts = build_episode_videos(
        episode_ref="ep010",
        audio_result=audio_res,
        video_encoder="libx264",
        use_whisper=False,
        root=tmp_path,
    )
    assert artifacts.master_16x9.exists()
    w16, h16, has_aud16 = _ffprobe_dimensions(artifacts.master_16x9)
    assert (w16, h16, has_aud16) == (1920, 1080, True)

    assert len(artifacts.clips_9x16) == 1
    w9, h9, has_aud9 = _ffprobe_dimensions(artifacts.clips_9x16[0])
    assert (w9, h9, has_aud9) == (1080, 1920, True)

    assert artifacts.thumbnail_png.exists()
    with Image.open(artifacts.thumbnail_png) as thumb:
        assert thumb.size == (1280, 720)

    meta_dir = generate_platform_metadata(
        "ep010",
        scene_timestamps=[("Cold Open Hook", 0.0)],
        root=tmp_path,
    )
    assert (meta_dir / "youtube.txt").exists()
    assert (meta_dir / "youtube_shorts.txt").exists()
    assert (meta_dir / "facebook.txt").exists()
    assert (meta_dir / "tiktok_clips.txt").exists()
