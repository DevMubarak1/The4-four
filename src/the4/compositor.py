"""Pillow scene compositor, asset resolver, and thumbnail generator for The4(four)."""

from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .config import CastConfig, CharacterSpec, EpisodeScript, SeriesConfig
from .tts import LineTiming

VIDEO_EXTS = (".mp4", ".mov", ".webm", ".mkv")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arial.ttf",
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


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def resolve_shot_media(
    ep_dir: Path,
    repo_root: Path,
    timing: LineTiming,
) -> tuple[str, Path | None]:
    """Return ('video', path) | ('image', path) | ('procedural', None)."""
    shots_dir = ep_dir / "assets" / "shots"
    for candidate_id in (timing.shot_id, timing.line_id):
        for ext in VIDEO_EXTS:
            p = shots_dir / f"{candidate_id}{ext}"
            if p.exists():
                return "video", p
        for ext in IMAGE_EXTS:
            p = shots_dir / f"{candidate_id}{ext}"
            if p.exists():
                return "image", p
    return "procedural", None


def _draw_stylized_avatar(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    radius: int,
    char: CharacterSpec,
    active: bool,
    initials: str,
) -> None:
    accent = _hex_to_rgb(char.accent_color)
    secondary = _hex_to_rgb(char.secondary_color)
    ring_color = accent if active else (71, 85, 105)
    fill_color = (22, 30, 46) if active else (17, 24, 39)

    if active:
        draw.ellipse(
            [cx - radius - 14, cy - radius - 14, cx + radius + 14, cy + radius + 14],
            outline=secondary,
            width=5,
        )

    draw.ellipse(
        [cx - radius, cy - radius, cx + radius, cy + radius],
        fill=fill_color,
        outline=ring_color,
        width=8 if active else 4,
    )

    # Stylized head + shoulders silhouette inside the avatar medallion
    head_r = int(radius * 0.28)
    draw.ellipse(
        [cx - head_r, cy - int(radius * 0.42), cx + head_r, cy - int(radius * 0.42) + 2 * head_r],
        fill=secondary if active else (148, 163, 184),
    )
    draw.pieslice(
        [
            cx - int(radius * 0.56),
            cy + int(radius * 0.05),
            cx + int(radius * 0.56),
            cy + int(radius * 0.92),
        ],
        start=180,
        end=360,
        fill=accent if active else (51, 65, 85),
    )

    font_tag = _load_font(max(18, int(radius * 0.24)), bold=True)
    draw.text(
        (cx, cy + radius + 28),
        char.display_name.upper(),
        fill=(248, 250, 252),
        font=font_tag,
        anchor="mm",
    )
    if active:
        badge_font = _load_font(max(14, int(radius * 0.16)), bold=True)
        draw.text((cx, cy + radius + 58), char.badge, fill=secondary, font=badge_font, anchor="mm")
    else:
        badge_font = _load_font(max(13, int(radius * 0.14)), bold=False)
        draw.text(
            (cx, cy + radius + 54),
            initials,
            fill=(148, 163, 184),
            font=badge_font,
            anchor="mm",
        )


def _load_fitted_image(path: Path, width: int, height: int) -> Image.Image:
    with Image.open(path) as img:
        rgb = img.convert("RGB")
        return ImageOps.fit(rgb, (width, height), method=Image.Resampling.LANCZOS)


