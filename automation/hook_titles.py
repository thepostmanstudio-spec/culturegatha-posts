"""Kinetic 30fps Animated Marathi Reel Hook Titles for @culturegatha.

Features:
- Background-adaptive high-contrast palettes (`analyze_hook_background`) sampled directly from the
  opening frame so hook titles NEVER wash out on bright golden skies or dark heritage scenes.
- Dynamic zero-overlap Devanagari vertical stacking (`compute_zero_overlap_centers`) accounting for
  tall matras (`ी`, `ू`, `ं`, `ृ`) so lead, hero, and subline NEVER touch or overlap.
- 3 kinetic looks (`word_jump` locked master default, plus `lead_punch` and `highlight_block`).

Generates a 3.0s RGBA `.mov` overlay stream (`1080x1920`, `30fps`) for direct ffmpeg compositing.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_SANS_BOLD = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
FONT_SERIF_REG = "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf"
FONT_LATIN_BOLD = str(Path(__file__).resolve().parent.parent / "engine" / "fonts" / "Poppins-Bold.ttf")


def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _ease_out_cubic(t: float) -> float:
    t = _clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def _ease_out_back(t: float, s: float = 1.45) -> float:
    t = _clamp01(t) - 1.0
    return 1.0 + (s + 1.0) * (t ** 3) + s * (t ** 2)


def _alpha_mul(img: Image.Image, factor: float) -> Image.Image:
    if factor >= 0.999:
        return img
    if factor <= 0.001:
        return Image.new("RGBA", img.size, (0, 0, 0, 0))
    out = img.copy()
    a = out.getchannel("A").point(lambda p: int(p * factor))
    out.putalpha(a)
    return out


def analyze_hook_background(
    bg_source: Path | Image.Image | None,
    *,
    y_frac_range: tuple[float, float] = (0.30, 0.56),
) -> dict[str, Any]:
    """Sample pixels behind the hook region to select a high-contrast background-adaptive color palette."""
    luma = 70.0
    warmth = 10.0
    if bg_source is not None:
        try:
            im = Image.open(bg_source).convert("RGB") if isinstance(bg_source, (str, Path)) else bg_source.convert("RGB")
            w, h = im.size
            y0 = max(0, int(h * y_frac_range[0]))
            y1 = min(h, max(y0 + 10, int(h * y_frac_range[1])))
            x0, x1 = int(w * 0.12), int(w * 0.88)
            crop = np.asarray(im.crop((x0, y0, x1, y1)), dtype=np.float32)
            r_mean = float(crop[:, :, 0].mean())
            g_mean = float(crop[:, :, 1].mean())
            b_mean = float(crop[:, :, 2].mean())
            luma = 0.299 * r_mean + 0.587 * g_mean + 0.114 * b_mean
            warmth = r_mean - b_mean
        except Exception:
            pass

    if luma >= 122.0 and warmth >= 14.0:
        # Bright golden sunrise / warm bright sky -> deep espresso contrast pills + heavy stroke
        return {
            "mode": "bright_warm",
            "luma": round(luma, 1),
            "scrim_alpha": 152,
            "scrim_rgb": (16, 9, 7),
            "lead_pill_bg": (22, 11, 8, 224),
            "lead_pill_border": (249, 209, 66, 160),
            "lead_fill": (255, 244, 214, 255),
            "hero_fill": (255, 255, 255, 255),
            "hero_stroke_width": 5,
            "hero_stroke_fill": (18, 8, 6, 245),
            "sub_pill_bg": (28, 12, 8, 232),
            "sub_pill_border": (249, 209, 66, 185),
            "sub_fill": (255, 222, 89, 255),
            "use_pills": True,
        }
    if luma >= 122.0:
        # Bright daylight / cool sky / bright coastal haze -> deep slate contrast pills
        return {
            "mode": "bright_cool",
            "luma": round(luma, 1),
            "scrim_alpha": 144,
            "scrim_rgb": (10, 14, 22),
            "lead_pill_bg": (14, 18, 28, 224),
            "lead_pill_border": (255, 255, 255, 130),
            "lead_fill": (252, 248, 238, 255),
            "hero_fill": (255, 255, 255, 255),
            "hero_stroke_width": 5,
            "hero_stroke_fill": (10, 14, 22, 245),
            "sub_pill_bg": (14, 18, 28, 232),
            "sub_pill_border": (255, 216, 77, 185),
            "sub_fill": (255, 218, 74, 255),
            "use_pills": True,
        }
    # Mid-tone or dark heritage stone / twilight / candlelit interior
    scrim_alpha = 95 if luma >= 85.0 else 45
    return {
        "mode": "dark_heritage" if luma < 85.0 else "mid_heritage",
        "luma": round(luma, 1),
        "scrim_alpha": scrim_alpha,
        "scrim_rgb": (12, 8, 7),
        "lead_pill_bg": (22, 13, 10, 195),
        "lead_pill_border": (249, 209, 66, 120),
        "lead_fill": (252, 245, 230, 255),
        "hero_fill": (255, 255, 255, 255),
        "hero_stroke_width": 4,
        "hero_stroke_fill": (14, 8, 6, 238),
        "sub_pill_bg": None,
        "sub_pill_border": None,
        "sub_fill": (255, 216, 74, 255),
        "use_pills": luma >= 96.0,
    }


def _build_local_hook_scrim(
    width: int,
    height: int,
    center_y: int,
    band_half_h: int,
    rgb: tuple[int, int, int],
    max_alpha: int,
) -> Image.Image:
    """Soft feathered elliptical dark backdrop strictly behind the hook typography band."""
    if max_alpha <= 5:
        return Image.new("RGBA", (width, height), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:height, 0:width]
    nx = (xx - width / 2.0) / (width * 0.62)
    ny = (yy - float(center_y)) / max(120.0, float(band_half_h) * 1.45)
    dist = np.sqrt(nx * nx + ny * ny)
    falloff = np.clip(1.0 - dist, 0.0, 1.0) ** 1.65
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, :, 0] = rgb[0]
    arr[:, :, 1] = rgb[1]
    arr[:, :, 2] = rgb[2]
    arr[:, :, 3] = (falloff * max_alpha).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def _render_text_layer(
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    *,
    shadow_alpha: int = 225,
    shadow_blur: int = 12,
    shadow_offset: int = 6,
    stroke_width: int = 3,
    stroke_fill: tuple[int, int, int, int] = (14, 8, 6, 235),
    pad: int = 40,
) -> Image.Image:
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dummy)
    bb = dd.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    cw, ch = tw + pad * 2, th + pad * 2

    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text(
        (pad - bb[0], pad - bb[1] + shadow_offset),
        text,
        font=font,
        fill=(0, 0, 0, shadow_alpha),
        stroke_width=stroke_width + 2,
        stroke_fill=(0, 0, 0, shadow_alpha),
    )
    if shadow_blur > 0:
        sh = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))

    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    fd.text(
        (pad - bb[0], pad - bb[1]),
        text,
        font=font,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill if stroke_width > 0 else None,
    )
    return Image.alpha_composite(sh, fg)


def _render_pill_layer(
    text: str,
    font: ImageFont.FreeTypeFont,
    bg_fill: tuple[int, int, int, int],
    text_fill: tuple[int, int, int, int],
    *,
    border_fill: tuple[int, int, int, int] | None = None,
    border_width: int = 2,
    pad_x: int = 30,
    pad_y: int = 14,
    radius: int = 999,
    tilt_deg: float = 0.0,
) -> Image.Image:
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dummy)
    bb = dd.textbbox((0, 0), text, font=font)
    tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    pw, ph = tw + pad_x * 2, th + pad_y * 2
    margin = 36
    cw, ch = pw + margin * 2, ph + margin * 2

    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    r = min(radius, ph // 2)
    sd.rounded_rectangle((margin, margin + 6, margin + pw, margin + ph + 6), radius=r, fill=(0, 0, 0, 175))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))

    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    fd.rounded_rectangle(
        (margin, margin, margin + pw, margin + ph),
        radius=r,
        fill=bg_fill,
        outline=border_fill,
        width=border_width if border_fill else 0,
    )
    fd.text((margin + pad_x - bb[0], margin + pad_y - bb[1] + 2), text, font=font, fill=(0, 0, 0, 130))
    fd.text((margin + pad_x - bb[0], margin + pad_y - bb[1]), text, font=font, fill=text_fill)
    out = Image.alpha_composite(sh, fg)
    if abs(tilt_deg) > 0.05:
        out = out.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)
    return out


def compute_zero_overlap_centers(
    layers: list[Image.Image],
    *,
    center_y: int,
    gaps: tuple[int, ...] = (26, 24),
    trim_pad: int = 34,
) -> list[int]:
    """Compute guaranteed non-overlapping vertical centers from real rendered pixel heights."""
    vis_heights = [max(24, lay.height - trim_pad * 2) for lay in layers]
    used_gaps = [gaps[min(i, len(gaps) - 1)] for i in range(max(0, len(layers) - 1))]
    total_h = sum(vis_heights) + sum(used_gaps)
    top_y = center_y - total_h / 2.0
    centers: list[int] = []
    cur = top_y
    for idx, vh in enumerate(vis_heights):
        centers.append(int(round(cur + vh / 2.0)))
        cur += vh + (used_gaps[idx] if idx < len(used_gaps) else 0)
    return centers


def render_adaptive_hook_layers(
    *,
    lead_serif: str,
    hero_title: str,
    subline: str,
    bg_source: Path | Image.Image | None,
    y_frac_range: tuple[float, float] = (0.30, 0.56),
    lead_size: int = 48,
    hero_size: int = 124,
    sub_size: int = 46,
    max_w: int = 940,
) -> tuple[list[Image.Image], dict[str, Any]]:
    """Build background-adaptive LOOK 3 (word_jump) layers shared by Reels, Covers, Static Posts & Stories."""
    pal = analyze_hook_background(bg_source, y_frac_range=y_frac_range)

    def _fit(font_path: str, text: str, start_sz: int, lim_w: int, min_sz: int = 28) -> ImageFont.FreeTypeFont:
        d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        sz = start_sz
        while sz > min_sz:
            f = ImageFont.truetype(font_path, sz)
            bb = d.textbbox((0, 0), text, font=f, stroke_width=4)
            if (bb[2] - bb[0]) <= lim_w:
                return f
            sz -= 4
        return ImageFont.truetype(font_path, min_sz)

    f_lead = _fit(FONT_SERIF_REG if not pal["use_pills"] else FONT_SANS_BOLD, lead_serif, lead_size if not pal["use_pills"] else max(34, lead_size - 6), max_w - 60, 28)
    f_hero = _fit(FONT_SANS_BOLD, hero_title, hero_size, max_w, 64)
    f_sub = _fit(FONT_SANS_BOLD, subline, sub_size if not pal["use_pills"] else max(34, sub_size - 4), max_w - 60, 28)

    if pal["use_pills"]:
        lay_1 = _render_pill_layer(
            lead_serif,
            f_lead,
            pal["lead_pill_bg"],
            pal["lead_fill"],
            border_fill=pal["lead_pill_border"],
            border_width=2,
            pad_x=30,
            pad_y=12,
            radius=999,
        )
        lay_2 = _render_text_layer(
            hero_title,
            f_hero,
            pal["hero_fill"],
            shadow_alpha=245,
            shadow_blur=14,
            shadow_offset=8,
            stroke_width=pal["hero_stroke_width"],
            stroke_fill=pal["hero_stroke_fill"],
        )
        lay_3 = _render_pill_layer(
            subline,
            f_sub,
            pal["sub_pill_bg"] or (24, 12, 8, 228),
            pal["sub_fill"],
            border_fill=pal["sub_pill_border"] or (249, 209, 66, 170),
            border_width=2,
            pad_x=32,
            pad_y=14,
            radius=20,
        )
    else:
        lay_1 = _render_text_layer(
            lead_serif,
            f_lead,
            pal["lead_fill"],
            shadow_alpha=235,
            shadow_blur=12,
            shadow_offset=5,
            stroke_width=3,
            stroke_fill=(14, 8, 6, 225),
        )
        lay_2 = _render_text_layer(
            hero_title,
            f_hero,
            pal["hero_fill"],
            shadow_alpha=245,
            shadow_blur=14,
            shadow_offset=8,
            stroke_width=pal["hero_stroke_width"],
            stroke_fill=pal["hero_stroke_fill"],
        )
        lay_3 = _render_text_layer(
            subline,
            f_sub,
            pal["sub_fill"],
            shadow_alpha=235,
            shadow_blur=12,
            shadow_offset=5,
            stroke_width=3,
            stroke_fill=(16, 8, 6, 235),
        )
    return [lay_1, lay_2, lay_3], pal


def _paste_centered_anim(
    canvas: Image.Image,
    layer: Image.Image,
    center_x: int,
    center_y: int,
    *,
    alpha: float,
    scale: float = 1.0,
    dy: float = 0.0,
) -> None:
    if alpha <= 0.01 or scale <= 0.05:
        return
    cur = layer
    if abs(scale - 1.0) > 0.005:
        nw = max(2, int(round(layer.width * scale)))
        nh = max(2, int(round(layer.height * scale)))
        cur = layer.resize((nw, nh), Image.Resampling.BICUBIC)
    cur = _alpha_mul(cur, alpha)
    x = int(round(center_x - cur.width / 2))
    y = int(round(center_y + dy - cur.height / 2))
    canvas.alpha_composite(cur, (x, y))


def build_kinetic_hook_mov(
    *,
    style: str,
    out_mov: Path,
    work_dir: Path,
    pill_or_lead: str = "सणामागची गोष्ट",
    hero_word: str = "तिळगूळ",
    subline: str = "का देतात?",
    duration_sec: float = 3.0,
    fps: int = 30,
    bg_image_path: Path | None = None,
) -> Path:
    """Render a 3.0s background-adaptive, zero-overlap kinetic Marathi hook overlay video (1080x1920, RGBA)."""
    w, h = 1080, 1920
    frames_dir = work_dir / f"hook_frames_{style}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    n_frames = max(10, int(round(duration_sec * fps)))

    def _fit_font(font_path: str, text: str, start_sz: int, max_w: int, min_sz: int = 30) -> ImageFont.FreeTypeFont:
        dummy_d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        sz = start_sz
        while sz > min_sz:
            f = ImageFont.truetype(font_path, sz)
            bb = dummy_d.textbbox((0, 0), text, font=f, stroke_width=4)
            if (bb[2] - bb[0]) <= max_w:
                return f
            sz -= 4
        return ImageFont.truetype(font_path, min_sz)

    pal = analyze_hook_background(bg_image_path, y_frac_range=(0.30, 0.56))
    scrim_layer = _build_local_hook_scrim(w, h, center_y=790, band_half_h=240, rgb=pal["scrim_rgb"], max_alpha=pal["scrim_alpha"])

    if style == "lead_punch":
        f_pill = _fit_font(FONT_SANS_BOLD, pill_or_lead, 30, 880, 22)
        f_hero = _fit_font(FONT_SANS_BOLD, hero_word, 124, 940, 64)
        f_sub = _fit_font(FONT_SANS_BOLD, subline, 48, 940, 30)
        lay_1 = _render_pill_layer(pill_or_lead, f_pill, (249, 209, 66, 255), (20, 10, 6, 255), pad_x=30, pad_y=12, radius=999)
        lay_2 = _render_text_layer(hero_word, f_hero, (249, 209, 66, 255), shadow_alpha=240, shadow_blur=14, shadow_offset=8, stroke_width=4, stroke_fill=(16, 8, 6, 240))
        lay_3 = _render_text_layer(subline, f_sub, (255, 255, 255, 255), shadow_alpha=235, shadow_blur=10, shadow_offset=5, stroke_width=3, stroke_fill=(16, 8, 6, 235))
        y1, y2, y3 = compute_zero_overlap_centers([lay_1, lay_2, lay_3], center_y=790, gaps=(26, 24))

    elif style == "highlight_block":
        lead_txt = pill_or_lead if len(pill_or_lead) <= 22 else "मकर संक्रांतीला"
        f_lead = _fit_font(FONT_SANS_BOLD, lead_txt, 54, 920, 32)
        f_blk = _fit_font(FONT_SANS_BOLD, hero_word, 76, 860, 48)
        f_sub = _fit_font(FONT_SANS_BOLD, subline, 56, 940, 30)
        lay_1 = _render_text_layer(lead_txt, f_lead, (255, 255, 255, 255), shadow_alpha=235, shadow_blur=10, shadow_offset=5, stroke_width=3, stroke_fill=(16, 8, 6, 235))
        lay_2 = _render_pill_layer(hero_word, f_blk, (236, 77, 37, 255), (255, 255, 255, 255), pad_x=34, pad_y=16, radius=16, tilt_deg=-2.2)
        lay_3 = _render_text_layer(subline, f_sub, (255, 255, 255, 255), shadow_alpha=235, shadow_blur=10, shadow_offset=5, stroke_width=3, stroke_fill=(16, 8, 6, 235))
        y1, y2, y3 = compute_zero_overlap_centers([lay_1, lay_2, lay_3], center_y=790, gaps=(26, 24))

    else:  # word_jump (Background-Adaptive Editorial LOOK 3 — zero overlap!)
        (lay_1, lay_2, lay_3), pal = render_adaptive_hook_layers(
            lead_serif=pill_or_lead,
            hero_title=hero_word,
            subline=subline,
            bg_source=bg_image_path,
            y_frac_range=(0.30, 0.56),
            lead_size=50,
            hero_size=126,
            sub_size=46,
            max_w=940,
        )
        y1, y2, y3 = compute_zero_overlap_centers([lay_1, lay_2, lay_3], center_y=790, gaps=(28, 26))

    exit_start = max(1.4, duration_sec - 0.50)

    for fi in range(n_frames):
        t = fi / float(fps)
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        g_in = _ease_out_cubic(t / 0.30)
        g_exit = 1.0 - _ease_out_cubic((t - exit_start) / max(0.05, duration_sec - exit_start)) if t >= exit_start else 1.0
        exit_dy = -18.0 * (1.0 - g_exit)

        if pal["scrim_alpha"] > 5:
            canvas.alpha_composite(_alpha_mul(scrim_layer, g_in * g_exit), (0, 0))

        if style == "lead_punch":
            p1 = _ease_out_cubic((t - 0.08) / 0.28)
            p2_s = _ease_out_back((t - 0.24) / 0.34, s=1.55)
            p2_a = _clamp01((t - 0.24) / 0.16)
            p3 = _ease_out_cubic((t - 0.48) / 0.28)

            _paste_centered_anim(canvas, lay_1, w // 2, y1, alpha=p1 * g_exit, scale=0.92 + 0.08 * p1, dy=22.0 * (1.0 - p1) + exit_dy)
            _paste_centered_anim(canvas, lay_2, w // 2, y2, alpha=p2_a * g_exit, scale=0.72 + 0.28 * p2_s, dy=exit_dy)
            _paste_centered_anim(canvas, lay_3, w // 2, y3, alpha=p3 * g_exit, scale=1.0, dy=24.0 * (1.0 - p3) + exit_dy)

        elif style == "highlight_block":
            p1 = _ease_out_cubic((t - 0.08) / 0.26)
            p2_s = _ease_out_back((t - 0.28) / 0.30, s=1.65)
            p2_a = _clamp01((t - 0.28) / 0.14)
            p3 = _ease_out_cubic((t - 0.52) / 0.26)

            _paste_centered_anim(canvas, lay_1, w // 2, y1, alpha=p1 * g_exit, dy=24.0 * (1.0 - p1) + exit_dy)
            _paste_centered_anim(canvas, lay_2, w // 2, y2, alpha=p2_a * g_exit, scale=0.70 + 0.30 * p2_s, dy=exit_dy)
            _paste_centered_anim(canvas, lay_3, w // 2, y3, alpha=p3 * g_exit, dy=22.0 * (1.0 - p3) + exit_dy)

        else:  # word_jump
            p1 = _ease_out_cubic((t - 0.08) / 0.26)
            p2_s = _ease_out_back((t - 0.34) / 0.30, s=1.40)
            p2_a = _clamp01((t - 0.34) / 0.14)
            p3 = _ease_out_cubic((t - 0.64) / 0.26)

            _paste_centered_anim(canvas, lay_1, w // 2, y1, alpha=p1 * g_exit, dy=20.0 * (1.0 - p1) + exit_dy)
            _paste_centered_anim(canvas, lay_2, w // 2, y2, alpha=p2_a * g_exit, scale=0.76 + 0.24 * p2_s, dy=exit_dy)
            _paste_centered_anim(canvas, lay_3, w // 2, y3, alpha=p3 * g_exit, dy=18.0 * (1.0 - p3) + exit_dy)

        canvas.save(frames_dir / f"f_{fi:04d}.png", "PNG", compress_level=1)

    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-framerate", str(fps),
            "-i", str(frames_dir / "f_%04d.png"),
            "-c:v", "png", "-pix_fmt", "rgba",
            str(out_mov),
        ],
        check=True,
    )
    return out_mov
