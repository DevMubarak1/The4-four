"""Platform metadata generator for YouTube, Facebook, and TikTok."""

from __future__ import annotations

from pathlib import Path

from .config import find_repo_root, load_episode_script, load_series_config


def _format_mmss(seconds: float) -> str:
    mins, secs = divmod(int(round(seconds)), 60)
    return f"{mins:02d}:{secs:02d}"


def generate_platform_metadata(
    episode_ref: str,
    scene_timestamps: list[tuple[str, float]] | None = None,
    root: Path | None = None,
) -> Path:
    """Create ready-to-copy metadata files in episodes/epXXX/out/metadata/."""
    repo = find_repo_root(root)
    series_cfg = load_series_config(repo)
    ep_dir, script = load_episode_script(episode_ref, repo)

    meta_dir = ep_dir / "out" / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)

    yt_cfg = series_cfg.platforms.get("youtube", {})
    fb_cfg = series_cfg.platforms.get("facebook", {})
    tt_cfg = series_cfg.platforms.get("tiktok", {})

    merged_tags = " ".join(dict.fromkeys([*script.tags, *yt_cfg.get("default_hashtags", [])]))
    chapters = ""
    if scene_timestamps:
        chapter_lines = [f"{_format_mmss(ts)} - {label}" for label, ts in scene_timestamps]
        chapters = "\nChapters:\n" + "\n".join(chapter_lines) + "\n"

    tomorrow_line = (
        script.tomorrow_tease
        if script.tomorrow_tease.lower().startswith("tomorrow")
        else f"Tomorrow: {script.tomorrow_tease}"
    ) if script.tomorrow_tease else ""

    # 1. YouTube
    suffix = yt_cfg.get("title_suffix", "| The4(four)")
    yt_title = f"{script.hook_title} {suffix} Ep. {script.episode:02d}"
    yt_body = "\n".join(
        [
            f"TITLE: {yt_title}",
            f"PLAYLIST: {yt_cfg.get('playlist', 'The4(four) — Season 1')}",
            "AI DISCLOSURE: YES (Check 'Altered or synthetic content' in YouTube Studio)",
            "",
            "DESCRIPTION:",
            script.logline,
            chapters.rstrip(),
            "",
            tomorrow_line,
            "",
            "Meet The 4: Mubz (Schemer) • Kael (Skeptic) • Zuri (Fixer) • Bode (Wildcard)",
            "",
            merged_tags,
        ]
    ).strip()
    (meta_dir / "youtube.txt").write_text(yt_body + "\n", encoding="utf-8")

    # 1.5 YouTube Shorts (Clip 1 funneling back to the full episode)
    shorts_sections: list[str] = [
        "AI DISCLOSURE: YES (Check 'Altered or synthetic content' in YouTube Studio)",
        f"RELATED VIDEO: Link to Full Episode {script.episode:02d} ('{script.title}')",
        "RECOMMENDED SCHEDULE: Same day at 2:00 PM WAT (5 hours after 9:00 AM full episode)",
        "",
    ]
    for idx, clip in enumerate(script.clips, start=1):
        short_title = f"{clip.hook_caption} #Shorts #The4Four #AIComedy"
        if len(short_title) > 95:
            short_title = f"{clip.title} #Shorts #The4Four"
        tag_label = "PRIMARY SHORT" if idx == 1 else f"BONUS SHORT {idx}"
        shorts_sections.extend(
            [
                f"=== {tag_label} ({clip.id.upper()}): {clip.title} ===",
                f"FILE: {script.episode_id}_{clip.id}_9x16.mp4",
                f"TITLE: {short_title}",
                (
                    f"DESCRIPTION: Full Episode {script.episode:02d} ('{script.title}') is live "
                    f"on The4(four)! Watch the full episode via the Related Video link.\n\n"
                    f"#Shorts #The4Four #AIComedy #AnimatedSitcom"
                ),
                (
                    f"PINNED COMMENT: Watch Full Episode {script.episode:02d} right now on "
                    "our channel -> 'The4(four)'!"
                ),
                "",
            ]
        )
    (meta_dir / "youtube_shorts.txt").write_text("\n".join(shorts_sections), encoding="utf-8")

    # 2. Facebook
    fb_tags = " ".join(dict.fromkeys([*script.tags, *fb_cfg.get("default_hashtags", [])]))
    fb_body = "\n".join(
        [
            "UPLOAD MODE: Native Video Upload (Do NOT paste a YouTube link)",
            "AI DISCLOSURE: Enable Meta AI-generated content label if prompted",
            "",
            f"POST TITLE: {script.hook_title} (Ep. {script.episode:02d})",
            "",
            "CAPTION:",
            f"{script.logline}",
            "",
            "Which one of The 4 is right here — Mubz, Kael, Zuri, or Bode? Drop your vote below.",
            tomorrow_line,
            "",
            fb_tags,
        ]
    ).strip()
    (meta_dir / "facebook.txt").write_text(fb_body + "\n", encoding="utf-8")

    # 3. TikTok clips (+ Shorts/Reels)
    tt_tags = " ".join(dict.fromkeys([*tt_cfg.get("default_hashtags", []), *script.tags]))
    tt_sections: list[str] = [
        "AI DISCLOSURE: Toggle ON 'AI-generated' label on every upload",
        "POSTING SPACING: Space clips 4-6 hours apart",
        "",
    ]
    for clip in script.clips:
        tt_sections.extend(
            [
                f"=== {clip.id.upper()}: {clip.title} ===",
                f"FILE: {script.episode_id}_{clip.id}_9x16.mp4",
                (
                    f"CAPTION: {clip.hook_caption} Full Episode {script.episode:02d} is live on "
                    f"YouTube & Facebook ('The4(four)'). {tt_tags}"
                ),
                (
                    f"PINNED COMMENT: Full Ep. {script.episode:02d} ('{script.title}') is out now "
                    "— search The4(four) on YouTube/Facebook!"
                ),
                "",
            ]
        )
    (meta_dir / "tiktok_clips.txt").write_text("\n".join(tt_sections), encoding="utf-8")

    return meta_dir