def render_shot_frame(
    out_png: Path,
    width: int,
    height: int,
    timing: LineTiming,
    script: EpisodeScript,
    cast: CastConfig,
    repo_root: Path,
    ep_dir: Path,
    hook_banner: str | None = None,
) -> Path:
    """Render a 16:9 or 9:16 scene frame (custom assets or procedural fallback)."""
    vertical = height > width
    bg_file = repo_root / "assets" / "backgrounds" / f"{timing.location}.png"
    shot_kind, shot_path = resolve_shot_media(ep_dir, repo_root, timing)

    if shot_kind == "image" and shot_path is not None:
        canvas = _load_fitted_image(shot_path, width, height)
    elif bg_file.exists():
        canvas = _load_fitted_image(bg_file, width, height)
        # Subtle dark scrim so overlays stay legible
        scrim = Image.new("RGBA", (width, height), (10, 14, 24, 95))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), scrim).convert("RGB")
    else:
        # Procedural dark-neon studio backdrop
        canvas = Image.new("RGB", (width, height), (13, 18, 30))
        bg_draw = ImageDraw.Draw(canvas)
        char_accent = _hex_to_rgb(cast.characters[timing.speaker].accent_color)
        for idx in range(0, width, 96):
            bg_draw.line([(idx, 0), (idx, height)], fill=(22, 30, 48), width=1)
        for idy in range(0, height, 96):
            bg_draw.line([(0, idy), (width, idy)], fill=(22, 30, 48), width=1)
        bg_draw.rectangle([0, 0, width, 10], fill=char_accent)

    draw = ImageDraw.Draw(canvas)
    active_char = cast.characters[timing.speaker]
    accent_rgb = _hex_to_rgb(active_char.accent_color)

    # Top bar: show title + location
    loc_obj = cast.locations.get(timing.location)
    loc_name = loc_obj.display_name if loc_obj else timing.location
    top_pad = 42 if not vertical else 88
    title_font = _load_font(28 if not vertical else 34, bold=True)
    sub_font = _load_font(22 if not vertical else 26, bold=False)

    draw.rounded_rectangle(
        [48, top_pad, width - 48, top_pad + (76 if not vertical else 96)],
        radius=18,
        fill=(15, 23, 42),
        outline=accent_rgb,
        width=2,
    )
    draw.text(
        (78, top_pad + (22 if not vertical else 26)),
        f"THE4(FOUR)  •  EP {script.episode:02d}: {script.title.upper()}",
        fill=(248, 250, 252),
        font=title_font,
    )
    draw.text(
        (width - 78, top_pad + (26 if not vertical else 30)),
        loc_name,
        fill=(148, 163, 184),
        font=sub_font,
        anchor="ra",
    )

    if hook_banner:
        hook_font = _load_font(42, bold=True)
        wrapped_hook = "\n".join(textwrap.wrap(hook_banner, width=28))
        draw.rounded_rectangle(
            [64, top_pad + 128, width - 64, top_pad + 290],
            radius=22,
            fill=(24, 34, 56),
            outline=(250, 204, 21),
            width=3,
        )
        draw.multiline_text(
            (width // 2, top_pad + 209),
            wrapped_hook,
            fill=(254, 240, 138),
            font=hook_font,
            anchor="mm",
            align="center",
        )

    # Render cast portraits / procedural avatars if not a bespoke per-shot image
    if shot_kind != "image":
        char_keys = list(cast.characters.keys())
        char_portrait = repo_root / "assets" / "characters" / f"{timing.speaker}.png"

        if vertical:
            if char_portrait.exists():
                portrait = _load_fitted_image(char_portrait, 640, 640)
                px = (width - 640) // 2
                py = 460
                canvas.paste(portrait, (px, py))
                draw = ImageDraw.Draw(canvas)
                draw.rectangle([px, py, px + 640, py + 640], outline=accent_rgb, width=8)
            else:
                _draw_stylized_avatar(
                    draw,
                    cx=width // 2,
                    cy=760,
                    radius=220,
                    char=active_char,
                    active=True,
                    initials=active_char.role,
                )
        else:
            if char_portrait.exists():
                portrait = _load_fitted_image(char_portrait, 480, 480)
                px = (width - 480) // 2
                py = 210
                canvas.paste(portrait, (px, py))
                draw = ImageDraw.Draw(canvas)
                draw.rectangle([px, py, px + 480, py + 480], outline=accent_rgb, width=8)
            else:
                spacing = width // (len(char_keys) + 1)
                cy = 465
                for idx, key in enumerate(char_keys, start=1):
                    c = cast.characters[key]
                    is_active = key == timing.speaker
                    _draw_stylized_avatar(
                        draw,
                        cx=spacing * idx,
                        cy=cy,
                        radius=132 if is_active else 98,
                        char=c,
                        active=is_active,
                        initials=c.role,
                    )

    # Emotion pill bottom-above-subtitles
    pill_y = height - (470 if vertical else 210)
    pill_font = _load_font(24 if not vertical else 30, bold=True)
    pill_label = f"{active_char.display_name}  [{timing.emotion.upper()}]"
    draw.rounded_rectangle(
        [width // 2 - 220, pill_y - 26, width // 2 + 220, pill_y + 26],
        radius=26,
        fill=accent_rgb,
    )
    draw.text((width // 2, pill_y), pill_label, fill=(255, 255, 255), font=pill_font, anchor="mm")

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png


def generate_thumbnail(
    out_png: Path,
    script: EpisodeScript,
    cast: CastConfig,
    series_cfg: SeriesConfig,
    repo_root: Path,
) -> Path:
    """Create a high-contrast 1280x720 YouTube/Facebook thumbnail."""
    width, height = 1280, 720
    canvas = Image.new("RGB", (width, height), (12, 16, 28))
    draw = ImageDraw.Draw(canvas)

    # Bold diagonal split accent panels for the 4 cast colors
    colors = [_hex_to_rgb(c.accent_color) for c in cast.characters.values()]
    stripe_w = width // len(colors)
    for idx, col in enumerate(colors):
        x0 = idx * stripe_w
        draw.rectangle([x0, 0, x0 + stripe_w, 22], fill=col)
        draw.rectangle([x0, height - 22, x0 + stripe_w, height], fill=col)

    # Cast medallions along right side
    for idx, (key, char) in enumerate(cast.characters.items()):
        cx = 900 + (idx % 2) * 210
        cy = 230 + (idx // 2) * 260
        portrait = repo_root / "assets" / "characters" / f"{key}.png"
        if portrait.exists():
            tile = _load_fitted_image(portrait, 180, 180)
            canvas.paste(tile, (cx - 90, cy - 90))
            draw = ImageDraw.Draw(canvas)
            draw.rectangle(
                [cx - 90, cy - 90, cx + 90, cy + 90],
                outline=_hex_to_rgb(char.accent_color),
                width=6,
            )
        else:
            _draw_stylized_avatar(
                draw, cx=cx, cy=cy, radius=74, char=char, active=True, initials=char.role
            )

    # Episode pill + huge hook text on left
    badge_font = _load_font(34, bold=True)
    draw.rounded_rectangle([64, 72, 460, 134], radius=16, fill=(220, 38, 38))
    draw.text(
        (262, 103),
        f"{series_cfg.series.name.upper()}  •  EP {script.episode:02d}",
        fill=(255, 255, 255),
        font=badge_font,
        anchor="mm",
    )

    hook = (script.thumbnail_text or script.title).upper()
    wrapped = "\n".join(textwrap.wrap(hook, width=13))
    big_font = _load_font(86, bold=True)
    draw.multiline_text((68, 200), wrapped, fill=(250, 204, 21), font=big_font, spacing=12)

    sub_font = _load_font(32, bold=False)
    sub_wrapped = "\n".join(textwrap.wrap(script.hook_title, width=34))
    draw.multiline_text((68, 520), sub_wrapped, fill=(226, 232, 240), font=sub_font, spacing=8)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png
