"""Unified '@culturegatha' Royal Heritage v2 Renderer (Static Post, 5-Slide Carousel, Reel Cover & Story).

Locked Culture Gatha Royal Heritage Design System (v2):
- Deep velvet royal maroon header (#28040A -> warm crimson radial halo #6A111E + subtle micro-grain)
  melting seamlessly into rich painted cinematic Maharashtra heritage artwork below
- Official locked Culture Gatha circular medallion (`assets/culturegatha/culturegatha_logo.png`) centered
  at top with warm amber-gold halo + crisp antique-gold metallic double rim
- Delicate antique-gold corner filigree brackets + tapered gold series/step eyebrow
- Massive embossed 3-stop metallic gold Devanagari display typography (`Mukta-ExtraBold`, HarfBuzz/raqm)
  with crisp dark-espresso outline and soft 3D drop shadow
- Razor-sharp warm-white `Mukta-Bold` subtitles & story copy (zero overlap, dynamic curtain melt)
- Slide 5 Royal CTA End Card: glowing medallion + metallic gold question + ornate gold filigree divider
  + crisp white CTA + gold Like/Comment/Share/Save icons + painted Maratha fort rampart footer
- Clean whisper-subtle bottom editorial signature (`संस्कृतीचा अभिमान, परंपरेचा सन्मान ! • @culturegatha`)

Produces:
- Static Feed Post (`1080x1350`, 4:5) -> `p1.png`
- Multi-Slide Carousel (`1080x1350` x 5 slides) -> `carousel/slide_1.png` .. `slide_5.png`
- Reel Cover (`1080x1920`, 9:16 with 1080x1350 grid-safe center) -> `reel_cover.png`
- Story (`1080x1920`, 9:16) -> `story.png`
"""
from __future__ import annotations

import argparse
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from automation.config import FONTS_DIR, LOGOS_DIR, MEDIA_DIR, POSTS_DIR, REPO_ROOT

# Primary locked Devanagari display fonts bundled in engine/fonts/ (fallback to system Noto Bold)
_SYS_DEVA_BOLD = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
_SYS_DEVA_REG = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"


def _pick_font(preferred: Path, fallback: str) -> str:
    return str(preferred) if preferred.is_file() else fallback


