"""Unified '@culturegatha' Static Post, Reel Cover, Story & Carousel Renderer.

Matches the locked '@culturegatha' Reel Master Style 1-to-1:
- Official locked Culture Gatha circular logo centered prominently at the top (Top-Center)
- LOOK 3 (WORD JUMP) typographic hierarchy: Noto Serif lead-in + massive bold white Sans hero + Marigold Gold accent
- Sleek translucent smoky-charcoal frosted PiP pills (exact match to Reel subtitles)
- Bold Heritage CTA End Slide (centered warm-halo official logo + large gold-accented question + ornamental divider + Follow pill)

Produces:
- Static Feed Post (`1080x1350`, 4:5) -> `p1.png`
- Reel Cover (`1080x1920`, 9:16 with 1080x1350 grid-safe composition) -> `reel_cover.png`
- Story (`1080x1920`, 9:16) -> `story.png`
- Multi-Slide Carousel (`1080x1350` x 5 slides) -> `carousel/slide_1.png` .. `slide_5.png`
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT
from automation.hook_titles import (
    _build_local_hook_scrim,
    _render_text_layer,
    compute_zero_overlap_centers,
    render_adaptive_hook_layers,
)
from automation.render_signature_reel import (
    FONT_DEVA_BOLD,
    FONT_DEVA_REG,
    FONT_LATIN_BOLD,
    _load_circular_logo,
)

FONT_SERIF_REG = "/usr/share/fonts/truetype/noto/NotoSerifDevanagari-Regular.ttf"


def _cover_crop(img: Image.Image, target_w: int, target_h: int, focus_y: float = 0.5) -> Image.Image:
    im = img.convert("RGB")
    src_ratio = im.width / im.height
    dst_ratio = target_w / target_h
    if src_ratio > dst_ratio:
        new_h = target_h
        new_w = int(round(new_h * src_ratio))
    else:
        new_w = target_w
        new_h = int(round(new_w / src_ratio))
    resized = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    x0 = (new_w - target_w) // 2
    y0 = int(round((new_h - target_h) * max(0.0, min(1.0, focus_y))))
    y0 = max(0, min(new_h - target_h, y0))
    return resized.crop((x0, y0, x0 + target_w, y0 + target_h)).convert("RGBA")


def _apply_cinema_scrim(
    canvas: Image.Image,
    *,
    top_frac: float = 0.28,
    top_alpha: int = 135,
    bot_frac: float = 0.44,
    bot_alpha: int = 215,
) -> Image.Image:
    w, h = canvas.size
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 0] = 10
    arr[:, :, 1] = 6
    arr[:, :, 2] = 6

    top_h = int(h * top_frac)
    if top_h > 0:
        yt = np.linspace(1.0, 0.0, top_h)[:, None]
        arr[:top_h, :, 3] = np.maximum(arr[:top_h, :, 3], (np.power(yt, 1.6) * top_alpha).astype(np.uint8))

    bot_start = int(h * (1.0 - bot_frac))
    if bot_start < h:
        yb = np.linspace(0.0, 1.0, h - bot_start)[:, None]
        arr[bot_start:, :, 3] = np.maximum(arr[bot_start:, :, 3], (np.power(yb, 1.45) * bot_alpha).astype(np.uint8))

    return Image.alpha_composite(canvas, Image.fromarray(arr, mode="RGBA"))


def _place_top_center_logo(canvas: Image.Image, diameter: int, y_top: int) -> Image.Image:
    w, h = canvas.size
    logo = _load_circular_logo(diameter)
    lx = (w - diameter) // 2
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((lx + 2, y_top + 6, lx + diameter + 2, y_top + diameter + 6), fill=(0, 0, 0, 160))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=12))
    out = Image.alpha_composite(canvas, sh)
    out.alpha_composite(logo, (lx, y_top))
    return out


def _draw_frosted_pill(
    canvas: Image.Image,
    text: str,
    center_y: int,
    *,
    font_size: int = 30,
    text_fill: tuple[int, int, int, int] = (249, 209, 66, 255),
    latin_suffix: str = "",
) -> Image.Image:
    w, h = canvas.size
    f_deva = ImageFont.truetype(FONT_DEVA_BOLD, font_size)
    f_lat = ImageFont.truetype(FONT_LATIN_BOLD, font_size - 2)
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    b1 = dummy.textbbox((0, 0), text, font=f_deva)
    w1, h1 = b1[2] - b1[0], b1[3] - b1[1]
    gap = 14 if latin_suffix else 0
    if latin_suffix:
        b2 = dummy.textbbox((0, 0), latin_suffix, font=f_lat)
        w2, h2 = b2[2] - b2[0], b2[3] - b2[1]
    else:
        b2 = (0, 0, 0, 0)
        w2, h2 = 0, 0

    pad_x, pad_y = 32, 16
    pw = w1 + gap + w2 + pad_x * 2
    ph = max(h1, h2) + pad_y * 2
    px0, py0 = (w - pw) // 2, center_y - ph // 2
    px1, py1 = px0 + pw, py0 + ph

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((px0, py0 + 4, px1, py1 + 4), radius=20, fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=10))
    out = Image.alpha_composite(canvas, sh)
    dr = ImageDraw.Draw(out)
    dr.rounded_rectangle((px0, py0, px1, py1), radius=20, fill=(36, 36, 38, 192), outline=(255, 255, 255, 34), width=1)

    tx = px0 + pad_x
    ty1 = py0 + (ph - h1) // 2 - b1[1]
    dr.text((tx - b1[0], ty1 + 2), text, font=f_deva, fill=(0, 0, 0, 120))
    dr.text((tx - b1[0], ty1), text, font=f_deva, fill=text_fill)
    if latin_suffix:
        ty2 = py0 + (ph - h2) // 2 - b2[1]
        dr.text((tx + w1 + gap - b2[0], ty2 + 2), latin_suffix, font=f_lat, fill=(0, 0, 0, 120))
        dr.text((tx + w1 + gap - b2[0], ty2), latin_suffix, font=f_lat, fill=(255, 255, 255, 245))
    return out


def _wrap_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    lines, cur = [], ""
    for wd in text.split():
        cand = f"{cur} {wd}".strip()
        if draw.textlength(cand, font=font) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def _fit_font(font_path: str, text: str, start_sz: int, max_w: int, min_sz: int = 30) -> ImageFont.FreeTypeFont:
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    sz = start_sz
    while sz > min_sz:
        f = ImageFont.truetype(font_path, sz)
        bb = dummy.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
        sz -= 4
    return ImageFont.truetype(font_path, min_sz)


def render_static_post(
    *,
    bg_image: Path,
    out_png: Path,
    lead_serif: str,
    hero_title: str,
    subline: str,
    pill_text: str = "सणामागची गोष्ट",
    text_center_y: int = 415,
) -> Path:
    """Render 1080x1350 (4:5) Static Feed Post with Top-Center logo + background-adaptive zero-overlap LOOK 3 hook."""
    w, h = 1080, 1350
    canvas = _cover_crop(Image.open(bg_image), w, h, focus_y=0.58)
    canvas = _apply_cinema_scrim(canvas, top_frac=0.28, top_alpha=150, bot_frac=0.46, bot_alpha=230)

    y_lo = max(0.05, (text_center_y - 180) / float(h))
    y_hi = min(0.95, (text_center_y + 180) / float(h))
    (l1, l2, l3), pal = render_adaptive_hook_layers(
        lead_serif=lead_serif,
        hero_title=hero_title,
        subline=subline,
        bg_source=canvas,
        y_frac_range=(y_lo, y_hi),
        lead_size=44,
        hero_size=112,
        sub_size=44,
        max_w=920,
    )
    if pal["scrim_alpha"] > 5:
        scrim = _build_local_hook_scrim(w, h, center_y=text_center_y, band_half_h=205, rgb=pal["scrim_rgb"], max_alpha=pal["scrim_alpha"])
        canvas = Image.alpha_composite(canvas, scrim)

    canvas = _place_top_center_logo(canvas, diameter=152, y_top=48)
    y1, y2, y3 = compute_zero_overlap_centers([l1, l2, l3], center_y=text_center_y, gaps=(22, 22))
    canvas.alpha_composite(l1, ((w - l1.width) // 2, y1 - l1.height // 2))
    canvas.alpha_composite(l2, ((w - l2.width) // 2, y2 - l2.height // 2))
    canvas.alpha_composite(l3, ((w - l3.width) // 2, y3 - l3.height // 2))

    canvas = _draw_frosted_pill(canvas, pill_text, center_y=1246, font_size=28, latin_suffix="·  @culturegatha")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def render_reel_cover(
    *,
    bg_image: Path,
    out_png: Path,
    lead_serif: str,
    hero_title: str,
    subline: str,
    pill_text: str = "सणामागची गोष्ट",
    text_center_y: int = 830,
) -> Path:
    """Render 1080x1920 Reel Cover (background-adaptive, zero-overlap, inside 1080x1350 center safe-zone)."""
    w, h = 1080, 1920
    canvas = _cover_crop(Image.open(bg_image), w, h, focus_y=0.52)
    canvas = _apply_cinema_scrim(canvas, top_frac=0.32, top_alpha=150, bot_frac=0.38, bot_alpha=215)

    y_lo = max(0.05, (text_center_y - 210) / float(h))
    y_hi = min(0.95, (text_center_y + 210) / float(h))
    (l1, l2, l3), pal = render_adaptive_hook_layers(
        lead_serif=lead_serif,
        hero_title=hero_title,
        subline=subline,
        bg_source=canvas,
        y_frac_range=(y_lo, y_hi),
        lead_size=50,
        hero_size=124,
        sub_size=46,
        max_w=940,
    )
    if pal["scrim_alpha"] > 5:
        scrim = _build_local_hook_scrim(w, h, center_y=text_center_y, band_half_h=235, rgb=pal["scrim_rgb"], max_alpha=pal["scrim_alpha"])
        canvas = Image.alpha_composite(canvas, scrim)

    canvas = _place_top_center_logo(canvas, diameter=168, y_top=322)
    y1, y2, y3 = compute_zero_overlap_centers([l1, l2, l3], center_y=text_center_y, gaps=(26, 24))
    canvas.alpha_composite(l1, ((w - l1.width) // 2, y1 - l1.height // 2))
    canvas.alpha_composite(l2, ((w - l2.width) // 2, y2 - l2.height // 2))
    canvas.alpha_composite(l3, ((w - l3.width) // 2, y3 - l3.height // 2))

    canvas = _draw_frosted_pill(canvas, pill_text, center_y=1510, font_size=30, latin_suffix="·  @culturegatha")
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
    """Render 1080x1920 Story with Top-Center 160px logo + background-adaptive zero-overlap hook + PiP CTA pill."""
    w, h = 1080, 1920
    canvas = _cover_crop(Image.open(bg_image), w, h, focus_y=0.52)
    canvas = _apply_cinema_scrim(canvas, top_frac=0.28, top_alpha=150, bot_frac=0.38, bot_alpha=225)

    y_lo = max(0.05, (text_center_y - 210) / float(h))
    y_hi = min(0.95, (text_center_y + 210) / float(h))
    (l1, l2, l3), pal = render_adaptive_hook_layers(
        lead_serif=lead_serif,
        hero_title=hero_title,
        subline=subline,
        bg_source=canvas,
        y_frac_range=(y_lo, y_hi),
        lead_size=50,
        hero_size=122,
        sub_size=46,
        max_w=940,
    )
    if pal["scrim_alpha"] > 5:
        scrim = _build_local_hook_scrim(w, h, center_y=text_center_y, band_half_h=235, rgb=pal["scrim_rgb"], max_alpha=pal["scrim_alpha"])
        canvas = Image.alpha_composite(canvas, scrim)

    canvas = _place_top_center_logo(canvas, diameter=160, y_top=140)
    y1, y2, y3 = compute_zero_overlap_centers([l1, l2, l3], center_y=text_center_y, gaps=(26, 24))
    canvas.alpha_composite(l1, ((w - l1.width) // 2, y1 - l1.height // 2))
    canvas.alpha_composite(l2, ((w - l2.width) // 2, y2 - l2.height // 2))
    canvas.alpha_composite(l3, ((w - l3.width) // 2, y3 - l3.height // 2))

    canvas = _draw_frosted_pill(canvas, cta_text, center_y=1520, font_size=32, latin_suffix="·  @culturegatha")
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
    """Render a 1080x1350 (4:5) Carousel content slide with Top-Center logo + sleek frosted lower-third story card."""
    w, h = 1080, 1350
    canvas = _cover_crop(Image.open(bg_image), w, h, focus_y=0.45)
    canvas = _apply_cinema_scrim(canvas, top_frac=0.25, top_alpha=140, bot_frac=0.52, bot_alpha=235)
    canvas = _place_top_center_logo(canvas, diameter=136, y_top=44)

    # Frosted dark-charcoal editorial card in lower third (matches PiP subtitle glass aesthetic)
    dr_tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    f_step = ImageFont.truetype(FONT_DEVA_BOLD, 28)
    f_head = ImageFont.truetype(FONT_DEVA_BOLD, 48)
    f_body = ImageFont.truetype(FONT_DEVA_REG, 34)

    h_lines = _wrap_lines(dr_tmp, headline, f_head, 840)
    b_lines = _wrap_lines(dr_tmp, body, f_body, 840)

    sb = dr_tmp.textbbox((0, 0), step_label, font=f_step)
    step_h = sb[3] - sb[1]
    head_hs = [dr_tmp.textbbox((0, 0), ln, font=f_head)[3] - dr_tmp.textbbox((0, 0), ln, font=f_head)[1] for ln in h_lines]
    body_hs = [dr_tmp.textbbox((0, 0), ln, font=f_body)[3] - dr_tmp.textbbox((0, 0), ln, font=f_body)[1] for ln in b_lines]

    content_h = step_h + 22 + sum(head_hs) + max(0, len(h_lines) - 1) * 14 + 24 + sum(body_hs) + max(0, len(b_lines) - 1) * 14
    pad_y = 42
    card_h = content_h + pad_y * 2
    card_x0, card_x1 = 68, w - 68
    card_y1 = 1236
    card_y0 = card_y1 - card_h

    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((card_x0, card_y0 + 6, card_x1, card_y1 + 6), radius=30, fill=(0, 0, 0, 130))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=14))
    canvas = Image.alpha_composite(canvas, sh)
    dr = ImageDraw.Draw(canvas)
    dr.rounded_rectangle((card_x0, card_y0, card_x1, card_y1), radius=30, fill=(28, 26, 26, 206), outline=(249, 209, 66, 95), width=2)

    cur_y = card_y0 + pad_y
    sw = sb[2] - sb[0]
    dr.text(((w - sw) // 2 - sb[0], cur_y - sb[1]), step_label, font=f_step, fill=(249, 209, 66, 255))
    cur_y += step_h + 22

    for ln, lh in zip(h_lines, head_hs):
        bb = dr.textbbox((0, 0), ln, font=f_head)
        lw = bb[2] - bb[0]
        dr.text(((w - lw) // 2 - bb[0], cur_y - bb[1]), ln, font=f_head, fill=(255, 255, 255, 255))
        cur_y += lh + 14
    cur_y += 10

    for ln, lh in zip(b_lines, body_hs):
        bb = dr.textbbox((0, 0), ln, font=f_body)
        lw = bb[2] - bb[0]
        dr.text(((w - lw) // 2 - bb[0], cur_y - bb[1]), ln, font=f_body, fill=(242, 232, 214, 242))
        cur_y += lh + 14

    dot_r = 6
    dot_gap = 24
    tot_dots_w = total_slides * (dot_r * 2) + (total_slides - 1) * (dot_gap - dot_r * 2)
    dx0 = (w - tot_dots_w) // 2
    for i in range(total_slides):
        cx = dx0 + i * dot_gap + dot_r
        cy = 1286
        fill = (249, 209, 66, 255) if (i + 1) == slide_num else (255, 255, 255, 95)
        r = 8 if (i + 1) == slide_num else dot_r
        dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def render_carousel_end_slide(*, out_png: Path, question_text: str) -> Path:
    """Render 1080x1350 (4:5) Bold Heritage CTA End Slide matching the locked Reel End Card."""
    w, h = 1080, 1350
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.sqrt(((xx - w / 2) / (w * 0.62)) ** 2 + ((yy - h * 0.42) / (h * 0.52)) ** 2)
    glow = np.clip(1.0 - dist, 0.0, 1.0) ** 1.85
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 0] = (24 + glow * 58).astype(np.uint8)
    arr[:, :, 1] = (10 + glow * 20).astype(np.uint8)
    arr[:, :, 2] = (8 + glow * 10).astype(np.uint8)
    arr[:, :, 3] = 255
    bg = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(bg)

    draw.rounded_rectangle((40, 40, w - 40, h - 40), radius=30, outline=(245, 228, 198, 85), width=2)
    draw.rounded_rectangle((52, 52, w - 52, h - 52), radius=24, outline=(249, 209, 66, 65), width=1)

    logo_d = 236
    lx, ly = (w - logo_d) // 2, 190
    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((lx - 24, ly - 24, lx + logo_d + 24, ly + logo_d + 24), fill=(249, 209, 66, 45))
    halo = halo.filter(ImageFilter.GaussianBlur(radius=30))
    bg = Image.alpha_composite(bg, halo)
    bg.alpha_composite(_load_circular_logo(logo_d), (lx, ly))
    draw = ImageDraw.Draw(bg)

    f_q = ImageFont.truetype(FONT_DEVA_BOLD, 50)
    lines = _wrap_lines(draw, question_text, f_q, 860)
    gold_words = {"कमेंटमध्ये", "नक्की", "सांगा!", "लिहा!", "खास", "कोणता?", "कोणती?", "कोणतं?"}
    cur_y = 505
    sp_w = draw.textlength(" ", font=f_q)
    for ln in lines:
        wds = ln.split()
        ws = [draw.textlength(wd, font=f_q) for wd in wds]
        tot_w = sum(ws) + sp_w * max(0, len(wds) - 1)
        x = (w - tot_w) / 2.0
        bb_ln = draw.textbbox((0, 0), ln, font=f_q)
        ln_h = bb_ln[3] - bb_ln[1]
        for wd, wd_w in zip(wds, ws):
            clean = wd.strip(".,!?-—")
            is_gold = (wd in gold_words or clean in gold_words or wd.endswith("?"))
            fill = (249, 209, 66, 255) if is_gold else (255, 252, 244, 255)
            draw.text((x, cur_y - bb_ln[1] + 4), wd, font=f_q, fill=(0, 0, 0, 175))
            draw.text((x, cur_y - bb_ln[1]), wd, font=f_q, fill=fill)
            x += wd_w + sp_w
        cur_y += ln_h + 22

    div_y = cur_y + 34
    draw.line((w // 2 - 220, div_y, w // 2 - 24, div_y), fill=(249, 209, 66, 190), width=3)
    draw.line((w // 2 + 24, div_y, w // 2 + 220, div_y), fill=(249, 209, 66, 190), width=3)
    draw.polygon(
        [(w // 2, div_y - 10), (w // 2 + 10, div_y), (w // 2, div_y + 10), (w // 2 - 10, div_y)],
        fill=(236, 77, 37, 255),
        outline=(249, 209, 66, 255),
    )

    f_tag = ImageFont.truetype(FONT_DEVA_BOLD, 44)
    tag = "संस्कृतीचा अभिमान, परंपरेचा सन्मान !"
    tb = draw.textbbox((0, 0), tag, font=f_tag)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    tag_y = div_y + 46
    draw.text(((w - tw) // 2 - tb[0], tag_y - tb[1] + 4), tag, font=f_tag, fill=(0, 0, 0, 185))
    draw.text(((w - tw) // 2 - tb[0], tag_y - tb[1]), tag, font=f_tag, fill=(249, 209, 66, 255))

    f_h = ImageFont.truetype(FONT_LATIN_BOLD, 36)
    handle = "Follow  @culturegatha"
    hb = draw.textbbox((0, 0), handle, font=f_h)
    hw, hh = hb[2] - hb[0], hb[3] - hb[1]
    pw, ph = hw + 80, hh + 34
    px, py = (w - pw) // 2, tag_y + th + 54
    ps = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ps).rounded_rectangle((px, py + 6, px + pw, py + ph + 6), radius=ph // 2, fill=(0, 0, 0, 165))
    ps = ps.filter(ImageFilter.GaussianBlur(radius=12))
    bg = Image.alpha_composite(bg, ps)
    draw = ImageDraw.Draw(bg)
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=ph // 2, fill=(236, 77, 37, 255), outline=(249, 209, 66, 230), width=3)
    draw.text((px + 40 - hb[0], py + 17 - hb[1]), handle, font=f_h, fill=(255, 255, 255, 255))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(out_png, "PNG", optimize=True)
    return out_png


def build_2026_12_29_static_and_carousel() -> dict[str, Any]:
    """Generate the complete locked Static Post, Reel Cover, Story & 5-Slide Carousel for 2026-12-29."""
    frames = MEDIA_DIR / "2026-12-29" / "frames"
    out_dir = POSTS_DIR / "2026-12-29"
    car_dir = out_dir / "carousel"
    car_dir.mkdir(parents=True, exist_ok=True)

    p1 = render_static_post(
        bg_image=frames / "scene_1_tilgul_thali.jpg",
        out_png=out_dir / "p1.png",
        lead_serif="मकर संक्रांतीला...",
        hero_title="तिळगूळ",
        subline="का देतात?",
        pill_text="सणामागची गोष्ट",
    )
    cover = render_reel_cover(
        bg_image=frames / "scene_1_tilgul_thali.jpg",
        out_png=out_dir / "reel_cover.png",
        lead_serif="मकर संक्रांतीला...",
        hero_title="तिळगूळ",
        subline="का देतात?",
        pill_text="सणामागची गोष्ट",
    )
    story = render_story(
        bg_image=frames / "scene_4_kadhai_tilgul.jpg",
        out_png=out_dir / "story.png",
        lead_serif="मकर संक्रांतीला...",
        hero_title="तिळगूळ",
        subline="का देतात?",
        cta_text="नवीन रील आत्ताच पाहा",
    )

    # 5-Slide Carousel (Slide 1 Cover + Slides 2-4 Story + Slide 5 Bold Heritage CTA)
    s1 = render_static_post(
        bg_image=frames / "scene_1_tilgul_thali.jpg",
        out_png=car_dir / "slide_1.png",
        lead_serif="मकर संक्रांतीला...",
        hero_title="तिळगूळ",
        subline="का देतात?",
        pill_text="पुढे स्वाइप करा",
    )
    s2 = render_carousel_content_slide(
        bg_image=frames / "scene_2_uttarayan_wada.jpg",
        out_png=car_dir / "slide_2.png",
        step_label="०१  —  उत्तरायण आणि थंडी",
        headline="सूर्य उत्तरायणात प्रवेश करतो",
        body="जानेवारीत थंडी अगदी शिगेला असते. या बदलाच्या काळात शरीराला आतून उब आणि शक्तीची सर्वाधिक गरज असते.",
        slide_num=2,
        total_slides=5,
    )
    s3 = render_carousel_content_slide(
        bg_image=frames / "scene_4_kadhai_tilgul.jpg",
        out_png=car_dir / "slide_3.png",
        step_label="०२  —  आयुर्वेदिक विज्ञान",
        headline="तीळ आणि गुळाची नैसर्गिक उब",
        body="तीळ हे उष्ण प्रकृतीचे असतात, तर गूळ शरीराला झटपट ऊर्जा आणि रोगप्रतिकारक शक्ती देतो.",
        slide_num=3,
        total_slides=5,
    )
    s4 = render_carousel_content_slide(
        bg_image=frames / "scene_3_family_tilgul.jpg",
        out_png=car_dir / "slide_4.png",
        step_label="०३  —  नात्यातला गोडवा",
        headline="तिळगूळ घ्या, गोड गोड बोला!",
        body="सगळे रुसवे-फुगवे विसरून नात्यांमध्ये पुन्हा गोडवा जपण्याची ही आपली समृद्ध मराठी परंपरा आहे.",
        slide_num=4,
        total_slides=5,
    )
    s5 = render_carousel_end_slide(
        out_png=car_dir / "slide_5.png",
        question_text="तुमच्या घरी संक्रांतीला काय खास बनतं? कमेंटमध्ये नक्की सांगा!",
    )
    return {"p1": p1, "reel_cover": cover, "story": story, "carousel": [s1, s2, s3, s4, s5]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Render unified @culturegatha Static Post, Cover, Story & Carousel.")
    parser.add_argument("--date", default="2026-12-29")
    args = parser.parse_args()
    if args.date == "2026-12-29":
        res = build_2026_12_29_static_and_carousel()
        print("STATIC_CAROUSEL_OK", {k: (len(v) if isinstance(v, list) else str(v)) for k, v in res.items()})


if __name__ == "__main__":
    main()
