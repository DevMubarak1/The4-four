"""Episode scaffolding, script validation, and ComfyUI prompt-pack generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import (
    CastConfig,
    SeriesConfig,
    find_repo_root,
    load_cast_config,
    load_episode_script,
    load_series_config,
)


@dataclass
class ValidationReport:
    episode_id: str
    word_count: int
    line_count: int
    clip_count: int
    estimated_duration_sec: float
    errors: list[str]
    warnings: list[str]

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_episode(
    episode_ref: str,
    root: Path | None = None,
) -> ValidationReport:
    """Validate cast speakers, scene locations, clip line references, and pacing targets."""
    repo = find_repo_root(root)
    series_cfg: SeriesConfig = load_series_config(repo)
    cast_cfg: CastConfig = load_cast_config(repo)
    _, script = load_episode_script(episode_ref, repo)

    errors: list[str] = []
    warnings: list[str] = []
    seen_line_ids: set[str] = set()
    ordered_line_ids: list[str] = []
    total_words = 0

    for scene in script.scenes:
        if scene.location not in cast_cfg.locations:
            errors.append(f"Scene '{scene.id}' uses unknown location '{scene.location}'.")
        if not scene.lines:
            errors.append(f"Scene '{scene.id}' has no spoken lines.")
        for line in scene.lines:
            if line.id in seen_line_ids:
                errors.append(f"Duplicate line id '{line.id}'.")
            seen_line_ids.add(line.id)
            ordered_line_ids.append(line.id)
            if line.speaker not in cast_cfg.characters:
                errors.append(f"Line '{line.id}' uses unknown speaker '{line.speaker}'.")
            words = len(line.text.split())
            if words == 0:
                errors.append(f"Line '{line.id}' has empty text.")
            total_words += words

    index_map = {lid: idx for idx, lid in enumerate(ordered_line_ids)}
    for clip in script.clips:
        if not clip.line_ids:
            errors.append(f"Clip '{clip.id}' has no line_ids.")
            continue
        missing = [lid for lid in clip.line_ids if lid not in index_map]
        if missing:
            errors.append(f"Clip '{clip.id}' references unknown line_ids: {', '.join(missing)}.")
            continue
        indices = [index_map[lid] for lid in clip.line_ids]
        expected = list(range(indices[0], indices[0] + len(indices)))
        if indices != expected:
            errors.append(
                f"Clip '{clip.id}' line_ids must be contiguous and in playback order."
            )

    min_clips = int(series_cfg.platforms.get("tiktok", {}).get("clips_per_episode_min", 2))
    if len(script.clips) < min_clips:
        warnings.append(
            f"Only {len(script.clips)} TikTok clip(s) defined (target >= {min_clips})."
        )

    # Approximate conversational rate ~150 words/min (2.5 words/sec) + pauses
    est_sec = total_words / 2.5 + len(ordered_line_ids) * 0.16
    if total_words < series_cfg.series.word_count_target.min:
        warnings.append(
            f"Word count is {total_words} (target {series_cfg.series.word_count_target.min}-"
            f"{series_cfg.series.word_count_target.max} words for a 5-10 min daily episode)."
        )
    if not script.tomorrow_tease.strip():
        warnings.append("Missing 'tomorrow_tease' hook for daily binge retention.")

    return ValidationReport(
        episode_id=script.episode_id,
        word_count=total_words,
        line_count=len(ordered_line_ids),
        clip_count=len(script.clips),
        estimated_duration_sec=round(est_sec, 1),
        errors=errors,
        warnings=warnings,
    )


def scaffold_episode(
    episode_number: int,
    title: str,
    root: Path | None = None,
    overwrite: bool = False,
) -> Path:
    """Create episodes/epXXX/script.yaml and assets/ directory from the template."""
    repo = find_repo_root(root)
    ep_id = f"ep{episode_number:03d}"
    ep_dir = repo / "episodes" / ep_id
    script_path = ep_dir / "script.yaml"
    if script_path.exists() and not overwrite:
        raise FileExistsError(f"Episode already exists: {script_path}")

    template_path = repo / "templates" / "episode_script.template.yaml"
    with template_path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)

    data["episode"] = episode_number
    data["episode_id"] = ep_id
    data["title"] = title
    data["hook_title"] = title
    data["logline"] = f"Episode {episode_number}: {title} — Midnight HQ's latest bad idea."

    (ep_dir / "assets" / "shots").mkdir(parents=True, exist_ok=True)
    with script_path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False, allow_unicode=True)

    return ep_dir


def export_prompt_pack(episode_ref: str, root: Path | None = None) -> Path:
    """Generate a markdown prompt sheet for ComfyUI / FLUX / Wan 2.1 / MuseTalk."""
    repo = find_repo_root(root)
    cast = load_cast_config(repo)
    ep_dir, script = load_episode_script(episode_ref, repo)

    out_dir = ep_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "prompts.md"

    lines: list[str] = [
        f"# Prompt Pack — {script.episode_id.upper()}: {script.title}",
        "",
        "Drop generated shot files into `episodes/" + script.episode_id + "/assets/shots/`",
        "using `<shot_id>.png` (image) or `<shot_id>.mp4` (lip-sync/video clip).",
        "",
        "## 1. Reusable Cast & Set Prompts (Put in `assets/` once)",
        "",
    ]

    for key, char in cast.characters.items():
        char_file = repo / "assets" / "characters" / f"{key}.png"
        status = "FOUND" if char_file.exists() else "MISSING (procedural fallback active)"
        lines.append(f"- **`assets/characters/{key}.png`** [{status}]: {char.visual_prompt}")

    lines.append("")
    for key, loc in cast.locations.items():
        loc_file = repo / "assets" / "backgrounds" / f"{key}.png"
        status = "FOUND" if loc_file.exists() else "MISSING (procedural fallback active)"
        lines.append(f"- **`assets/backgrounds/{key}.png`** [{status}]: {loc.visual_prompt}")

    lines.extend(["", "## 2. Episode Scene & Shot Prompts", ""])
    for scene in script.scenes:
        loc_prompt = cast.locations.get(scene.location)
        loc_desc = loc_prompt.display_name if loc_prompt else scene.location
        lines.append(f"### {scene.id} — {scene.beat or loc_desc} (`{scene.location}`)")
        if scene.visual_prompt:
            lines.append(f"- **Scene Keyframe Prompt:** {scene.visual_prompt}")
        for line in scene.lines:
            shot_id = line.shot_id or line.id
            char = cast.characters.get(line.speaker)
            char_hint = char.display_name if char else line.speaker
            prompt = line.visual_prompt or (
                f"{char.visual_prompt}, {line.emotion} expression, speaking, {scene.location}"
                if char
                else line.text
            )
            lines.append(
                f"- `{shot_id}` (**{char_hint}**, `{line.emotion}`): {prompt}"
            )
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