FONT_HERO = _pick_font(FONTS_DIR / "Mukta-ExtraBold.ttf", _SYS_DEVA_BOLD)
FONT_SUB = _pick_font(FONTS_DIR / "Mukta-Bold.ttf", _SYS_DEVA_BOLD)
FONT_EYEBROW = _pick_font(FONTS_DIR / "Mukta-SemiBold.ttf", _SYS_DEVA_REG)
FONT_LATIN_MED = _pick_font(FONTS_DIR / "Poppins-Medium.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
FONT_LATIN_BOLD = _pick_font(FONTS_DIR / "Poppins-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")

LOGO_PATH = LOGOS_DIR / "culturegatha_logo.png"
FORT_FOOTER_PATH = LOGOS_DIR / "heritage_fort_footer.jpg"

BRAND_TAGLINE = "संस्कृतीचा अभिमान, परंपरेचा सन्मान !"
BRAND_HANDLE = "@culturegatha"

_DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


# ---------------------------------------------------------------------------
# Core Visual Primitives
# ---------------------------------------------------------------------------

def _load_royal_medallion_logo(diameter: int) -> Image.Image:
    """Load official locked Culture Gatha circular logo with crisp antique-gold metallic double rim."""
    src = Image.open(LOGO_PATH).convert("RGBA")
    alpha = np.array(src.split()[-1])
    ys, xs = np.where(alpha > 15)
    if len(xs) > 0 and len(ys) > 0:
        src = src.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

    ss = diameter * 2
    logo_ss = src.resize((ss, ss), Image.Resampling.LANCZOS)

    mask = Image.new("L", (ss, ss), 0)
    ImageDraw.Draw(mask).ellipse((6, 6, ss - 7, ss - 7), fill=255)
    clipped = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    clipped.paste(logo_ss, (0, 0), mask)

    dr = ImageDraw.Draw(clipped)
    dr.ellipse((4, 4, ss - 5, ss - 5), outline=(245, 202, 92, 242), width=6)
    dr.ellipse((11, 11, ss - 12, ss - 12), outline=(120, 26, 20, 145), width=2)
    return clipped.resize((diameter, diameter), Image.Resampling.LANCZOS)


def _place_royal_medallion(canvas: Image.Image, *, diameter: int, y_top: int) -> Image.Image:
    """Place glowing official Culture Gatha circular medallion centered at y_top."""
    w, h = canvas.size
    lx = (w - diameter) // 2

    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse(
        (lx - 28, y_top - 28, lx + diameter + 28, y_top + diameter + 28),
        fill=(246, 184, 54, 96),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(radius=36))
    out = Image.alpha_composite(canvas, halo)

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(
        (lx + 2, y_top + 8, lx + diameter + 2, y_top + diameter + 8),
        fill=(0, 0, 0, 165),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
    out = Image.alpha_composite(out, sh)

    out.alpha_composite(_load_royal_medallion_logo(diameter), (lx, y_top))
    return out


def _draw_royal_corner_brackets(canvas: Image.Image, *, inset: int = 28, top_arm: int = 54, bot_arm: int = 36) -> Image.Image:
    """Overlay delicate antique-gold royal filigree corner brackets."""
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)
    gold_line = (242, 198, 92, 120)
    gold_inner = (242, 198, 92, 65)
    gold_dot = (249, 209, 98, 185)

    # Top-left
    dr.line([(inset, inset + top_arm), (inset, inset), (inset + top_arm, inset)], fill=gold_line, width=2)
    dr.line([(inset + 8, inset + top_arm - 14), (inset + 8, inset + 8), (inset + top_arm - 14, inset + 8)], fill=gold_inner, width=1)
    dr.ellipse((inset + 5, inset + 5, inset + 11, inset + 11), fill=gold_dot)

    # Top-right
    dr.line([(w - inset - top_arm, inset), (w - inset, inset), (w - inset, inset + top_arm)], fill=gold_line, width=2)
    dr.line([(w - inset - top_arm + 14, inset + 8), (w - inset - 8, inset + 8), (w - inset - 8, inset + top_arm - 14)], fill=gold_inner, width=1)
    dr.ellipse((w - inset - 11, inset + 5, w - inset - 5, inset + 11), fill=gold_dot)

    # Bottom-left & bottom-right
    dr.line([(inset, h - inset - bot_arm), (inset, h - inset), (inset + bot_arm, h - inset)], fill=(242, 198, 92, 95), width=2)
    dr.line([(w - inset - bot_arm, h - inset), (w - inset, h - inset), (w - inset, h - inset - bot_arm)], fill=(242, 198, 92, 95), width=2)

    return Image.alpha_composite(canvas, layer)


def _place_artwork_lower_stage(
    bg_image: Path,
    w: int,
    h: int,
    *,
    crop_bias: float = 0.68,
    min_top_y: int = 0,
) -> Image.Image:
    """Scale artwork cleanly to canvas width with rich warm color polish for seamless maroon blend."""
    art = Image.open(bg_image).convert("RGB")
    art = ImageEnhance.Color(art).enhance(1.07)
    art = ImageEnhance.Contrast(art).enhance(1.05)

    avail_h = h - min_top_y
    scale = max(w / art.width, avail_h / art.height)
    # If portrait artwork already spans >=80% of canvas height at width=w, prefer full-width framing to avoid cropping subjects
    if art.height * (w / art.width) >= avail_h * 0.78:
        new_w = w
        new_h = int(round(art.height * (w / art.width)))
    else:
        new_w = int(round(art.width * scale))
        new_h = int(round(art.height * scale))

    resized = art.resize((new_w, new_h), Image.Resampling.LANCZOS)
    x0 = max(0, (new_w - w) // 2)

    base = Image.new("RGBA", (w, h), (42, 4, 10, 255))
    if new_h <= avail_h:
        # Anchor artwork cleanly to bottom of canvas
        y_paste = h - new_h
        base.paste(resized.crop((x0, 0, x0 + w, new_h)).convert("RGBA"), (0, y_paste))
    else:
        overflow = new_h - avail_h
        crop_y = int(round(overflow * max(0.0, min(1.0, crop_bias))))
        crop_y = max(0, min(overflow, crop_y))
        base.paste(resized.crop((x0, crop_y, x0 + w, crop_y + avail_h)).convert("RGBA"), (0, min_top_y))
    return base


def _build_royal_maroon_curtain(
    w: int,
    h: int,
    *,
    y_solid: float,
    y_clear: float,
    glow_cy: float = 295.0,
    glow_ry: float = 370.0,
    bot_fade_start: float | None = None,
    bot_max_alpha: float = 205.0,
    full_solid: bool = False,
) -> Image.Image:
    """Create velvet deep royal maroon top curtain with crimson radial aura, subtle grain, and silky cosine melt."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    dx = (xx - w * 0.5) / (w * 0.58)
    dy = (yy - glow_cy) / glow_ry
    rad = np.clip(1.0 - np.sqrt(dx * dx + dy * dy), 0.0, 1.0) ** 1.65

    r_ch = 40.0 + rad * 66.0
    g_ch = 4.0 + rad * 13.0
    b_ch = 10.0 + rad * 18.0

    rng = np.random.default_rng(42)
    grain = rng.normal(0.0, 1.6, size=(h, w)).astype(np.float32)
    r_ch = np.clip(r_ch + grain, 0, 255)
    g_ch = np.clip(g_ch + grain * 0.5, 0, 255)
    b_ch = np.clip(b_ch + grain * 0.5, 0, 255)

    curtain = np.zeros((h, w, 4), dtype=np.uint8)
    curtain[:, :, 0] = r_ch.astype(np.uint8)
    curtain[:, :, 1] = g_ch.astype(np.uint8)
    curtain[:, :, 2] = b_ch.astype(np.uint8)

    if full_solid:
        curtain[:, :, 3] = 255
        return Image.fromarray(curtain, mode="RGBA")

    t_fade = np.clip((yy - y_solid) / max(1.0, (y_clear - y_solid)), 0.0, 1.0)
    alpha_top = np.power(0.5 * (1.0 + np.cos(np.pi * t_fade)), 1.15) * 255.0

    if bot_fade_start is not None and bot_max_alpha > 0:
        t_bot = np.clip((yy - bot_fade_start) / max(1.0, (h - bot_fade_start)), 0.0, 1.0)
        alpha_bot = (t_bot ** 1.65) * bot_max_alpha
        alpha = np.maximum(alpha_top, alpha_bot)
    else:
        alpha = alpha_top

    curtain[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return Image.fromarray(curtain, mode="RGBA")


# ---------------------------------------------------------------------------
# Typography Helpers (HarfBuzz / raqm Marathi-safe)
# ---------------------------------------------------------------------------

def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = ""
    for wd in words:
        cand = f"{cur} {wd}".strip()
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)

    # Avoid awkward single-word orphan on the last line when rebalancing keeps lines <= max_w
    if len(lines) >= 2 and len(lines[-1].split()) == 1:
        prev_words = lines[-2].split()
        if len(prev_words) >= 3:
            cand_last = f"{prev_words[-1]} {lines[-1]}"
            bb_last = draw.textbbox((0, 0), cand_last, font=font)
            if (bb_last[2] - bb_last[0]) <= max_w:
                lines[-2] = " ".join(prev_words[:-1])
                lines[-1] = cand_last
    return lines


def _fit_single_line(font_path: str, text: str, start_sz: int, max_w: int, min_sz: int = 28) -> ImageFont.FreeTypeFont:
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    sz = start_sz
    while sz > min_sz:
        f = ImageFont.truetype(font_path, sz)
        bb = dummy.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
        sz -= 2
    return ImageFont.truetype(font_path, min_sz)


def _fit_wrapped_lines(
    font_path: str,
    text: str,
    *,
    start_sz: int,
    min_sz: int,
    max_w: int,
    max_lines: int = 2,
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    sz = start_sz
    while sz >= min_sz:
        f = ImageFont.truetype(font_path, sz)
        lines = _wrap_lines(dummy, text, f, max_w)
        widest = max((dummy.textbbox((0, 0), ln, font=f)[2] - dummy.textbbox((0, 0), ln, font=f)[0]) for ln in lines) if lines else 0
        if len(lines) <= max_lines and widest <= max_w:
            return f, lines
        sz -= 2
    f = ImageFont.truetype(font_path, min_sz)
    return f, _wrap_lines(dummy, text, f, max_w)


def _render_gold_embossed_line(
    text: str,
    font: ImageFont.FreeTypeFont,
    *,
    stroke_width: int = 6,
    stroke_color: tuple[int, int, int, int] = (24, 5, 4, 255),
    grad_top: tuple[int, int, int] = (255, 242, 144),
    grad_mid: tuple[int, int, int] = (249, 193, 36),
    grad_bot: tuple[int, int, int] = (224, 138, 12),
    shadow_offset: tuple[int, int] = (0, 8),
    shadow_blur: int = 12,
    shadow_alpha: int = 190,
) -> tuple[Image.Image, int]:
    """Render a single Devanagari line with vertical metallic gold gradient, crisp dark stroke, and 3D drop shadow.

    Returns `(rgba_image, content_height_px)` so callers can stack multiple lines cleanly without padding drift.
    """
    pad = max(34, stroke_width * 4 + shadow_blur * 2)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bb = dummy.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    content_h = bb[3] - bb[1]
    tw = (bb[2] - bb[0]) + pad * 2
    th = content_h + pad * 2
    ox = pad - bb[0]
    oy = pad - bb[1]

    sh = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text(
        (ox + shadow_offset[0], oy + shadow_offset[1]),
        text,
        font=font,
        fill=(0, 0, 0, shadow_alpha),
        stroke_width=stroke_width,
        stroke_fill=(0, 0, 0, shadow_alpha),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))

    outline = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(outline).text(
        (ox, oy),
        text,
        font=font,
        fill=stroke_color,
        stroke_width=stroke_width,
        stroke_fill=stroke_color,
    )

    fill_mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(fill_mask).text((ox, oy), text, font=font, fill=255)

    m_arr = np.array(fill_mask)
    ys = np.where(m_arr > 20)[0]
    y0, y1 = (int(ys.min()), int(ys.max())) if len(ys) > 0 else (0, th - 1)
    span = max(1, y1 - y0)

    yy = np.clip((np.arange(th, dtype=np.float32) - y0) / span, 0.0, 1.0)
    rgb = np.zeros((th, tw, 3), dtype=np.uint8)
    top_arr = np.array(grad_top, dtype=np.float32)
    mid_arr = np.array(grad_mid, dtype=np.float32)
    bot_arr = np.array(grad_bot, dtype=np.float32)

    low_mask = yy <= 0.48
    t1 = np.clip(yy / 0.48, 0.0, 1.0)[:, None]
    t2 = np.clip((yy - 0.48) / 0.52, 0.0, 1.0)[:, None]
    col_1d = np.where(
        low_mask[:, None],
        top_arr * (1.0 - t1) + mid_arr * t1,
        mid_arr * (1.0 - t2) + bot_arr * t2,
    )
    rgb[:, :, :] = np.clip(col_1d[:, None, :], 0, 255).astype(np.uint8)

    grad_img = Image.fromarray(rgb, mode="RGB").convert("RGBA")
    grad_img.putalpha(fill_mask)

    out = Image.alpha_composite(sh, outline)
    out = Image.alpha_composite(out, grad_img)
    return out, content_h


def _render_crisp_text_line(
    text: str,
    font: ImageFont.FreeTypeFont,
    *,
    fill: tuple[int, int, int, int] = (255, 252, 245, 255),
    shadow_offset: tuple[int, int] = (0, 4),
    shadow_blur: int = 7,
    shadow_alpha: int = 195,
) -> tuple[Image.Image, int]:
    pad = 26
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bb = dummy.textbbox((0, 0), text, font=font)
    content_h = bb[3] - bb[1]
    tw = (bb[2] - bb[0]) + pad * 2
    th = content_h + pad * 2
    ox = pad - bb[0]
    oy = pad - bb[1]

    sh = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((ox + shadow_offset[0], oy + shadow_offset[1]), text, font=font, fill=(0, 0, 0, shadow_alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))

    fg = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    ImageDraw.Draw(fg).text((ox, oy), text, font=font, fill=fill)
    return Image.alpha_composite(sh, fg), content_h


def _draw_tapered_eyebrow(canvas: Image.Image, text: str, center_y: int, *, font_size: int = 25, max_w: int = 760) -> Image.Image:
    """Draw antique-gold series/step eyebrow flanked by tapered gold hairlines and diamond stops."""
    clean = (text or "").strip()
    if not clean:
        return canvas
    w, _ = canvas.size
    f_eye = _fit_single_line(FONT_EYEBROW, clean, start_sz=font_size, max_w=max_w, min_sz=19)
    dr = ImageDraw.Draw(canvas)
    ebb = dr.textbbox((0, 0), clean, font=f_eye)
    ew = ebb[2] - ebb[0]
    ex = (w - ew) // 2
    line_len = min(88, max(32, (w - ew - 160) // 2))
    gap = 20
    mid_y = center_y + 2

    if line_len >= 28:
        for i in range(line_len):
            a = int(185 * (i / line_len))
            dr.line([(ex - gap - line_len + i, mid_y), (ex - gap - line_len + i + 1, mid_y)], fill=(244, 202, 102, a), width=2)
        for i in range(line_len):
            a = int(185 * (1.0 - i / line_len))
            dr.line([(ex + ew + gap + i, mid_y), (ex + ew + gap + i + 1, mid_y)], fill=(244, 202, 102, a), width=2)
        for dx_c in (ex - gap - 4, ex + ew + gap + 4):
            dr.polygon([(dx_c, mid_y - 4), (dx_c + 4, mid_y), (dx_c, mid_y + 4), (dx_c - 4, mid_y)], fill=(249, 209, 98, 225))

    eye_img, _ = _render_crisp_text_line(
        clean,
        f_eye,
        fill=(246, 214, 134, 245),
        shadow_offset=(0, 2),
        shadow_blur=4,
        shadow_alpha=155,
    )
    canvas.alpha_composite(eye_img, ((w - eye_img.width) // 2, center_y - eye_img.height // 2))
    return canvas


def _draw_footer_signature(
    canvas: Image.Image,
    *,
    left_text: str = BRAND_TAGLINE,
    right_handle: str = BRAND_HANDLE,
    center_y: int | None = None,
) -> Image.Image:
    """Draw whisper-clean editorial bottom signature (Devanagari tagline + Poppins handle, zero bulky pill)."""
    w, h = canvas.size
    fy = (h - 50) if center_y is None else center_y
    f_deva = ImageFont.truetype(FONT_EYEBROW, 23)
    f_lat = ImageFont.truetype(FONT_LATIN_MED, 20)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

    part1 = (left_text or "").strip()
    sep = "   •   " if (part1 and right_handle) else ""
    part2 = (right_handle or "").strip()

    b1 = dummy.textbbox((0, 0), part1, font=f_deva) if part1 else (0, 0, 0, 0)
    bs = dummy.textbbox((0, 0), sep, font=f_deva) if sep else (0, 0, 0, 0)
    b2 = dummy.textbbox((0, 0), part2, font=f_lat) if part2 else (0, 0, 0, 0)

    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    ws = bs[2] - bs[0]
    w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
    tot_w = w1 + ws + w2
    fx = (w - tot_w) // 2

    y1 = fy - h1 // 2 - b1[1]
    y2 = fy - h2 // 2 - b2[1] - 1

    sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fsh = ImageDraw.Draw(sh_layer)
    if part1:
        fsh.text((fx - b1[0], y1 + 2), part1, font=f_deva, fill=(0, 0, 0, 225))
    if sep:
        fsh.text((fx + w1 - bs[0], y1 + 2), sep, font=f_deva, fill=(0, 0, 0, 225))
    if part2:
        fsh.text((fx + w1 + ws - b2[0], y2 + 2), part2, font=f_lat, fill=(0, 0, 0, 225))
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=4))
    out = Image.alpha_composite(canvas, sh_layer)

    dr = ImageDraw.Draw(out)
    if part1:
        dr.text((fx - b1[0], y1), part1, font=f_deva, fill=(250, 228, 174, 242))
    if sep:
        dr.text((fx + w1 - bs[0], y1), sep, font=f_deva, fill=(246, 198, 92, 220))
    if part2:
        dr.text((fx + w1 + ws - b2[0], y2), part2, font=f_lat, fill=(255, 250, 240, 238))
    return out


def _draw_ornate_gold_divider(canvas: Image.Image, center_y: int, half_w: int = 290) -> Image.Image:
    """Draw symmetric antique-gold ornamental filigree divider (for Slide 5 CTA end card)."""
    w, h = canvas.size
    cx = w // 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(layer)

    # Tapered horizontal wings
    wing_gap = 64
    wing_len = half_w - wing_gap
    for i in range(wing_len):
        t = i / max(1, wing_len)
        a = int(225 * (t ** 1.15))
        dr.line([(cx - half_w + i, center_y), (cx - half_w + i + 1, center_y)], fill=(238, 193, 94, a), width=3)
        dr.line([(cx + half_w - i, center_y), (cx + half_w - i - 1, center_y)], fill=(238, 193, 94, a), width=3)

    # Twin dots flanking central motif
    for dx in (-52, 52):
        dr.ellipse((cx + dx - 4, center_y - 4, cx + dx + 4, center_y + 4), fill=(246, 206, 108, 240))

    # Central lotus-diamond royal filigree motif
    dr.polygon(
        [(cx, center_y - 16), (cx + 12, center_y), (cx, center_y + 16), (cx - 12, center_y)],
        fill=(238, 190, 84, 245),
        outline=(255, 236, 162, 255),
    )
    dr.polygon(
        [(cx, center_y - 7), (cx + 6, center_y), (cx, center_y + 7), (cx - 6, center_y)],
        fill=(72, 12, 18, 255),
    )
    # Graceful curved side petals
    for sgn in (-1, 1):
        pts_top = [(cx + sgn * 14, center_y - 2), (cx + sgn * 28, center_y - 12), (cx + sgn * 40, center_y - 3)]
        pts_bot = [(cx + sgn * 14, center_y + 2), (cx + sgn * 28, center_y + 12), (cx + sgn * 40, center_y + 3)]
        dr.line(pts_top, fill=(244, 202, 102, 230), width=3, joint="curve")
        dr.line(pts_bot, fill=(244, 202, 102, 230), width=3, joint="curve")
        dr.ellipse((cx + sgn * 32 - 3, center_y - 3, cx + sgn * 32 + 3, center_y + 3), fill=(249, 214, 122, 235))

    return Image.alpha_composite(canvas, layer)


def _draw_gold_social_icons_row(canvas: Image.Image, center_y: int) -> Image.Image:
    """Draw supersampled antique-gold Instagram action icons (Heart, Comment, Share, Save) like Reference #7."""
    w, h = canvas.size
    ss = 3
    row_w, row_h = 340, 76
    img = Image.new("RGBA", (row_w * ss, row_h * ss), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    gold = (224, 182, 92, 245)

    cy = (row_h * ss) // 2
    xs = [46 * ss, 126 * ss, 208 * ss, 290 * ss]

    # 1. Heart icon
    hx = xs[0]
    r = 12 * ss
    dr.ellipse((hx - 2 * r + 2 * ss, cy - r - 4 * ss, hx + 2 * ss, cy + r - 4 * ss), fill=gold)
    dr.ellipse((hx - 2 * ss, cy - r - 4 * ss, hx + 2 * r - 2 * ss, cy + r - 4 * ss), fill=gold)
    dr.polygon([(hx - 2 * r + 3 * ss, cy - 1 * ss), (hx + 2 * r - 3 * ss, cy - 1 * ss), (hx, cy + 20 * ss)], fill=gold)

    # 2. Comment speech bubble
    cx2 = xs[1]
    br = 20 * ss
    dr.ellipse((cx2 - br, cy - br, cx2 + br, cy + br), fill=gold)
    dr.polygon([(cx2 + 6 * ss, cy + 12 * ss), (cx2 + 21 * ss, cy + 22 * ss), (cx2 + 17 * ss, cy + 4 * ss)], fill=gold)

    # 3. Paper-plane Share icon
    sx = xs[2]
    dr.polygon(
        [(sx - 21 * ss, cy - 14 * ss), (sx + 22 * ss, cy - 14 * ss), (sx + 2 * ss, cy + 22 * ss), (sx - 4 * ss, cy + 2 * ss)],
        fill=gold,
    )
    dr.line([(sx - 4 * ss, cy + 2 * ss), (sx + 18 * ss, cy - 12 * ss)], fill=(48, 6, 12, 255), width=4 * ss)

    # 4. Bookmark Save icon
    bx = xs[3]
    dr.polygon(
        [
            (bx - 16 * ss, cy - 20 * ss),
            (bx + 16 * ss, cy - 20 * ss),
            (bx + 16 * ss, cy + 21 * ss),
            (bx, cy + 8 * ss),
            (bx - 16 * ss, cy + 21 * ss),
        ],
        fill=gold,
    )

    icons = img.resize((row_w, row_h), Image.Resampling.LANCZOS)
    canvas.alpha_composite(icons, ((w - row_w) // 2, center_y - row_h // 2))
    return canvas


def _compose_hero_and_sub_block(
    canvas: Image.Image,
    *,
    hero_title: str,
    subtitle: str,
    start_y: int,
    hero_start_sz: int = 96,
    hero_min_sz: int = 60,
    hero_max_lines: int = 2,
    sub_start_sz: int = 41,
    sub_min_sz: int = 28,
    sub_max_lines: int = 2,
    max_w: int = 950,
    hero_gap: int = 12,
    sub_gap: int = 10,
    block_gap: int = 24,
) -> tuple[Image.Image, int]:
    """Stack embossed metallic-gold hero line(s) + crisp warm-white subtitle line(s), returning `(canvas, bottom_y)`."""
    w, _ = canvas.size

    # Prefer 1 commanding line if hero fits at >=72px; otherwise wrap cleanly into 2 balanced lines
    f_hero_1 = _fit_single_line(FONT_HERO, hero_title, start_sz=hero_start_sz, max_w=max_w, min_sz=70)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bb1 = dummy.textbbox((0, 0), hero_title, font=f_hero_1)
    if (bb1[2] - bb1[0]) <= max_w:
        f_hero, hero_lines = f_hero_1, [hero_title]
    else:
        f_hero, hero_lines = _fit_wrapped_lines(
            FONT_HERO,
            hero_title,
            start_sz=min(hero_start_sz - 6, 86),
            min_sz=hero_min_sz,
            max_w=max_w,
            max_lines=hero_max_lines,
        )

    cur_y = start_y
    for ln in hero_lines:
        img_ln, ch = _render_gold_embossed_line(ln, f_hero, stroke_width=6)
        cy = cur_y + ch // 2
        canvas.alpha_composite(img_ln, ((w - img_ln.width) // 2, cy - img_ln.height // 2))
        cur_y += ch + hero_gap

    cur_y = cur_y - hero_gap + block_gap

    clean_sub = (subtitle or "").strip()
    if clean_sub:
        f_sub, sub_lines = _fit_wrapped_lines(
            FONT_SUB,
            clean_sub,
            start_sz=sub_start_sz,
            min_sz=sub_min_sz,
            max_w=max_w - 20,
            max_lines=sub_max_lines,
        )
        for ln in sub_lines:
            img_ln, ch = _render_crisp_text_line(
                ln,
                f_sub,
                fill=(255, 252, 245, 255),
                shadow_offset=(0, 4),
                shadow_blur=8,
                shadow_alpha=215,
            )
            cy = cur_y + ch // 2
            canvas.alpha_composite(img_ln, ((w - img_ln.width) // 2, cy - img_ln.height // 2))
            cur_y += ch + sub_gap
        cur_y -= sub_gap

    return canvas, cur_y


# ---------------------------------------------------------------------------
# Public Renderers (Locked Royal Heritage v2)
# ---------------------------------------------------------------------------

def render_static_post(
    *,
    bg_image: Path,
    out_png: Path,
    lead_serif: str,
    hero_title: str,
    subline: str,
    pill_text: str = "विसरलेला सुवर्णकाळ",
    text_center_y: int = 415,
) -> Path:
    """Render 1080x1350 (4:5) Static Feed Post or Carousel Cover in the locked Royal Heritage v2 style."""
    w, h = 1080, 1350

    is_carousel_cover = "स्वाइप" in (pill_text or "")
    eyebrow = (lead_serif.rstrip(".… ").strip() if is_carousel_cover and lead_serif else pill_text) or lead_serif or "महाराष्ट्राची गाथा"
    footer_left = "पुढे स्वाइप करा" if is_carousel_cover else BRAND_TAGLINE

    # Pre-measure hero + subline height to place the maroon curtain melt dynamically right below text
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    f_try = _fit_single_line(FONT_HERO, hero_title, start_sz=96, max_w=950, min_sz=70)
    is_two_line_hero = (dummy.textbbox((0, 0), hero_title, font=f_try)[2] - dummy.textbbox((0, 0), hero_title, font=f_try)[0]) > 950
    y_solid = 536.0 if is_two_line_hero else 476.0
    y_clear = y_solid + 235.0

    canvas = _place_artwork_lower_stage(bg_image, w, h, crop_bias=0.68)
    curtain = _build_royal_maroon_curtain(
        w,
        h,
        y_solid=y_solid,
        y_clear=y_clear,
        glow_cy=295.0,
        glow_ry=370.0,
        bot_fade_start=1175.0,
        bot_max_alpha=205.0,
    )
    canvas = Image.alpha_composite(canvas, curtain)
    canvas = _draw_royal_corner_brackets(canvas)
    canvas = _place_royal_medallion(canvas, diameter=198, y_top=40)
    canvas = _draw_tapered_eyebrow(canvas, eyebrow, center_y=266, font_size=25)

    canvas, _ = _compose_hero_and_sub_block(
        canvas,
        hero_title=hero_title,
        subtitle=subline,
        start_y=308,
        hero_start_sz=96,
        hero_min_sz=62,
        sub_start_sz=41,
        sub_min_sz=28,
        block_gap=26,
    )

    canvas = _draw_footer_signature(canvas, left_text=footer_left, right_handle=BRAND_HANDLE)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def render_carousel_content_slide(
    *,
    bg_image: Path,
    out_png: Path,
    step_label: str,
    headline: str,
    body: str,
    slide_num: int,
    total_slides: int,
) -> Path:
    """Render a 1080x1350 (4:5) Carousel content slide in the locked Royal Heritage v2 style.

    Top royal maroon velvet zone holds the glowing Culture Gatha medallion, tapered gold step eyebrow,
    numbered metallic-gold headline (`१. ...`, `२. ...`, `३. ...`), and crisp warm-white story copy,
    melting seamlessly into the painted heritage scene below + clean gold pagination dots.
    """
    w, h = 1080, 1350

    # Prefix headline cleanly with Marathi point number (१., २., ३.) matching reference slides #5, #6, #8
    point_num = max(1, slide_num - 1)
    marathi_num = str(point_num).translate(_DEVANAGARI_DIGITS)
    clean_head = (headline or "").strip()
    if clean_head and not re.match(r"^[०-९0-9]+[.)\s]", clean_head):
        display_head = f"{marathi_num}. {clean_head}"
    else:
        display_head = clean_head

    # Measure text stack first so the royal maroon melt sits strictly below the last body line (zero text-over-clutter!)
    f_head, head_lines = _fit_wrapped_lines(
        FONT_HERO,
        display_head,
        start_sz=76,
        min_sz=54,
        max_w=950,
        max_lines=2,
    )
    f_body, body_lines = _fit_wrapped_lines(
        FONT_SUB,
        (body or "").strip(),
        start_sz=35,
        min_sz=26,
        max_w=920,
        max_lines=3,
    )

    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    head_hs = [dummy.textbbox((0, 0), ln, font=f_head, stroke_width=5)[3] - dummy.textbbox((0, 0), ln, font=f_head, stroke_width=5)[1] for ln in head_lines]
    body_hs = [dummy.textbbox((0, 0), ln, font=f_body)[3] - dummy.textbbox((0, 0), ln, font=f_body)[1] for ln in body_lines]

    start_y = 282
    est_h = (
        sum(head_hs) + max(0, len(head_hs) - 1) * 10
        + 20
        + sum(body_hs) + max(0, len(body_hs) - 1) * 10
    )
    text_bottom = start_y + est_h
    y_solid = min(645.0, float(text_bottom + 26))
    y_clear = min(890.0, y_solid + 225.0)

    canvas = _place_artwork_lower_stage(bg_image, w, h, crop_bias=0.72)
    curtain = _build_royal_maroon_curtain(
        w,
        h,
        y_solid=y_solid,
        y_clear=y_clear,
        glow_cy=310.0,
        glow_ry=410.0,
        bot_fade_start=1165.0,
        bot_max_alpha=210.0,
    )
    canvas = Image.alpha_composite(canvas, curtain)
    canvas = _draw_royal_corner_brackets(canvas)
    canvas = _place_royal_medallion(canvas, diameter=172, y_top=36)

    # Tapered antique-gold step eyebrow
    clean_step = (step_label or "").strip()
    canvas = _draw_tapered_eyebrow(canvas, clean_step, center_y=240, font_size=24)

    # Stack metallic-gold numbered headline + crisp warm-white body copy
    cur_y = start_y
    for ln in head_lines:
        img_ln, ch = _render_gold_embossed_line(ln, f_head, stroke_width=5, shadow_offset=(0, 7), shadow_blur=10)
        cy = cur_y + ch // 2
        canvas.alpha_composite(img_ln, ((w - img_ln.width) // 2, cy - img_ln.height // 2))
        cur_y += ch + 10

    cur_y += 12
    for ln in body_lines:
        img_ln, ch = _render_crisp_text_line(
            ln,
            f_body,
            fill=(255, 251, 242, 252),
            shadow_offset=(0, 3),
            shadow_blur=7,
            shadow_alpha=210,
        )
        cy = cur_y + ch // 2
        canvas.alpha_composite(img_ln, ((w - img_ln.width) // 2, cy - img_ln.height // 2))
        cur_y += ch + 10

    # Clean gold pagination dots above minimal handle
    dr = ImageDraw.Draw(canvas)
    dot_r = 6
    dot_step = 26
    tot_dots_w = (total_slides - 1) * dot_step
    dx0 = (w - tot_dots_w) // 2
    dot_y = h - 86
    for i in range(total_slides):
        cx = dx0 + i * dot_step
        is_active = (i + 1) == slide_num
        r = 8 if is_active else dot_r
        fill = (249, 206, 86, 255) if is_active else (255, 244, 218, 110)
        dr.ellipse((cx - r, dot_y - r, cx + r, dot_y + r), fill=fill)

    canvas = _draw_footer_signature(canvas, left_text="", right_handle=BRAND_HANDLE, center_y=h - 44)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def render_carousel_end_slide(*, out_png: Path, question_text: str) -> Path:
    """Render 1080x1350 (4:5) Royal Heritage CTA End Slide (matching Reference #7).

    Deep royal maroon velvet + glowing Culture Gatha circular medallion + embossed metallic-gold question
    + ornate gold filigree divider + crisp warm-white save/share CTA + antique-gold Instagram action icons
    + painted Maratha fort ramparts rising seamlessly along the bottom edge.
    """
    w, h = 1080, 1350

    # 1. Full velvet deep royal maroon canvas with radial crimson glow
    bg = _build_royal_maroon_curtain(w, h, y_solid=h, y_clear=h, glow_cy=420.0, glow_ry=520.0, full_solid=True)

    # 2. Blend painted Maratha fort ramparts along lower ~32% (seamless upward dissolve into maroon)
    if FORT_FOOTER_PATH.is_file():
        fort = Image.open(FORT_FOOTER_PATH).convert("RGB")
        fort = ImageEnhance.Color(fort).enhance(1.04)
        fw = w
        fh = int(round(fort.height * (w / fort.width)))
        fort_res = fort.resize((fw, fh), Image.Resampling.LANCZOS).convert("RGBA")

        # Vertical alpha mask: fully transparent at top of fort strip -> solid toward bottom ramparts
        f_arr = np.array(fort_res)
        fy = np.linspace(0.0, 1.0, fh, dtype=np.float32)[:, None]
        # Fade gently from y=18% to y=68% of the strip so the sky dissolves invisibly into the maroon bg
        mask_1d = np.clip((fy - 0.14) / 0.50, 0.0, 1.0)
        f_arr[:, :, 3] = (np.power(mask_1d, 1.25) * 235.0).astype(np.uint8)
        fort_masked = Image.fromarray(f_arr, mode="RGBA")

        paste_y = h - fh + 18
        fort_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        fort_layer.paste(fort_masked, (0, paste_y))
        bg = Image.alpha_composite(bg, fort_layer)

        # Gentle bottom edge shadow so footer tagline stays readable over fort stone
        bot_curtain = _build_royal_maroon_curtain(
            w, h, y_solid=-10.0, y_clear=0.0, bot_fade_start=1205.0, bot_max_alpha=185.0
        )
        bg = Image.alpha_composite(bg, bot_curtain)

    bg = _draw_royal_corner_brackets(bg)
    bg = _place_royal_medallion(bg, diameter=228, y_top=76)

    # 3. Split question_text cleanly at '?' so the hero question pops in metallic gold, and CTA sits below divider
    raw_q = (question_text or "").strip()
    if "?" in raw_q:
        q_main, q_tail = raw_q.split("?", 1)
        q_main = (q_main.strip() + "?").strip()
        q_tail = q_tail.strip()
    else:
        q_main = raw_q or "ही गोष्ट तुम्हाला कशी वाटली?"
        q_tail = ""

    f_q, q_lines = _fit_wrapped_lines(
        FONT_HERO,
        q_main,
        start_sz=68,
        min_sz=46,
        max_w=920,
        max_lines=3,
    )
    cur_y = 376 if len(q_lines) <= 2 else 348
    for ln in q_lines:
        img_ln, ch = _render_gold_embossed_line(ln, f_q, stroke_width=5, shadow_offset=(0, 7), shadow_blur=10)
        cy = cur_y + ch // 2
        bg.alpha_composite(img_ln, ((w - img_ln.width) // 2, cy - img_ln.height // 2))
        cur_y += ch + 14

    # 4. Ornate royal antique-gold filigree divider
    div_y = cur_y + 26
    bg = _draw_ornate_gold_divider(bg, center_y=div_y, half_w=300)

    # 5. Crisp warm-white engagement CTA lines
    cta_line1 = q_tail if q_tail else "कमेंटमध्ये तुमचा अनुभव नक्की सांगा!"
    cta_line2 = "हा इतिहास सेव्ह आणि शेअर करा."
    f_cta = _fit_single_line(FONT_SUB, cta_line1, start_sz=38, max_w=900, min_sz=28)

    cta_y = div_y + 44
    for cta_ln in (cta_line1, cta_line2):
        img_ln, ch = _render_crisp_text_line(
            cta_ln,
            f_cta,
            fill=(255, 252, 245, 255),
            shadow_offset=(0, 4),
            shadow_blur=8,
            shadow_alpha=200,
        )
        cy = cta_y + ch // 2
        bg.alpha_composite(img_ln, ((w - img_ln.width) // 2, cy - img_ln.height // 2))
        cta_y += ch + 14

    # 6. Antique-gold Instagram action icons row (Heart, Comment, Share, Save)
    icons_y = min(920, cta_y + 42)
    bg = _draw_gold_social_icons_row(bg, center_y=icons_y)

    # 7. Clean bottom editorial signature
    bg = _draw_footer_signature(bg, left_text=BRAND_TAGLINE, right_handle=BRAND_HANDLE, center_y=h - 46)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def render_reel_cover(
    *,
    bg_image: Path,
    out_png: Path,
    lead_serif: str,
    hero_title: str,
    subline: str,
    pill_text: str = "महाराष्ट्राची गूढकथा",
    text_center_y: int = 830,
) -> Path:
    """Render 1080x1920 Reel Cover (9:16 with 1080x1350 center grid-safe composition) in Royal Heritage v2 style."""
    w, h = 1080, 1920
    # Grid-safe 4:5 window inside 9:16 is y = 285 .. 1635
    canvas = _place_artwork_lower_stage(bg_image, w, h, crop_bias=0.62)
    curtain = _build_royal_maroon_curtain(
        w,
        h,
        y_solid=790.0,
        y_clear=1070.0,
        glow_cy=560.0,
        glow_ry=430.0,
        bot_fade_start=1520.0,
        bot_max_alpha=215.0,
    )
    canvas = Image.alpha_composite(canvas, curtain)
    canvas = _draw_royal_corner_brackets(canvas, inset=32, top_arm=56, bot_arm=40)
    canvas = _place_royal_medallion(canvas, diameter=204, y_top=318)
    canvas = _draw_tapered_eyebrow(canvas, pill_text or lead_serif, center_y=552, font_size=26)

    canvas, _ = _compose_hero_and_sub_block(
        canvas,
        hero_title=hero_title,
        subtitle=subline,
        start_y=596,
        hero_start_sz=100,
        hero_min_sz=64,
        sub_start_sz=42,
        sub_min_sz=30,
        block_gap=26,
    )

    canvas = _draw_footer_signature(canvas, left_text=BRAND_TAGLINE, right_handle=BRAND_HANDLE, center_y=1585)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def render_story(
    *,
    bg_image: Path,
    out_png: Path,
    lead_serif: str,
    hero_title: str,
    subline: str,
    cta_text: str = "नवीन रील आत्ताच पाहा",
    text_center_y: int = 805,
) -> Path:
    """Render 1080x1920 Story in the locked Royal Heritage v2 style (matches References #1 and #9)."""
    w, h = 1080, 1920
    canvas = _place_artwork_lower_stage(bg_image, w, h, crop_bias=0.65)
    curtain = _build_royal_maroon_curtain(
        w,
        h,
        y_solid=705.0,
        y_clear=1010.0,
        glow_cy=430.0,
        glow_ry=420.0,
        bot_fade_start=1680.0,
        bot_max_alpha=215.0,
    )
    canvas = Image.alpha_composite(canvas, curtain)
    canvas = _draw_royal_corner_brackets(canvas, inset=32, top_arm=56, bot_arm=40)
    canvas = _place_royal_medallion(canvas, diameter=204, y_top=140)
    canvas = _draw_tapered_eyebrow(canvas, (lead_serif or "").rstrip(".… ") or "नवीन रील", center_y=382, font_size=26)

    canvas, _ = _compose_hero_and_sub_block(
        canvas,
        hero_title=hero_title,
        subtitle=subline,
        start_y=432,
        hero_start_sz=100,
        hero_min_sz=64,
        sub_start_sz=43,
        sub_min_sz=30,
        block_gap=28,
    )

    canvas = _draw_footer_signature(canvas, left_text=cta_text or "नवीन रील आत्ताच पाहा", right_handle=BRAND_HANDLE, center_y=1760)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-render locked Royal Heritage v2 Static & Carousel for a date.")
    parser.add_argument("--date", required=True, help="Target date YYYY-MM-DD in brands/content_calendar.json")
    args = parser.parse_args()
    from automation.build_calendar_day import build_calendar_day

    build_calendar_day(args.date, animate_ai=False, force_rebuild=False, preserve_existing_static_carousel=False)


if __name__ == "__main__":
    main()
