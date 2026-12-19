"""Branding asset sizing (YouTube, Facebook, TikTok) and animated logo intro generator."""

from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .config import find_repo_root, load_cast_config, load_series_config


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/impact.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _write_stereo_wav(path: Path, samples: np.ndarray, sample_rate: int = 48000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _synthesize_intro_sting_wav(
    out_wav: Path,
    duration_sec: float = 3.2,
    sample_rate: int = 48000,
) -> Path:
    """Synthesize a crisp punchy sitcom neon-sting (sub drop + chord swell + sparkle)."""
    n = int(duration_sec * sample_rate)
    t = np.linspace(0.0, duration_sec, num=n, endpoint=False)

    # 1. Punchy low-end kick/whoosh drop (0.0s -> 0.5s)
    whoosh_env = np.exp(-t * 5.5) * np.clip(t / 0.04, 0.0, 1.0)
    sweep_f = 180.0 * np.exp(-t * 4.0) + 48.0
    sub_hit = np.sin(2.0 * np.pi * np.cumsum(sweep_f) / sample_rate) * whoosh_env * 0.55

    # 2. Bright 4-note sitcom chime arpeggio (C5 - E5 - G5 - B5) starting at 0.35s
    notes = [(0.35, 523.25), (0.58, 659.25), (0.82, 783.99), (1.08, 987.77)]
    chime = np.zeros(n, dtype=np.float32)
    for start_t, freq in notes:
        dt = np.maximum(0.0, t - start_t)
        mask = (t >= start_t).astype(np.float32)
        env = np.exp(-dt * 3.2) * np.clip(dt / 0.015, 0.0, 1.0) * mask
        tone = (
            0.65 * np.sin(2.0 * np.pi * freq * dt)
            + 0.25 * np.sin(2.0 * np.pi * (freq * 2.0) * dt)
            + 0.10 * np.sin(2.0 * np.pi * (freq * 0.5) * dt)
        )
        chime += tone * env * 0.24

    # 3. Warm pad swell + clean tail fade
    pad_env = np.clip((t - 0.8) / 0.6, 0.0, 1.0) * np.exp(-np.maximum(0.0, t - 1.6) * 2.4)
    pad = (
        0.5 * np.sin(2.0 * np.pi * 261.63 * t)
        + 0.3 * np.sin(2.0 * np.pi * 392.00 * t)
    ) * pad_env * 0.18

    mono = sub_hit + chime + pad
    fade_out = int(0.25 * sample_rate)
    mono[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    # Slight stereo shimmer
    left = mono
    right = np.roll(mono, int(0.008 * sample_rate))
    stereo = np.stack([left, right], axis=1).astype(np.float32)
    _write_stereo_wav(out_wav, stereo, sample_rate)
    return out_wav


def generate_social_branding_assets(root: Path | None = None) -> dict[str, Path]:
    """Create platform-ready profile icon, YouTube banner (2560x1440), and FB cover (1640x624)."""
    repo = find_repo_root(root)
    branding_dir = repo / "assets" / "branding"
    branding_dir.mkdir(parents=True, exist_ok=True)

    logo_master = branding_dir / "logo_master.png"
    banner_master = branding_dir / "banner_master.png"
    outputs: dict[str, Path] = {}

    if logo_master.exists():
        with Image.open(logo_master) as img:
            profile = ImageOps.fit(
                img.convert("RGB"), (1080, 1080), method=Image.Resampling.LANCZOS
            )
        profile_path = branding_dir / "logo_profile_1080x1080.png"
        profile.save(profile_path, format="PNG")
        outputs["profile"] = profile_path

    if banner_master.exists():
        with Image.open(banner_master) as src:
            rgb = src.convert("RGB")

            # YouTube Banner: 2560x1440 total; Desktop/Mobile safe area is strictly 1546x423
            yt_bg = ImageOps.fit(rgb, (2560, 1440), method=Image.Resampling.LANCZOS)
            yt_bg = yt_bg.filter(ImageFilter.GaussianBlur(radius=28))
            dim = Image.new("RGBA", (2560, 1440), (8, 12, 22, 150))
            yt_canvas = Image.alpha_composite(yt_bg.convert("RGBA"), dim).convert("RGB")

            # Desktop horizontal strip band (2560x423) subtle accent bar
            draw_yt = ImageDraw.Draw(yt_canvas)
            safe_x0 = (2560 - 1546) // 2  # 507
            safe_y0 = (1440 - 423) // 2  # 508
            safe_h = 423
            draw_yt.rectangle(
                [0, safe_y0, 2560, safe_y0 + safe_h],
                fill=(13, 19, 34),
            )
            draw_yt.line([(0, safe_y0), (2560, safe_y0)], fill=(37, 99, 235), width=4)
            draw_yt.line(
                [(0, safe_y0 + safe_h), (2560, safe_y0 + safe_h)],
                fill=(250, 204, 21),
                width=4,
            )

            # Left inside safe zone: Logo emblem (340x340)
            if logo_master.exists():
                with Image.open(logo_master) as lm:
                    l_tile = ImageOps.fit(
                        lm.convert("RGB"), (340, 340), method=Image.Resampling.LANCZOS
                    )
                l_mask = Image.new("L", (340, 340), 0)
                ImageDraw.Draw(l_mask).rounded_rectangle([0, 0, 340, 340], radius=56, fill=255)
                yt_canvas.paste(l_tile, (safe_x0 + 28, safe_y0 + 42), l_mask)
                draw_yt = ImageDraw.Draw(yt_canvas)

            # Center inside safe zone: Crisp title + daily cadence badge
            title_f = _load_font(86, bold=True)
            sub_f = _load_font(30, bold=True)
            draw_yt.text(
                (safe_x0 + 408, safe_y0 + 135),
                "THE4(FOUR)",
                fill=(255, 255, 255),
                font=title_f,
                anchor="lm",
            )
            draw_yt.text(
                (safe_x0 + 410, safe_y0 + 225),
                "FOUR ROOMMATES. ONE DAILY BAD IDEA.",
                fill=(203, 213, 225),
                font=sub_f,
                anchor="lm",
            )
            draw_yt.rounded_rectangle(
                [safe_x0 + 410, safe_y0 + 266, safe_x0 + 910, safe_y0 + 324],
                radius=18,
                fill=(220, 38, 38),
            )
            draw_yt.text(
                (safe_x0 + 660, safe_y0 + 295),
                "NEW EPISODES EVERY DAY",
                fill=(255, 255, 255),
                font=_load_font(28, bold=True),
                anchor="mm",
            )

            # Right inside safe zone: 4-cast portrait strip fitting cleanly in 423px height
            cast_keys = ("mubz", "kael", "zuri", "bode")
            strip_x = safe_x0 + 955
            tile_w, tile_h = 132, 340
            for idx, key in enumerate(cast_keys):
                p_file = repo / "assets" / "characters" / f"{key}.png"
                if not p_file.exists():
                    continue
                with Image.open(p_file) as pf:
                    crop_tile = ImageOps.fit(
                        pf.convert("RGB"),
                        (tile_w, tile_h),
                        method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.2),
                    )
                tx = strip_x + idx * (tile_w + 12)
                ty = safe_y0 + 42
                yt_canvas.paste(crop_tile, (tx, ty))
                draw_yt = ImageDraw.Draw(yt_canvas)
                draw_yt.rectangle(
                    [tx, ty, tx + tile_w, ty + tile_h], outline=(250, 204, 21), width=3
                )

            yt_path = branding_dir / "banner_youtube_2560x1440.png"
            yt_canvas.save(yt_path, format="PNG")
            outputs["youtube_banner"] = yt_path

            # Facebook Cover Photo: 1640x624 (2x 820x312 ratio, centered on neon sign + faces)
            fb_w, fb_h = 1640, 624
            fb_fit = ImageOps.fit(
                rgb,
                (fb_w, fb_h),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.36),
            )
            fb_path = branding_dir / "banner_facebook_1640x624.png"
            fb_fit.save(fb_path, format="PNG")
            outputs["facebook_banner"] = fb_path

    return outputs


