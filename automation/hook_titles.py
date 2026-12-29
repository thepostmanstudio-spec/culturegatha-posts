"""Kinetic 30fps Animated Marathi Reel Hook Titles for @culturegatha.

Implements 3 clean, modern kinetic hook looks inspired by Envato 'Reel Hook Titles 2'
and tuned natively for Marathi Devanagari (HarfBuzz/raqm) + @culturegatha brand colors:
  1. `lead_punch`      — Rounded Marigold pill + oversized bold gold punch word + crisp white subline (ease-out pop)
  2. `highlight_block` — Clean bold white lead + tight Saffron-Red (#EC4D25) solid sticker block + punchline
  3. `word_jump`       — Editorial Noto Serif lead-in + massive bold white Sans hero word + clean subline (rhythmic 3-beat jump)

Generates a 3.0s RGBA `.mov` overlay stream (`1080x1920`, `30fps`) in ~1.5s for direct ffmpeg compositing.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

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


def _render_text_layer(
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    *,
    shadow_alpha: int = 210,
    shadow_blur: int = 10,
    shadow_offset: int = 6,
    pad: int = 36,
) -> Image.Image:
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dummy)
    bb = dd.textbbox((0, 0), text, font=font)
    tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    cw, ch = tw + pad * 2, th + pad * 2

    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.text((pad - bb[0], pad - bb[1] + shadow_offset), text, font=font, fill=(0, 0, 0, shadow_alpha))
    if shadow_blur > 0:
        sh = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))

    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    fd.text((pad - bb[0], pad - bb[1]), text, font=font, fill=fill)
    return Image.alpha_composite(sh, fg)


def _render_pill_layer(
    text: str,
    font: ImageFont.FreeTypeFont,
    bg_fill: tuple[int, int, int, int],
    text_fill: tuple[int, int, int, int],
    *,
    pad_x: int = 28,
    pad_y: int = 12,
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
    sd.rounded_rectangle((margin, margin + 6, margin + pw, margin + ph + 6), radius=r, fill=(0, 0, 0, 155))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))

    fg = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg)
    fd.rounded_rectangle((margin, margin, margin + pw, margin + ph), radius=r, fill=bg_fill)
    fd.text((margin + pad_x - bb[0], margin + pad_y - bb[1]), text, font=font, fill=text_fill)
    out = Image.alpha_composite(sh, fg)
    if abs(tilt_deg) > 0.05:
        out = out.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)
    return out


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
) -> Path:
    """Render a 3.0s kinetic Marathi hook overlay video (`1080x1920`, RGBA PNG codec)."""
    w, h = 1080, 1920
    frames_dir = work_dir / f"hook_frames_{style}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    n_frames = max(10, int(round(duration_sec * fps)))

    def _fit_font(font_path: str, text: str, start_sz: int, max_w: int, min_sz: int = 32) -> ImageFont.FreeTypeFont:
        dummy_d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        sz = start_sz
        while sz > min_sz:
            f = ImageFont.truetype(font_path, sz)
            bb = dummy_d.textbbox((0, 0), text, font=f)
            if (bb[2] - bb[0]) <= max_w:
                return f
            sz -= 4
        return ImageFont.truetype(font_path, min_sz)

    # Pre-render static high-res typographic layers once (fast & razor-sharp HarfBuzz Marathi shaping!)
    if style == "lead_punch":
        f_pill = _fit_font(FONT_SANS_BOLD, pill_or_lead, 30, 880, 22)
        f_hero = _fit_font(FONT_SANS_BOLD, hero_word, 124, 940, 64)
        f_sub = _fit_font(FONT_SANS_BOLD, subline, 48, 940, 30)
        lay_1 = _render_pill_layer(pill_or_lead, f_pill, (249, 209, 66, 255), (20, 10, 6, 255), pad_x=30, pad_y=12, radius=999)
        lay_2 = _render_text_layer(hero_word, f_hero, (249, 209, 66, 255), shadow_alpha=235, shadow_blur=14, shadow_offset=8)
        lay_3 = _render_text_layer(subline, f_sub, (255, 255, 255, 255), shadow_alpha=225, shadow_blur=10, shadow_offset=5)
        y1, y2, y3 = 668, 792, 908

    elif style == "highlight_block":
        lead_txt = pill_or_lead if len(pill_or_lead) <= 22 else "मकर संक्रांतीला"
        f_lead = _fit_font(FONT_SANS_BOLD, lead_txt, 54, 920, 32)
        f_blk = _fit_font(FONT_SANS_BOLD, hero_word, 76, 860, 48)
        f_sub = _fit_font(FONT_SANS_BOLD, subline, 56, 940, 30)
        lay_1 = _render_text_layer(lead_txt, f_lead, (255, 255, 255, 255), shadow_alpha=230, shadow_blur=10, shadow_offset=5)
        lay_2 = _render_pill_layer(hero_word, f_blk, (236, 77, 37, 255), (255, 255, 255, 255), pad_x=34, pad_y=16, radius=16, tilt_deg=-2.2)
        lay_3 = _render_text_layer(subline, f_sub, (255, 255, 255, 255), shadow_alpha=230, shadow_blur=10, shadow_offset=5)
        y1, y2, y3 = 685, 800, 916

    else:  # word_jump (Editorial Serif lead-in + Massive bold white Sans hero + crisp subline)
        f_serif = _fit_font(FONT_SERIF_REG, pill_or_lead, 50, 940, 32)
        f_hero = _fit_font(FONT_SANS_BOLD, hero_word, 128, 940, 68)
        f_sub = _fit_font(FONT_SANS_BOLD, subline, 46, 940, 30)
        lay_1 = _render_text_layer(pill_or_lead, f_serif, (250, 244, 232, 245), shadow_alpha=225, shadow_blur=10, shadow_offset=5)
        lay_2 = _render_text_layer(hero_word, f_hero, (255, 255, 255, 255), shadow_alpha=240, shadow_blur=14, shadow_offset=8)
        lay_3 = _render_text_layer(subline, f_sub, (249, 209, 66, 255), shadow_alpha=225, shadow_blur=10, shadow_offset=5)
        y1, y2, y3 = 678, 796, 912

    exit_start = max(1.4, duration_sec - 0.50)

    for fi in range(n_frames):
        t = fi / float(fps)
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

        # Global smooth fade-out near end of hook window
        g_exit = 1.0 - _ease_out_cubic((t - exit_start) / max(0.05, duration_sec - exit_start)) if t >= exit_start else 1.0
        exit_dy = -18.0 * (1.0 - g_exit)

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
