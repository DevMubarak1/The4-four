"""Pillow scene compositor, asset resolver, and thumbnail generator for The4(four)."""

from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .config import CastConfig, CharacterSpec, EpisodeScript, SeriesConfig
from .tts import LineTiming

VIDEO_EXTS = (".mp4", ".mov", ".webm", ".mkv")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/impact.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeuib.ttf",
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

    draw.rounded_rectangle(
        [48, top_pad, width - 48, top_pad + (76 if not vertical else 108)],
        radius=18,
        fill=(15, 23, 42),
        outline=accent_rgb,
        width=2,
    )
    if vertical:
        v_title_font = _load_font(28, bold=True)
        v_sub_font = _load_font(22, bold=False)
        ep_label = f"THE4(FOUR) • EP {script.episode:02d}: {script.title.upper()}"
        if len(ep_label) > 38:
            ep_label = f"THE4(FOUR) • EP {script.episode:02d} • {script.title.upper()[:22]}..."
        draw.text(
            (width // 2, top_pad + 34),
            ep_label,
            fill=(248, 250, 252),
            font=v_title_font,
            anchor="mm",
        )
        draw.text(
            (width // 2, top_pad + 76),
            loc_name,
            fill=(148, 163, 184),
            font=v_sub_font,
            anchor="mm",
        )
    else:
        title_font = _load_font(28, bold=True)
        sub_font = _load_font(22, bold=False)
        draw.text(
            (78, top_pad + 22),
            f"THE4(FOUR)  •  EP {script.episode:02d}: {script.title.upper()}",
            fill=(248, 250, 252),
            font=title_font,
        )
        draw.text(
            (width - 78, top_pad + 26),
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
                draw.rectangle([px, py, px + 640, py + 640], outline=accent_rgb, width=10)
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
                # Show active speaker large left + other 3 cast cards docked right,
                # leaving the center of the Midnight HQ room (neon sign / set) visible.
                hero_size = 500
                hx = 110
                hy = 205
                hero = _load_fitted_image(char_portrait, hero_size, hero_size)
                canvas.paste(hero, (hx, hy))
                draw = ImageDraw.Draw(canvas)
                draw.rectangle(
                    [hx - 4, hy - 4, hx + hero_size + 4, hy + hero_size + 4],
                    outline=accent_rgb,
                    width=8,
                )

                others = [k for k in char_keys if k != timing.speaker]
                card_size = 148
                start_y = 205
                gap = 28
                ox = 1390
                panel_x0 = ox - 20
                panel_x1 = width - 72
                panel_y0 = start_y - 16
                panel_y1 = start_y + len(others) * card_size + (len(others) - 1) * gap + 16
                draw.rounded_rectangle(
                    [panel_x0, panel_y0, panel_x1, panel_y1],
                    radius=22,
                    fill=(12, 18, 32),
                    outline=(51, 65, 85),
                    width=2,
                )
                for o_idx, key in enumerate(others):
                    oc = cast.characters[key]
                    oy = start_y + o_idx * (card_size + gap)
                    o_file = repo_root / "assets" / "characters" / f"{key}.png"
                    if o_file.exists():
                        tile = _load_fitted_image(o_file, card_size, card_size)
                        dim_layer = Image.new("RGBA", (card_size, card_size), (10, 14, 24, 75))
                        tile = Image.alpha_composite(tile.convert("RGBA"), dim_layer).convert("RGB")
                        canvas.paste(tile, (ox, oy))
                        draw = ImageDraw.Draw(canvas)
                        draw.rectangle(
                            [ox, oy, ox + card_size, oy + card_size],
                            outline=_hex_to_rgb(oc.accent_color),
                            width=4,
                        )
                    else:
                        _draw_stylized_avatar(
                            draw,
                            cx=ox + card_size // 2,
                            cy=oy + card_size // 2,
                            radius=60,
                            char=oc,
                            active=False,
                            initials=oc.role,
                        )
                    name_font = _load_font(26, bold=True)
                    draw.text(
                        (ox + card_size + 24, oy + card_size // 2 - 14),
                        oc.display_name.upper(),
                        fill=(248, 250, 252),
                        font=name_font,
                        anchor="lm",
                    )
                    role_font = _load_font(20, bold=False)
                    draw.text(
                        (ox + card_size + 24, oy + card_size // 2 + 18),
                        oc.role,
                        fill=(148, 163, 184),
                        font=role_font,
                        anchor="lm",
                    )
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


def _draw_outlined_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int],
    stroke_fill: tuple[int, int, int] = (8, 10, 18),
    stroke_width: int = 8,
    anchor: str | None = None,
    spacing: int = 10,
) -> None:
    if "\n" in text:
        draw.multiline_text(
            xy,
            text,
            fill=fill,
            font=font,
            spacing=spacing,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill,
        )
    else:
        draw.text(
            xy,
            text,
            fill=fill,
            font=font,
            anchor=anchor,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill,
        )


def generate_thumbnail(
    out_png: Path,
    script: EpisodeScript,
    cast: CastConfig,
    series_cfg: SeriesConfig,
    repo_root: Path,
) -> Path:
    """Create a high-CTR eye-catching 1280x720 YouTube/Facebook thumbnail."""
    width, height = 1280, 720
    banner_bg = repo_root / "assets" / "branding" / "banner_master.png"

    if banner_bg.exists():
        canvas = _load_fitted_image(banner_bg, width, height)
        canvas = canvas.filter(ImageFilter.GaussianBlur(radius=6))
        overlay = Image.new("RGBA", (width, height), (8, 12, 24, 155))
        canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
    else:
        canvas = Image.new("RGB", (width, height), (12, 16, 28))

    draw = ImageDraw.Draw(canvas)

    # Diagonal high-contrast dark panel on left for punchy text legibility
    draw.polygon([(0, 0), (760, 0), (630, height), (0, height)], fill=(11, 15, 28))
    draw.line([(760, 0), (630, height)], fill=(250, 204, 21), width=10)

    # Top-bottom 4-cast accent stripe bar
    colors = [_hex_to_rgb(c.accent_color) for c in cast.characters.values()]
    stripe_w = width // len(colors)
    for idx, col in enumerate(colors):
        x0 = idx * stripe_w
        draw.rectangle([x0, 0, x0 + stripe_w, 12], fill=col)

    # Determine lead speakers by line count in this episode so thumbnail stars the episode leads
    counts: dict[str, int] = {k: 0 for k in cast.characters}
    for _, line in script.all_lines():
        if line.speaker in counts:
            counts[line.speaker] += 1
    ranked = sorted(cast.characters.keys(), key=lambda k: counts.get(k, 0), reverse=True)

    # Feature top 2 cast portraits BIG on right side with bold rim borders & shadows
    slots = [
        (ranked[0], (660, 62, 340, 340), 10),
        (ranked[1], (910, 275, 320, 320), 10),
    ]
    for key, (px, py, pw, ph), border_w in slots:
        char = cast.characters[key]
        accent = _hex_to_rgb(char.accent_color)
        portrait = repo_root / "assets" / "characters" / f"{key}.png"
        # Drop shadow
        draw.rounded_rectangle(
            [px + 12, py + 12, px + pw + 12, py + ph + 12],
            radius=28,
            fill=(0, 0, 0),
        )
        if portrait.exists():
            tile = _load_fitted_image(portrait, pw, ph)
            mask = Image.new("L", (pw, ph), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw, ph], radius=24, fill=255)
            canvas.paste(tile, (px, py), mask)
            draw = ImageDraw.Draw(canvas)
            draw.rounded_rectangle(
                [px, py, px + pw, py + ph], radius=24, outline=accent, width=border_w
            )
            draw.rounded_rectangle(
                [px - 4, py - 4, px + pw + 4, py + ph + 4],
                radius=26,
                outline=(255, 255, 255),
                width=3,
            )
        else:
            _draw_stylized_avatar(
                draw,
                cx=px + pw // 2,
                cy=py + ph // 2,
                radius=pw // 3,
                char=char,
                active=True,
                initials=char.role,
            )

    # Corner logo badge (top-right, safe from YouTube bottom-right duration overlay)
    logo_path = repo_root / "assets" / "branding" / "logo_master.png"
    if logo_path.exists():
        logo_tile = _load_fitted_image(logo_path, 118, 118)
        lmask = Image.new("L", (118, 118), 0)
        ImageDraw.Draw(lmask).rounded_rectangle([0, 0, 118, 118], radius=24, fill=255)
        canvas.paste(logo_tile, (width - 148, 36), lmask)
        draw = ImageDraw.Draw(canvas)

    # Episode pill (top-left)
    badge_font = _load_font(34, bold=True)
    draw.rounded_rectangle([54, 48, 430, 108], radius=16, fill=(220, 38, 38))
    draw.text(
        (242, 78),
        f"{series_cfg.series.name.upper()}  •  EP {script.episode:02d}",
        fill=(255, 255, 255),
        font=badge_font,
        anchor="mm",
    )

    # Huge 2-4 word Impact hook text
    hook = (script.thumbnail_text or script.title).upper()
    wrapped = "\n".join(textwrap.wrap(hook, width=10))
    big_font = _load_font(104, bold=True)
    _draw_outlined_text(
        draw,
        (56, 152),
        wrapped,
        font=big_font,
        fill=(250, 204, 21),
        stroke_fill=(5, 7, 14),
        stroke_width=10,
        spacing=12,
    )

    # Crisp sub-hook pill in bottom-left (never collides with YouTube's bottom-right time pill)
    sub_font = _load_font(30, bold=False)
    sub_wrapped = "\n".join(textwrap.wrap(script.hook_title, width=32))
    draw.rounded_rectangle(
        [50, 520, 610, 666], radius=18, fill=(20, 28, 48), outline=(37, 99, 235), width=3
    )
    draw.multiline_text((74, 544), sub_wrapped, fill=(241, 245, 249), font=sub_font, spacing=8)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG")
    return out_png