def _render_intro_frames(
    frames_dir: Path,
    width: int,
    height: int,
    fps: int,
    duration_sec: float,
    logo_path: Path | None,
    cast_colors: list[tuple[int, int, int]],
    tagline: str,
) -> int:
    frames_dir.mkdir(parents=True, exist_ok=True)
    total_frames = int(round(duration_sec * fps))
    vertical = height > width

    logo_img: Image.Image | None = None
    if logo_path is not None and logo_path.exists():
        with Image.open(logo_path) as im:
            logo_img = im.convert("RGBA")

    title_font = _load_font(86 if not vertical else 76, bold=True)
    sub_font = _load_font(30 if not vertical else 28, bold=False)

    for idx in range(total_frames):
        p = idx / max(1, total_frames - 1)
        canvas = Image.new("RGB", (width, height), (9, 13, 24))
        draw = ImageDraw.Draw(canvas)

        # Animated 4-color neon streaks sweeping across top and bottom
        streak_progress = min(1.0, p / 0.38)
        eased_streak = 1.0 - (1.0 - streak_progress) ** 3
        seg_w = (width * eased_streak) / max(1, len(cast_colors))
        for c_idx, col in enumerate(cast_colors):
            x0 = int(c_idx * seg_w)
            x1 = int((c_idx + 1) * seg_w)
            draw.rectangle([x0, 0, x1, 14], fill=col)
            draw.rectangle([width - x1, height - 14, width - x0, height], fill=col)

        # Subtle pulsing concentric glow rings in center
        pulse = 0.5 + 0.5 * math.sin(p * math.pi * 2.0)
        ring_r = int((min(width, height) * 0.28) * (0.85 + 0.2 * eased_streak))
        ring_col = (
            int(37 + 40 * pulse),
            int(99 + 40 * pulse),
            int(235),
        )
        draw.ellipse(
            [
                width // 2 - ring_r,
                height // 2 - ring_r - 36,
                width // 2 + ring_r,
                height // 2 + ring_r - 36,
            ],
            outline=ring_col,
            width=4,
        )

        # Animated pop-in logo emblem
        pop_p = min(1.0, max(0.0, (p - 0.08) / 0.32))
        pop_scale = 0.55 + 0.45 * (1.0 - (1.0 - pop_p) ** 3) + 0.04 * math.sin(pop_p * math.pi)
        base_size = int(min(width, height) * (0.44 if not vertical else 0.52))
        cur_size = max(48, int(base_size * pop_scale))

        if logo_img is not None:
            resized = logo_img.resize((cur_size, cur_size), Image.Resampling.LANCZOS)
            # Rounded mask so dark square corners blend smoothly
            mask = Image.new("L", (cur_size, cur_size), 0)
            mdraw = ImageDraw.Draw(mask)
            mdraw.rounded_rectangle([0, 0, cur_size, cur_size], radius=cur_size // 5, fill=255)
            lx = (width - cur_size) // 2
            ly = (height - cur_size) // 2 - (48 if not vertical else 72)
            canvas.paste(resized, (lx, ly), mask)
            draw = ImageDraw.Draw(canvas)
        else:
            draw.text(
                (width // 2, height // 2 - 40),
                "THE4(FOUR)",
                fill=(250, 204, 21),
                font=title_font,
                anchor="mm",
            )

        # Tagline slide/fade in after 0.35
        if p >= 0.32:
            alpha_p = min(1.0, (p - 0.32) / 0.25)
            txt_col = (
                int(226 * alpha_p),
                int(232 * alpha_p),
                int(240 * alpha_p),
            )
            ty = (height // 2) + (cur_size // 2) + (18 if not vertical else 24)
            draw.text((width // 2, ty), tagline.upper(), fill=txt_col, font=sub_font, anchor="mm")

        # Final 0.35s clean fade-to-dark
        if p > 0.86:
            fade = (1.0 - p) / 0.14
            canvas = Image.eval(canvas, lambda v: int(v * max(0.0, fade)))

        canvas.save(frames_dir / f"frame_{idx:04d}.png", format="PNG")

    return total_frames


def generate_animated_intro(
    root: Path | None = None,
    duration_sec: float = 3.2,
    encoder: str = "libx264",
) -> dict[str, Path]:
    """Build 16:9 and 9:16 animated logo intro MP4 clips with synthesized sound sting."""
    repo = find_repo_root(root)
    series_cfg = load_series_config(repo)
    cast_cfg = load_cast_config(repo)
    branding_dir = repo / "assets" / "branding"
    branding_dir.mkdir(parents=True, exist_ok=True)

    logo_path = branding_dir / "logo_master.png"
    if not logo_path.exists():
        logo_path = None

    cast_colors = [
        tuple(int(c.accent_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
        for c in cast_cfg.characters.values()
    ]
    tagline = series_cfg.series.tagline or "Four roommates. One daily bad idea."
    fps = series_cfg.video.fps

    sting_wav = branding_dir / "intro_sting.wav"
    _synthesize_intro_sting_wav(sting_wav, duration_sec=duration_sec, sample_rate=48000)

    outputs: dict[str, Path] = {"sting_wav": sting_wav}
    profiles = [
        ("intro_16x9", series_cfg.video.horizontal.width, series_cfg.video.horizontal.height),
        ("intro_9x16", series_cfg.video.vertical.width, series_cfg.video.vertical.height),
    ]

    for name, w, h in profiles:
        frames_dir = branding_dir / f"_tmp_{name}"
        _render_intro_frames(
            frames_dir=frames_dir,
            width=w,
            height=h,
            fps=fps,
            duration_sec=duration_sec,
            logo_path=logo_path,
            cast_colors=cast_colors,
            tagline=tagline,
        )
        out_mp4 = branding_dir / f"{name}.mp4"
        enc_flags = (
            ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "18", "-pix_fmt", "yuv420p"]
            if encoder == "h264_nvenc"
            else ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"]
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                str(frames_dir / "frame_%04d.png"),
                "-i",
                str(sting_wav),
                "-filter_complex",
                f"[1:a]aresample=48000,loudnorm=I={series_cfg.audio.loudnorm_target_i}:TP=-1.5:LRA=11[aout]",
                "-map",
                "0:v",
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
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for p in frames_dir.glob("*.png"):
            p.unlink()
        frames_dir.rmdir()
        outputs[name] = out_mp4

    return outputs
