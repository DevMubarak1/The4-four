"""Typed configuration and episode script loaders for The4(four)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class DurationTarget(BaseModel):
    min: int = 300
    ideal: int = 420
    max: int = 900


class WordCountTarget(BaseModel):
    min: int = 750
    max: int = 1400


class SeriesInfo(BaseModel):
    name: str = "The4(four)"
    tagline: str = ""
    season: int = 1
    cadence: str = "daily"
    target_daily_duration_sec: DurationTarget = Field(default_factory=DurationTarget)
    word_count_target: WordCountTarget = Field(default_factory=WordCountTarget)


class AudioConfig(BaseModel):
    sample_rate: int = 24000
    default_pause_ms: int = 160
    scene_transition_pause_ms: int = 420
    loudnorm_target_i: float = -14.0
    bgm_volume_db: float = -24.0
    kokoro_model_path: str = "models/kokoro-v1.0.onnx"
    kokoro_voices_path: str = "models/voices-v1.0.bin"


class VideoProfile(BaseModel):
    width: int
    height: int
    crf: int = 20
    preset: str = "medium"


class CaptionStyle(BaseModel):
    font_name: str = "Arial"
    horizontal_font_size: int = 46
    vertical_font_size: int = 68
    primary_color: str = "&H00FFFFFF"
    highlight_color: str = "&H0000D4FF"
    outline_color: str = "&H00101010"


class VideoConfig(BaseModel):
    fps: int = 30
    horizontal: VideoProfile = Field(default_factory=lambda: VideoProfile(width=1920, height=1080))
    vertical: VideoProfile = Field(default_factory=lambda: VideoProfile(width=1080, height=1920))
    caption_style: CaptionStyle = Field(default_factory=CaptionStyle)


class SeriesConfig(BaseModel):
    series: SeriesInfo = Field(default_factory=SeriesInfo)
    audio: AudioConfig = Field(default_factory=AudioConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    platforms: dict[str, Any] = Field(default_factory=dict)


class CharacterTTS(BaseModel):
    kokoro_voice: str
    speed: float = 1.0
    lang: str = "en-us"
    synth_pitch_hz: int = 170


class CharacterSpec(BaseModel):
    display_name: str
    role: str
    archetype: str
    accent_color: str
    secondary_color: str
    badge: str
    visual_prompt: str
    tts: CharacterTTS


class LocationSpec(BaseModel):
    display_name: str
    visual_prompt: str


class CastConfig(BaseModel):
    characters: dict[str, CharacterSpec]
    locations: dict[str, LocationSpec]


class ScriptLine(BaseModel):
    id: str
    speaker: str
    emotion: str = "neutral"
    text: str
    shot_id: str | None = None
    visual_prompt: str | None = None
    pause_after_ms: int | None = None


class ScriptScene(BaseModel):
    id: str
    location: str
    beat: str = ""
    action: str = ""
    visual_prompt: str = ""
    lines: list[ScriptLine]


class ClipSpec(BaseModel):
    id: str
    title: str
    hook_caption: str
    line_ids: list[str]


class EpisodeScript(BaseModel):
    episode: int
    episode_id: str
    title: str
    hook_title: str
    logline: str
    thumbnail_text: str = ""
    tomorrow_tease: str = ""
    tags: list[str] = Field(default_factory=list)
    clips: list[ClipSpec] = Field(default_factory=list)
    scenes: list[ScriptScene]

    def all_lines(self) -> list[tuple[ScriptScene, ScriptLine]]:
        """Return every (scene, line) pair in playback order."""
        return [(scene, line) for scene in self.scenes for line in scene.lines]


def find_repo_root(start: Path | None = None) -> Path:
    """Walk upward from start (or cwd) until pyproject.toml or config/series.yaml is found."""
    cur = (start or Path.cwd()).resolve()
    for candidate in (cur, *cur.parents):
        if (candidate / "config" / "series.yaml").exists():
            return candidate
    raise FileNotFoundError(
        "Could not locate The4(four) repository root (missing config/series.yaml)."
    )


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data or {}


def load_series_config(root: Path | None = None) -> SeriesConfig:
    repo = find_repo_root(root)
    return SeriesConfig.model_validate(_load_yaml(repo / "config" / "series.yaml"))


def load_cast_config(root: Path | None = None) -> CastConfig:
    repo = find_repo_root(root)
    return CastConfig.model_validate(_load_yaml(repo / "config" / "characters.yaml"))


def resolve_episode_dir(episode_ref: str, root: Path | None = None) -> Path:
    """Accept 'ep001', '1', or a path to an episode directory."""
    repo = find_repo_root(root)
    candidate = Path(episode_ref)
    if candidate.exists() and candidate.is_dir():
        return candidate.resolve()
    if episode_ref.isdigit():
        ep_id = f"ep{int(episode_ref):03d}"
    else:
        ep_id = episode_ref
    return repo / "episodes" / ep_id


def load_episode_script(episode_ref: str, root: Path | None = None) -> tuple[Path, EpisodeScript]:
    ep_dir = resolve_episode_dir(episode_ref, root)
    script_path = ep_dir / "script.yaml"
    if not script_path.exists():
        raise FileNotFoundError(f"Episode script not found: {script_path}")
    return ep_dir, EpisodeScript.model_validate(_load_yaml(script_path))
