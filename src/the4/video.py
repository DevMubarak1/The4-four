"""FFmpeg 9.0 master video builder, 9:16 TikTok clipper, and audio loudness mixer."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .captions import align_words_with_whisper, build_ass_subtitles, filter_timings_for_clip
from .compositor import generate_thumbnail, render_shot_frame, resolve_shot_media
from .config import (
    CastConfig,
    EpisodeScript,
    find_repo_root,
    load_cast_config,
    load_episode_script,
    load_series_config,
)
from .tts import AudioRenderResult, LineTiming


@dataclass
class BuildArtifacts:
    episode_id: str
    master_16x9: Path
    clips_9x16: list[Path]
    thumbnail_png: Path
    captions_16x9_ass: Path
    encoder_used: str


def _pick_video_encoder(preferred: str = "auto") -> str:
    pref = (preferred or os.getenv("THE4_VIDEO_ENCODER", "auto")).lower()
    if pref in ("libx264", "h264_nvenc"):
        return pref
    # Probe h264_nvenc cleanly before committing to it
    probe = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=64x64:d=0.1:r=30",
            "-c:v",
            "h264_nvenc",
            "-f",
            "null",
            "-",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return "h264_nvenc" if probe.returncode == 0 else "libx264"


def _encoder_flags(encoder: str, crf: int, preset: str) -> list[str]:
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf), "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"]


def _find_bgm_file(repo_root: Path) -> Path | None:
    audio_dir = repo_root / "assets" / "audio"
    for ext in (".wav", ".mp3", ".m4a", ".flac"):
        candidate = audio_dir / f"bgm_lofi{ext}"
        if candidate.exists():
            return candidate
    return None


def _render_segment_mp4(
    timing: LineTiming,
    width: int,
    height: int,
    fps: int,
    encoder: str,
    crf: int,
    preset: str,
    out_seg: Path,
    script: EpisodeScript,
    cast: CastConfig,
    repo_root: Path,
    ep_dir: Path,
    segment_duration: float,
    hook_banner: str | None = None,
) -> Path:
    shot_kind, shot_path = resolve_shot_media(ep_dir, repo_root, timing)
    out_seg.parent.mkdir(parents=True, exist_ok=True)
    enc_flags = _encoder_flags(encoder, crf=crf, preset=preset)
    scale_vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps={fps},format=yuv420p"
    )

    if shot_kind == "video" and shot_path is not None:
        cmd = [
            "ffmpeg",
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(shot_path),
            "-t",
            f"{segment_duration:.4f}",
            "-an",
            "-vf",
            scale_vf,
            *enc_flags,
            str(out_seg),
        ]
    else:
        frame_png = out_seg.with_suffix(".png")
        render_shot_frame(
            out_png=frame_png,
            width=width,
            height=height,
            timing=timing,
            script=script,
            cast=cast,
            repo_root=repo_root,
            ep_dir=ep_dir,
            hook_banner=hook_banner,
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-framerate",
            str(fps),
            "-i",
            str(frame_png),
            "-t",
            f"{segment_duration:.4f}",
            "-an",
            "-vf",
            "setsar=1,format=yuv420p",
            *enc_flags,
            str(out_seg),
        ]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_seg


def _concat_and_mux(
    segments: list[Path],
    audio_wav: Path,
    ass_path: Path,
    out_mp4: Path,
    repo_root: Path,
    encoder: str,
    crf: int,
    preset: str,
    loudnorm_i: float,
    bgm_path: Path | None = None,
    bgm_volume_db: float = -24.0,
    audio_start_sec: float = 0.0,
    audio_duration_sec: float | None = None,
) -> Path:
    concat_txt = out_mp4.with_suffix(".concat.txt")
    lines = [f"file '{seg.resolve().as_posix()}'" for seg in segments]
    concat_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Relative forward-slash ASS path avoids Windows drive-letter ':' escaping pitfalls in FFmpeg
    rel_ass = ass_path.resolve().relative_to(repo_root.resolve()).as_posix()
    enc_flags = _encoder_flags(encoder, crf=crf, preset=preset)

    audio_input_args = ["-ss", f"{audio_start_sec:.4f}"]
    if audio_duration_sec is not None:
        audio_input_args.extend(["-t", f"{audio_duration_sec:.4f}"])
    audio_input_args.extend(["-i", str(audio_wav)])

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_txt),
        *audio_input_args,
    ]

    if bgm_path is not None:
        cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path)])
        filter_complex = (
            f"[0:v]ass={rel_ass}[vout];"
            f"[1:a]aresample=48000,loudnorm=I={loudnorm_i}:TP=-1.5:LRA=11[dlg];"
            f"[2:a]aresample=48000,volume={bgm_volume_db}dB[bgm];"
            "[dlg][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
        )
    else:
        filter_complex = (
            f"[0:v]ass={rel_ass}[vout];"
            f"[1:a]aresample=48000,loudnorm=I={loudnorm_i}:TP=-1.5:LRA=11[aout]"
        )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            *enc_flags,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(out_mp4),
        ]
    )

    subprocess.run(
        cmd,
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_mp4


def build_episode_videos(
    episode_ref: str,
    audio_result: AudioRenderResult,
    video_encoder: str = "auto",
    use_whisper: bool = False,
    root: Path | None = None,
) -> BuildArtifacts:
    """Render 16:9 master, 9:16 TikTok/Reels/Shorts clips, and 1280x720 thumbnail."""
    repo = find_repo_root(root)
    series_cfg = load_series_config(repo)
    cast_cfg = load_cast_config(repo)
    ep_dir, script = load_episode_script(episode_ref, repo)

    out_dir = ep_dir / "out"
    temp_dir = ep_dir / "temp"
    out_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    encoder = _pick_video_encoder(video_encoder)
    bgm_path = _find_bgm_file(repo)
    whisper_words = (
        align_words_with_whisper(
            audio_result.dialogue_wav,
            audio_result.timings,
            model_size=os.getenv("THE4_WHISPER_MODEL", "base.en"),
        )
        if use_whisper
        else None
    )

    # 1. Build 16:9 horizontal master (YouTube + Facebook)
    h_cfg = series_cfg.video.horizontal
    ass_16x9 = build_ass_subtitles(
        timings=audio_result.timings,
        out_ass=out_dir / f"{script.episode_id}_16x9.ass",
        play_res_x=h_cfg.width,
        play_res_y=h_cfg.height,
        style=series_cfg.video.caption_style,
        repo_root=repo,
        vertical=False,
        whisper_words=whisper_words,
    )

    seg_16x9: list[Path] = []
    timings = audio_result.timings
    for idx, timing in enumerate(timings):
        next_start = (
            timings[idx + 1].start_sec
            if idx + 1 < len(timings)
            else audio_result.total_duration_sec
        )
        seg_dur = max(0.2, next_start - timing.start_sec)
        seg_16x9.append(
            _render_segment_mp4(
                timing=timing,
                width=h_cfg.width,
                height=h_cfg.height,
                fps=series_cfg.video.fps,
                encoder=encoder,
                crf=h_cfg.crf,
                preset=h_cfg.preset,
                out_seg=temp_dir / "h" / f"{timing.line_id}.mp4",
                script=script,
                cast=cast_cfg,
                repo_root=repo,
                ep_dir=ep_dir,
                segment_duration=seg_dur,
            )
        )

    master_16x9 = out_dir / f"{script.episode_id}_youtube_fb_16x9.mp4"
    _concat_and_mux(
        segments=seg_16x9,
        audio_wav=audio_result.dialogue_wav,
        ass_path=ass_16x9,
        out_mp4=master_16x9,
        repo_root=repo,
        encoder=encoder,
        crf=h_cfg.crf,
        preset=h_cfg.preset,
        loudnorm_i=series_cfg.audio.loudnorm_target_i,
        bgm_path=bgm_path,
        bgm_volume_db=series_cfg.audio.bgm_volume_db,
    )

    # 2. Build 9:16 vertical clips (TikTok, YT Shorts, FB Reels)
    v_cfg = series_cfg.video.vertical
    clips_out: list[Path] = []
    for clip in script.clips:
        clip_timings, clip_start, clip_end = filter_timings_for_clip(
            script, timings, clip.line_ids
        )
        clip_ass = build_ass_subtitles(
            timings=clip_timings,
            out_ass=out_dir / f"{script.episode_id}_{clip.id}_9x16.ass",
            play_res_x=v_cfg.width,
            play_res_y=v_cfg.height,
            style=series_cfg.video.caption_style,
            repo_root=repo,
            vertical=True,
            time_offset_sec=clip_start,
            whisper_words=whisper_words,
        )

        clip_segs: list[Path] = []
        for idx, t in enumerate(clip_timings):
            if idx + 1 < len(clip_timings):
                seg_dur = max(0.2, clip_timings[idx + 1].start_sec - t.start_sec)
            else:
                seg_dur = max(0.2, clip_end - t.start_sec)
            clip_segs.append(
                _render_segment_mp4(
                    timing=t,
                    width=v_cfg.width,
                    height=v_cfg.height,
                    fps=series_cfg.video.fps,
                    encoder=encoder,
                    crf=v_cfg.crf,
                    preset=v_cfg.preset,
                    out_seg=temp_dir / "v" / clip.id / f"{t.line_id}.mp4",
                    script=script,
                    cast=cast_cfg,
                    repo_root=repo,
                    ep_dir=ep_dir,
                    segment_duration=seg_dur,
                    hook_banner=clip.hook_caption,
                )
            )

        clip_mp4 = out_dir / f"{script.episode_id}_{clip.id}_9x16.mp4"
        _concat_and_mux(
            segments=clip_segs,
            audio_wav=audio_result.dialogue_wav,
            ass_path=clip_ass,
            out_mp4=clip_mp4,
            repo_root=repo,
            encoder=encoder,
            crf=v_cfg.crf,
            preset=v_cfg.preset,
            loudnorm_i=series_cfg.audio.loudnorm_target_i,
            bgm_path=bgm_path,
            bgm_volume_db=series_cfg.audio.bgm_volume_db,
            audio_start_sec=clip_start,
            audio_duration_sec=max(0.5, clip_end - clip_start),
        )
        clips_out.append(clip_mp4)

    # 3. Thumbnail
    thumb_png = generate_thumbnail(
        out_png=out_dir / f"{script.episode_id}_thumbnail_1280x720.png",
        script=script,
        cast=cast_cfg,
        series_cfg=series_cfg,
        repo_root=repo,
    )

    return BuildArtifacts(
        episode_id=script.episode_id,
        master_16x9=master_16x9,
        clips_9x16=clips_out,
        thumbnail_png=thumb_png,
        captions_16x9_ass=ass_16x9,
        encoder_used=encoder,
    )
