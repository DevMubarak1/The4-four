"""Typer CLI for The4(four) open-source daily series pipeline."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from .branding import generate_animated_intro, generate_social_branding_assets
from .config import EpisodeScript, find_repo_root, load_episode_script, load_series_config
from .metadata import generate_platform_metadata
from .script_tools import export_prompt_pack, scaffold_episode, validate_episode
from .tts import AudioRenderResult, load_audio_manifest, render_episode_audio
from .video import build_episode_videos

app = typer.Typer(
    name="the4",
    help="The4(four) open-source daily AI character series production CLI.",
    no_args_is_help=True,
)
console = Console()


def _extract_scene_timestamps(
    script: EpisodeScript,
    audio_result: AudioRenderResult,
    intro_inserted_sec: float = 0.0,
    intro_split_sec: float = 0.0,
) -> list[tuple[str, float]]:
    seen_scenes: set[str] = set()
    scene_beats = {s.id: (s.beat or s.location) for s in script.scenes}
    chapters: list[tuple[str, float]] = []
    added_intro = False
    for t in audio_result.timings:
        if t.scene_id not in seen_scenes:
            seen_scenes.add(t.scene_id)
            ts = t.start_sec
            if intro_inserted_sec > 0:
                if intro_split_sec > 0 and ts >= intro_split_sec and not added_intro:
                    chapters.append(("The4(four) Intro", intro_split_sec))
                    added_intro = True
                if intro_split_sec == 0 or ts >= intro_split_sec:
                    ts += intro_inserted_sec
            chapters.append((scene_beats.get(t.scene_id, t.scene_id), ts))
    if intro_inserted_sec > 0 and intro_split_sec == 0:
        chapters.insert(0, ("The4(four) Intro", 0.0))
    return chapters


@app.command("init-episode")
def cmd_init_episode(
    episode: int = typer.Argument(..., help="Episode number (e.g. 4 creates episodes/ep004)"),
    title: str = typer.Option(..., "--title", "-t", help="Episode title"),
    overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite if script exists"),
) -> None:
    """Scaffold a new daily episode directory and script.yaml template."""
    ep_dir = scaffold_episode(episode_number=episode, title=title, overwrite=overwrite)
    console.print(f"[green]Scaffolded episode:[/green] {ep_dir / 'script.yaml'}")


@app.command("validate")
def cmd_validate(
    episode: str = typer.Argument(..., help="Episode ref (e.g. ep001 or 1)"),
) -> None:
    """Validate script structure, speakers, locations, TikTok clip ranges, and targets."""
    report = validate_episode(episode)
    console.print(
        f"[bold]{report.episode_id}[/bold]: {report.line_count} lines, "
        f"{report.word_count} words (~{report.estimated_duration_sec}s), "
        f"{report.clip_count} clip(s)"
    )
    for w in report.warnings:
        console.print(f"[yellow]WARNING:[/yellow] {w}")
    for err in report.errors:
        console.print(f"[red]ERROR:[/red] {err}")
    if not report.ok:
        raise typer.Exit(code=1)
    console.print("[green]Validation passed.[/green]")


@app.command("prompt-pack")
def cmd_prompt_pack(
    episode: str = typer.Argument(..., help="Episode ref (e.g. ep001 or 1)"),
) -> None:
    """Export ComfyUI / FLUX / Wan 2.1 / MuseTalk prompt sheet for an episode."""
    out_path = export_prompt_pack(episode)
    console.print(f"[green]Prompt pack written:[/green] {out_path}")


@app.command("render-audio")
def cmd_render_audio(
    episode: str = typer.Argument(..., help="Episode ref (e.g. ep001 or 1)"),
    tts_engine: str = typer.Option("auto", "--tts-engine", help="auto | kokoro | piper | synth"),
) -> None:
    """Synthesize per-line character dialogue and stitch the episode audio WAV."""
    result = render_episode_audio(episode_ref=episode, tts_engine=tts_engine)
    console.print(
        f"[green]Audio rendered[/green] ({result.engine_used}): "
        f"{result.dialogue_wav} ({result.total_duration_sec:.2f}s)"
    )


@app.command("build")
def cmd_build(
    episode: str = typer.Argument(..., help="Episode ref (e.g. ep001 or 1)"),
    tts_engine: str = typer.Option("auto", "--tts-engine", help="Used if audio not rendered yet"),
    encoder: str = typer.Option("auto", "--encoder", help="auto | h264_nvenc | libx264"),
    whisper: bool = typer.Option(
        False, "--whisper/--no-whisper", help="Use local faster-whisper alignment"
    ),
) -> None:
    """Build 16:9 master, 9:16 TikTok/Reels/Shorts clips, thumbnail, and metadata."""
    repo = find_repo_root()
    try:
        audio_result = load_audio_manifest(episode, repo)
        if not audio_result.dialogue_wav.exists():
            raise FileNotFoundError
    except FileNotFoundError:
        console.print("[cyan]Audio manifest missing; rendering dialogue audio first...[/cyan]")
        audio_result = render_episode_audio(episode, tts_engine=tts_engine, root=repo)

    _, script = load_episode_script(episode, repo)
    artifacts = build_episode_videos(
        episode_ref=episode,
        audio_result=audio_result,
        video_encoder=encoder,
        use_whisper=whisper,
        root=repo,
    )
    meta_dir = generate_platform_metadata(
        episode_ref=episode,
        scene_timestamps=_extract_scene_timestamps(
            script,
            audio_result,
            intro_inserted_sec=artifacts.intro_inserted_sec,
            intro_split_sec=artifacts.intro_split_sec,
        ),
        root=repo,
    )
    console.print(f"[green]16:9 Master ({artifacts.encoder_used}):[/green] {artifacts.master_16x9}")
    for clip in artifacts.clips_9x16:
        console.print(f"[green]9:16 Clip:[/green] {clip}")
    console.print(f"[green]Thumbnail:[/green] {artifacts.thumbnail_png}")
    console.print(f"[green]Metadata:[/green] {meta_dir}")


@app.command("produce")
def cmd_produce(
    episode: str = typer.Argument(..., help="Episode ref (e.g. ep001 or 1)"),
    tts_engine: str = typer.Option("auto", "--tts-engine", help="auto | kokoro | piper | synth"),
    encoder: str = typer.Option("auto", "--encoder", help="auto | h264_nvenc | libx264"),
    whisper: bool = typer.Option(
        False, "--whisper/--no-whisper", help="Use local faster-whisper alignment"
    ),
) -> None:
    """Run full pipeline: validate -> render-audio -> prompt-pack -> build -> metadata."""
    report = validate_episode(episode)
    if not report.ok:
        for err in report.errors:
            console.print(f"[red]ERROR:[/red] {err}")
        raise typer.Exit(code=1)

    repo = find_repo_root()
    prompts_path = export_prompt_pack(episode, repo)
    audio_result = render_episode_audio(episode, tts_engine=tts_engine, root=repo)
    _, script = load_episode_script(episode, repo)
    artifacts = build_episode_videos(
        episode_ref=episode,
        audio_result=audio_result,
        video_encoder=encoder,
        use_whisper=whisper,
        root=repo,
    )
    meta_dir = generate_platform_metadata(
        episode_ref=episode,
        scene_timestamps=_extract_scene_timestamps(
            script,
            audio_result,
            intro_inserted_sec=artifacts.intro_inserted_sec,
            intro_split_sec=artifacts.intro_split_sec,
        ),
        root=repo,
    )
    console.print(
        f"[green]Produced {report.episode_id}[/green] "
        f"({audio_result.engine_used}, {artifacts.encoder_used})"
    )
    console.print(f"  16:9 Master : {artifacts.master_16x9}")
    console.print(f"  9:16 Clips  : {len(artifacts.clips_9x16)} clip(s)")
    console.print(f"  Thumbnail   : {artifacts.thumbnail_png}")
    console.print(f"  Prompt Pack : {prompts_path}")
    console.print(f"  Metadata    : {meta_dir}")


@app.command("build-branding")
def cmd_build_branding(
    encoder: str = typer.Option("auto", "--encoder", help="auto | h264_nvenc | libx264"),
    duration: float = typer.Option(3.2, "--duration", help="Animated intro length in seconds"),
) -> None:
    """Build social profile/banner crops and animated 16:9 + 9:16 logo intro videos."""
    from .video import _pick_video_encoder

    social = generate_social_branding_assets()
    enc = _pick_video_encoder(encoder)
    intro = generate_animated_intro(duration_sec=duration, encoder=enc)
    for k, p in {**social, **intro}.items():
        console.print(f"[green]{k}:[/green] {p}")


@app.command("status")
def cmd_status() -> None:
    """Show production readiness across all episodes."""
    repo = find_repo_root()
    cfg = load_series_config(repo)
    episodes_dir = repo / "episodes"
    table = Table(title=f"{cfg.series.name} — Episode Production Status")
    table.add_column("Episode")
    table.add_column("Title")
    table.add_column("Words", justify="right")
    table.add_column("Clips", justify="right")
    table.add_column("Audio")
    table.add_column("16:9 Master")
    table.add_column("9:16 Built")

    for ep_dir in sorted(episodes_dir.glob("ep*")):
        if not (ep_dir / "script.yaml").exists():
            continue
        rep = validate_episode(ep_dir.name, repo)
        _, script = load_episode_script(ep_dir.name, repo)
        audio_wav = ep_dir / "audio" / f"{ep_dir.name}_dialogue.wav"
        master_mp4 = ep_dir / "out" / f"{ep_dir.name}_youtube_fb_16x9.mp4"
        out_dir = ep_dir / "out"
        audio_ok = "YES" if audio_wav.exists() else "-"
        master_ok = "YES" if master_mp4.exists() else "-"
        built_clips = (
            len(list(out_dir.glob(f"{ep_dir.name}_clip_*_9x16.mp4")))
            if out_dir.exists()
            else 0
        )
        table.add_row(
            ep_dir.name,
            script.title,
            str(rep.word_count),
            str(rep.clip_count),
            audio_ok,
            master_ok,
            f"{built_clips}/{rep.clip_count}",
        )

    console.print(table)
