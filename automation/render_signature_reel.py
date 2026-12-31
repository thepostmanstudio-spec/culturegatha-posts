"""Signature '@culturegatha' Neat & Clean Cinema Reel Renderer with Millisecond Word-by-Word Marathi Karaoke.

Builds a clean, original, unobtrusive 9:16 Marathi heritage cinema Reel:
- 6 distinct real AI motion clips (LTX-2.3 / Wan 2.2) joined by subtle 0.35s cinema dissolves (zero harsh loops)
- Tiny refined circular @culturegatha emblem in the top-right safe zone
- Clean 2.4s minimalist opening cinema title stamp (thin hairline + title, fades away smoothly)
- Small, neat, borderless word-by-word highlighted Marathi subtitles aligned to ElevenLabs `/with-timestamps`
  - style='bw_white_pill': Active spoken word pops in a crisp pure-white pill with jet-black text; surrounding words soft white
  - style='bw_ink_pill': Active spoken word pops in a crisp pure-black pill with pure-white text; surrounding words soft muted white
- Clean minimalist Culture Gatha End Card + ducked heritage tanpura BGM + subtle transition breath
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT

LOGO_PATH = REPO_ROOT / "assets" / "culturegatha" / "culturegatha_logo.png"
BGM_PATH = REPO_ROOT / "assets" / "audio" / "bgm" / "heritage_tanpura_ambient.wav"
FONT_DEVA_BOLD = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
FONT_DEVA_REG = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"
FONT_LATIN_BOLD = str(REPO_ROOT / "engine" / "fonts" / "Poppins-Bold.ttf")


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def _load_circular_logo(diameter: int, border_alpha: int = 0) -> Image.Image:
    """Load the official locked Culture Gatha RGBA circular logo preserving its exact maroon ring."""
    raw = Image.open(LOGO_PATH).convert("RGBA")
    side = min(raw.width, raw.height)
    sq = raw.crop(
        ((raw.width - side) // 2, (raw.height - side) // 2, (raw.width + side) // 2, (raw.height + side) // 2)
    ).resize((diameter, diameter), Image.Resampling.LANCZOS)
    # Only apply circular mask if source lacks transparency; never draw a synthetic ring over the official maroon border
    if raw.getchannel("A").getextrema()[0] == 255:
        mask = Image.new("L", (diameter, diameter), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, diameter - 1, diameter - 1), fill=255)
        out = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
        out.paste(sq, (0, 0), mask)
        return out
    return sq


def _build_base_hud_overlay(out_png: Path) -> None:
    """Static ultra-clean cinema HUD: subtle bottom readability gradient + official top-right logo."""
    w, h = 1080, 1920
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    # Subtle soft lower-third cinematic vignette for clean subtitle legibility (no harsh box!)
    grad_start = int(h * 0.68)
    yy = np.linspace(0.0, 1.0, h - grad_start)[:, None]
    alpha = (np.power(yy, 1.65) * 145).astype(np.uint8)
    arr[grad_start:, :, 0] = 8
    arr[grad_start:, :, 1] = 6
    arr[grad_start:, :, 2] = 6
    arr[grad_start:, :, 3] = alpha

    # Very subtle top vignette for opening breathing room
    top_end = int(h * 0.20)
    yt = np.linspace(1.0, 0.0, top_end)[:, None]
    arr[:top_end, :, 0] = 8
    arr[:top_end, :, 1] = 6
    arr[:top_end, :, 2] = 6
    arr[:top_end, :, 3] = (np.power(yt, 1.8) * 90).astype(np.uint8)

    hud = Image.fromarray(arr, mode="RGBA")
    logo_d = 160
    logo = _load_circular_logo(logo_d)
    # Soft ambient drop shadow behind the prominent Top-Center parchment circular logo
    sh_canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lx, ly = (w - logo_d) // 2, 122
    ImageDraw.Draw(sh_canvas).ellipse((lx + 2, ly + 6, lx + logo_d + 2, ly + logo_d + 6), fill=(0, 0, 0, 160))
    sh_canvas = sh_canvas.filter(ImageFilter.GaussianBlur(radius=12))
    hud = Image.alpha_composite(hud, sh_canvas)
    hud.alpha_composite(logo, (lx, ly))
    hud.save(out_png, "PNG")


def _build_opening_title_stamp(out_png: Path, series_label: str, title_text: str) -> None:
    """Refined, clean minimalist editorial title stamp (fades cleanly over 0.2s–2.5s)."""
    w, h = 1080, 420
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    draw = ImageDraw.Draw(img)

    f_eyebrow = ImageFont.truetype(FONT_DEVA_BOLD, 24)
    f_title = ImageFont.truetype(FONT_DEVA_BOLD, 54)

    # Eyebrow centered
    eb = draw.textbbox((0, 0), series_label, font=f_eyebrow)
    ew, eh = eb[2] - eb[0], eb[3] - eb[1]
    ex = (w - ew) // 2 - eb[0]
    ey = 148 - eb[1]
    sd.text((ex, ey + 3), series_label, font=f_eyebrow, fill=(0, 0, 0, 200))

    # Thin refined horizontal hairline
    line_y = 148 + eh + 20
    draw.line((w // 2 - 58, line_y, w // 2 + 58, line_y), fill=(245, 228, 198, 210), width=2)

    # Crisp clean Marathi title
    tb = draw.textbbox((0, 0), title_text, font=f_title)
    tw = tb[2] - tb[0]
    tx = (w - tw) // 2 - tb[0]
    ty = line_y + 20 - tb[1]
    sd.text((tx, ty + 4), title_text, font=f_title, fill=(0, 0, 0, 225))

    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=8))
    img = Image.alpha_composite(shadow_layer, img)
    draw = ImageDraw.Draw(img)
    draw.text((ex, ey), series_label, font=f_eyebrow, fill=(245, 228, 198, 225))
    draw.text((tx, ty), title_text, font=f_title, fill=(255, 255, 255, 250))
    img.save(out_png, "PNG")


def _build_minimal_end_card(out_png: Path, question_text: str) -> None:
    """Attractive, luxury heritage End Card: prominent 270px logo + large gold-accented Marathi titles + CTA pill."""
    w, h = 1080, 1920
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.sqrt(((xx - w / 2) / (w * 0.62)) ** 2 + ((yy - h * 0.44) / (h * 0.48)) ** 2)
    glow = np.clip(1.0 - dist, 0.0, 1.0) ** 1.85
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 0] = (24 + glow * 58).astype(np.uint8)
    arr[:, :, 1] = (10 + glow * 20).astype(np.uint8)
    arr[:, :, 2] = (8 + glow * 10).astype(np.uint8)
    arr[:, :, 3] = 255
    bg = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(bg)

    # Refined subtle heritage frame
    draw.rounded_rectangle((46, 46, w - 46, h - 46), radius=34, outline=(245, 228, 198, 80), width=2)
    draw.rounded_rectangle((58, 58, w - 58, h - 58), radius=28, outline=(249, 209, 66, 65), width=1)

    # Soft warm halo behind prominent centered 270px official logo
    logo_d = 270
    lx, ly = (w - logo_d) // 2, 415
    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((lx - 26, ly - 26, lx + logo_d + 26, ly + logo_d + 26), fill=(249, 209, 66, 45))
    halo = halo.filter(ImageFilter.GaussianBlur(radius=34))
    bg = Image.alpha_composite(bg, halo)
    logo = _load_circular_logo(logo_d)
    bg.alpha_composite(logo, (lx, ly))
    draw = ImageDraw.Draw(bg)

    # Bigger, bolder attractive question title (54px) with key words highlighted in Marigold Gold
    f_q = ImageFont.truetype(FONT_DEVA_BOLD, 54)
    lines, cur = [], ""
    for wd in question_text.split():
        cand = f"{cur} {wd}".strip()
        if draw.textlength(cand, font=f_q) <= 860 or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)

    gold_words = {"संक्रांतीला", "तिळगूळ", "खास", "बनतं?", "कमेंटमध्ये", "सांगा!", "लाडू", "वडी"}
    cur_y = 760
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
            fill = (249, 209, 66, 255) if (wd in gold_words or clean in gold_words) else (255, 252, 244, 255)
            draw.text((x, cur_y - bb_ln[1] + 4), wd, font=f_q, fill=(0, 0, 0, 175))
            draw.text((x, cur_y - bb_ln[1]), wd, font=f_q, fill=fill)
            x += wd_w + sp_w
        cur_y += ln_h + 24

    # Ornamental gold divider with central saffron diamond
    div_y = cur_y + 38
    draw.line((w // 2 - 220, div_y, w // 2 - 24, div_y), fill=(249, 209, 66, 190), width=3)
    draw.line((w // 2 + 24, div_y, w // 2 + 220, div_y), fill=(249, 209, 66, 190), width=3)
    draw.polygon(
        [(w // 2, div_y - 10), (w // 2 + 10, div_y), (w // 2, div_y + 10), (w // 2 - 10, div_y)],
        fill=(236, 77, 37, 255),
        outline=(249, 209, 66, 255),
    )

    # Large prominent brand tagline (48px Bold Marigold Gold)
    f_tag = ImageFont.truetype(FONT_DEVA_BOLD, 48)
    tag = "संस्कृतीचा अभिमान, परंपरेचा सन्मान !"
    tb = draw.textbbox((0, 0), tag, font=f_tag)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    tag_y = div_y + 52
    draw.text(((w - tw) // 2 - tb[0], tag_y - tb[1] + 4), tag, font=f_tag, fill=(0, 0, 0, 185))
    draw.text(((w - tw) // 2 - tb[0], tag_y - tb[1]), tag, font=f_tag, fill=(249, 209, 66, 255))

    # Attractive Saffron-Red Follow CTA Pill
    f_h = ImageFont.truetype(FONT_LATIN_BOLD, 38)
    handle = "Follow  @culturegatha"
    hb = draw.textbbox((0, 0), handle, font=f_h)
    hw, hh = hb[2] - hb[0], hb[3] - hb[1]
    pw, ph = hw + 84, hh + 38
    px, py = (w - pw) // 2, tag_y + th + 62
    # Pill drop shadow
    ps = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ps).rounded_rectangle((px, py + 6, px + pw, py + ph + 6), radius=ph // 2, fill=(0, 0, 0, 165))
    ps = ps.filter(ImageFilter.GaussianBlur(radius=12))
    bg = Image.alpha_composite(bg, ps)
    draw = ImageDraw.Draw(bg)
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=ph // 2, fill=(236, 77, 37, 255), outline=(249, 209, 66, 230), width=3)
    draw.text((px + 42 - hb[0], py + 19 - hb[1]), handle, font=f_h, fill=(255, 255, 255, 255))

    bg.convert("RGB").save(out_png, "PNG", optimize=True)


def _group_words_into_phrases(words: list[dict[str, Any]], max_words: int = 3, max_chars: int = 19) -> list[list[dict[str, Any]]]:
    """Group Marathi words into crisp, bold 2–3 word visual phrases so large 58px subtitles never shrink."""
    phrases: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    cur_len = 0

    for i, w in enumerate(words):
        txt = str(w["word"]).strip()
        if not txt:
            continue
        if txt in ("—", "-", "–"):
            if cur:
                phrases.append(cur)
                cur, cur_len = [], 0
            continue

        gap = (w["start"] - cur[-1]["end"]) if cur else 0.0
        if cur and (len(cur) >= max_words or cur_len + len(txt) + 1 > max_chars or gap > 0.42):
            phrases.append(cur)
            cur, cur_len = [], 0

        cur.append(w)
        cur_len += len(txt) + 1

        if txt.endswith((".", "?", "!", ",")) and len(cur) >= 2:
            phrases.append(cur)
            cur, cur_len = [], 0
        elif txt.endswith(("?", "!", ".")):
            phrases.append(cur)
            cur, cur_len = [], 0

    if cur:
        phrases.append(cur)
    return phrases


def _render_karaoke_strip(
    phrase_words: list[dict[str, Any]],
    active_idx: int,
    out_png: Path,
    *,
    style: str = "bw_white_pill",
) -> None:
    """Render a big, bold, super-readable 1080x280 transparent PNG with ONLY the active word highlighted."""
    w, h = 1080, 280
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    draw = ImageDraw.Draw(img)

    texts = [str(item["word"]) for item in phrase_words]
    word_gap = 22 if style.startswith("pip_frosted") else 18

    # --- BIG READABLE PiP FROSTED-PILL STYLE (zero horizontal jitter across word highlights!) ---
    if style.startswith("pip_frosted"):
        font_sz = 58
        while font_sz >= 44:
            font = ImageFont.truetype(FONT_DEVA_BOLD, font_sz)
            metrics: list[tuple[str, float, tuple[int, int, int, int]]] = []
            for t in texts:
                bb = draw.textbbox((0, 0), t, font=font, stroke_width=2)
                metrics.append((t, bb[2] - bb[0], bb))
            content_w = sum(tw for _, tw, _ in metrics) + word_gap * max(0, len(metrics) - 1)
            if content_w <= 920 or font_sz == 44:
                break
            font_sz -= 4

        # Measure consistent full-phrase height so pill height stays rock-steady across every word in phrase
        phrase_str = " ".join(texts)
        pbb = draw.textbbox((0, 0), phrase_str, font=font, stroke_width=2)
        line_h = max(62, pbb[3] - pbb[1])
        pill_pad_x = 38
        pill_pad_y = 22
        pill_w = content_w + pill_pad_x * 2
        pill_h = line_h + pill_pad_y * 2
        px0 = (w - pill_w) / 2.0
        py0 = (h - pill_h) / 2.0
        px1 = px0 + pill_w
        py1 = py0 + pill_h

        # Soft ambient drop shadow behind frosted pill
        sd.rounded_rectangle((px0, py0 + 6, px1, py1 + 6), radius=26, fill=(0, 0, 0, 145))
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=12))
        img = Image.alpha_composite(shadow, img)
        draw = ImageDraw.Draw(img)

        # High-contrast translucent smoky-charcoal frosted pill with warm gold hairline border
        draw.rounded_rectangle(
            (px0, py0, px1, py1),
            radius=26,
            fill=(16, 16, 20, 224),
            outline=(249, 209, 66, 95),
            width=2,
        )

        # Active spoken word highlight color (brand Luminous Marigold Gold default, or Emerald Green)
        active_color = (74, 214, 109, 255) if style == "pip_frosted_green" else (255, 218, 72, 255)
        cx = px0 + pill_pad_x
        text_top_y = py0 + pill_pad_y - pbb[1]
        for idx, (t, tw, bb) in enumerate(metrics):
            fill = active_color if idx == active_idx else (255, 255, 255, 255)
            draw.text(
                (cx - bb[0], text_top_y + 3),
                t,
                font=font,
                fill=(0, 0, 0, 165),
                stroke_width=2,
                stroke_fill=(0, 0, 0, 165),
            )
            draw.text(
                (cx - bb[0], text_top_y),
                t,
                font=font,
                fill=fill,
                stroke_width=2,
                stroke_fill=(0, 0, 0, 215),
            )
            cx += tw + word_gap

        img.save(out_png, "PNG")
        return

    font = ImageFont.truetype(FONT_DEVA_BOLD, 42)
    metrics = []
    for t in texts:
        bb = draw.textbbox((0, 0), t, font=font)
        metrics.append((t, bb[2] - bb[0], bb))

    # --- LEGACY B&W PER-WORD PILL STYLES ---
    pad_x = 16
    pad_y = 9
    word_gap = 18
    total_w = sum(tw for _, tw, _ in metrics) + word_gap * max(0, len(metrics) - 1) + (pad_x * 2 if active_idx >= 0 else 0)
    if total_w > 900:
        font = ImageFont.truetype(FONT_DEVA_BOLD, 30)
        metrics = []
        for t in texts:
            bb = draw.textbbox((0, 0), t, font=font)
            metrics.append((t, bb[2] - bb[0], bb))
        total_w = sum(tw for _, tw, _ in metrics) + word_gap * max(0, len(metrics) - 1) + (pad_x * 2 if active_idx >= 0 else 0)

    x = (w - total_w) / 2.0
    baseline_y = 96

    # Pass 1: drop shadow for crisp readability without any box
    cx = x
    for idx, (t, tw, bb) in enumerate(metrics):
        if idx == active_idx:
            cx += pad_x
        else:
            sd.text((cx - bb[0], baseline_y - bb[1] + 2), t, font=font, fill=(0, 0, 0, 235))
        cx += tw + (pad_x if idx == active_idx else 0) + word_gap

    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=5))
    img = Image.alpha_composite(shadow, img)
    draw = ImageDraw.Draw(img)

    # Pass 2: draw inactive words + crisp Black & White active-word pill
    cx = x
    for idx, (t, tw, bb) in enumerate(metrics):
        th = bb[3] - bb[1]
        if idx == active_idx:
            px0 = cx
            py0 = baseline_y - pad_y
            px1 = cx + tw + pad_x * 2
            py1 = baseline_y + th + pad_y
            if style == "bw_ink_pill":
                pill_fill = (12, 12, 12, 238)
                pill_outline = (255, 255, 255, 195)
                text_fill = (255, 255, 255, 255)
            else:
                pill_fill = (255, 255, 255, 248)
                pill_outline = None
                text_fill = (12, 12, 12, 255)

            draw.rounded_rectangle(
                (px0, py0, px1, py1),
                radius=12,
                fill=pill_fill,
                outline=pill_outline,
                width=2 if pill_outline else 0,
            )
            draw.text((px0 + pad_x - bb[0], baseline_y - bb[1]), t, font=font, fill=text_fill)
            cx = px1 + word_gap
        else:
            inactive_fill = (255, 255, 255, 155) if style == "bw_ink_pill" else (255, 255, 255, 205)
            draw.text((cx - bb[0], baseline_y - bb[1]), t, font=font, fill=inactive_fill)
            cx += tw + word_gap

    img.save(out_png, "PNG")


def _build_subtitle_track_video(
    words: list[dict[str, Any]],
    total_dur: float,
    work_dir: Path,
    *,
    style: str = "bw_white_pill",
    stop_before: float | None = None,
) -> Path:
    """Build an RGBA PNG-concat video stream with millisecond-exact word-by-word karaoke states."""
    phrases = _group_words_into_phrases(words, max_words=3, max_chars=19)
    blank_png = work_dir / f"sub_blank_{style}.png"
    Image.new("RGBA", (1080, 280), (0, 0, 0, 0)).save(blank_png, "PNG")

    cutoff = stop_before if stop_before is not None else total_dur
    # Build contiguous timeline of (png_path, duration)
    events: list[tuple[Path, float]] = []
    cursor = 0.0
    frame_idx = 0

    for p_idx, phrase in enumerate(phrases):
        p_start = float(phrase[0]["start"])
        if p_start >= cutoff:
            break
        if p_start > cursor + 0.02:
            events.append((blank_png, p_start - cursor))
            cursor = p_start

        for w_idx, wd in enumerate(phrase):
            w_start = max(cursor, float(wd["start"]))
            if w_start >= cutoff:
                break
            if w_start > cursor + 0.015:
                # Keep previous word's phrase visible (or current) softly during micro-gap
                prev_idx = max(0, w_idx - 1)
                png_gap = work_dir / f"sub_{style}_{frame_idx:04d}.png"
                frame_idx += 1
                _render_karaoke_strip(phrase, prev_idx, png_gap, style=style)
                events.append((png_gap, w_start - cursor))
                cursor = w_start

            # Determine active word end: hold cleanly until next word in phrase starts (or small tail)
            if w_idx + 1 < len(phrase):
                next_s = float(phrase[w_idx + 1]["start"])
                w_end = max(float(wd["end"]), min(next_s, float(wd["end"]) + 0.16))
            else:
                w_end = float(wd["end"]) + 0.18
            w_end = min(cutoff, w_end)
            dur = max(0.05, w_end - cursor)

            png_w = work_dir / f"sub_{style}_{frame_idx:04d}.png"
            frame_idx += 1
            _render_karaoke_strip(phrase, w_idx, png_w, style=style)
            events.append((png_w, dur))
            cursor += dur

    if total_dur > cursor + 0.02:
        events.append((blank_png, total_dur - cursor))

    concat_file = work_dir / f"sub_concat_{style}.txt"
    lines = []
    for p, d in events:
        lines.append(f"file '{p}'")
        lines.append(f"duration {d:.4f}")
    # Concat demuxer requires last file repeated once without duration
    if events:
        lines.append(f"file '{events[-1][0]}'")
    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    sub_mov = work_dir / f"sub_track_{style}.mov"
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-vf", "fps=30,format=rgba",
            "-c:v", "png",
            "-t", f"{total_dur:.3f}",
            str(sub_mov),
        ],
        check=True,
    )
    return sub_mov


def render_signature_reel(
    *,
    clip_paths: list[Path],
    vo_path: Path,
    timestamps_json: Path,
    out_mp4: Path,
    series_label: str = "सणामागची गोष्ट",
    opening_title: str = "तिळगूळ का देतात?",
    hook_style: str = "word_jump",
    hook_lead: str = "मकर संक्रांतीला...",
    hook_hero: str = "तिळगूळ",
    hook_subline: str = "का देतात?",
    end_question: str = "तुमच्या घरी संक्रांतीला काय खास बनतं? कमेंटमध्ये नक्की सांगा!",
    subtitle_style: str = "pip_frosted_gold",
    bgm_volume: float = 0.095,
    scene_durations: list[float] | None = None,
) -> Path:
    """Render a complete, clean, word-by-word synced @culturegatha signature cinema Reel."""
    from automation.hook_titles import build_kinetic_hook_mov

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    vo_dur = probe_duration(vo_path)
    ts_data = json.loads(timestamps_json.read_text(encoding="utf-8"))
    # Shift word timestamps by exact audio delay (0.12s) for zero-drift millisecond word sync
    vo_delay_sec = 0.12
    words = [
        {"word": w["word"], "start": round(float(w["start"]) + vo_delay_sec, 3), "end": round(float(w["end"]) + vo_delay_sec, 3)}
        for w in ts_data["words"]
    ]

    # Reserve final closing question sentence for the clean minimalist End Card
    end_card_start = max(vo_dur - 3.6, min(vo_dur * 0.80, 20.0))
    # Scan backwards through the last 35% of the VO for the closing question cue
    min_q_time = max(12.0, vo_dur * 0.65)
    for wd in reversed(words):
        t_st = float(wd.get("start", 0.0))
        if t_st < min_q_time:
            break
        tok = str(wd.get("word", ""))
        if any(cue in tok for cue in ("तुम्ही", "तुमच्या", "तुम्हाला", "तुमचा", "कमेंटमध्ये")):
            end_card_start = max(min_q_time, t_st - 0.15)
            # Keep walking back slightly if we hit कमेंटमध्ये to catch the question opener
            if "कमेंटमध्ये" not in tok:
                break

    total_dur = vo_dur + vo_delay_sec + 1.15
    end_card_dur = max(3.4, total_dur - end_card_start)

    # Check if ffmpeg supports xfade filter (added in ffmpeg 4.3+)
    has_xfade = False
    try:
        filt_chk = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True, check=True)
        has_xfade = "xfade" in filt_chk.stdout
    except Exception:
        has_xfade = False

    xfade_d = 0.35 if has_xfade else 0.0
    n_clips = len(clip_paths)
    raw_durs = [max(1.5, probe_duration(cp)) for cp in clip_paths]
    total_raw = sum(raw_durs)
    needed_cinema = end_card_start + xfade_d * (n_clips - 1)
    if scene_durations and len(scene_durations) == n_clips and sum(scene_durations) > 1.0:
        scale = needed_cinema / sum(scene_durations)
        clip_slots = [max(1.8, float(d) * scale) for d in scene_durations]
    else:
        clip_slots = [needed_cinema * (d / total_raw) for d in raw_durs]

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        prep_clips: list[Path] = []
        for idx, (cp, c_dur, slot_dur) in enumerate(zip(clip_paths, raw_durs, clip_slots)):
            pts = max(1.0, (slot_dur + 0.18) / max(0.5, c_dur))
            out_c = td_p / f"clip_{idx:02d}.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                    "-i", str(cp),
                    "-vf", (
                        f"setpts={pts:.4f}*PTS,"
                        f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
                        f"crop=1080:1920,"
                        f"unsharp=5:5:0.42:5:5:0.0,"
                        f"eq=contrast=1.04:saturation=1.05,"
                        f"fps=30,setsar=1,format=yuv420p"
                    ),
                    "-an", "-t", f"{slot_dur:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    str(out_c),
                ],
                check=True,
            )
            prep_clips.append(out_c)

        # Render End Card clip
        end_png = td_p / "end_card.png"
        _build_minimal_end_card(end_png, end_question)
        end_clip = td_p / "clip_end.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{end_card_dur + xfade_d:.3f}", "-i", str(end_png),
                "-vf", f"scale=1080:1920,fps=30,setsar=1,format=yuv420p,fade=t=out:st={max(0.2, end_card_dur + xfade_d - 0.5):.3f}:d=0.5",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                str(end_clip),
            ],
            check=True,
        )
        all_clips = prep_clips + [end_clip]
        all_slots = clip_slots + [end_card_dur + xfade_d]

        # Chain smooth 0.35s cinema xfade dissolves across all shots + end card (or concat if xfade unavailable)
        inp_args: list[str] = []
        for p in all_clips:
            inp_args += ["-i", str(p)]
        f_chain: list[str] = []
        if has_xfade:
            prev_lbl = "[0:v]"
            offset = all_slots[0] - xfade_d
            for i in range(1, len(all_clips)):
                next_lbl = f"[{i}:v]"
                out_lbl = "[cinema]" if i == len(all_clips) - 1 else f"[xf{i}]"
                f_chain.append(f"{prev_lbl}{next_lbl}xfade=transition=fade:duration={xfade_d:.2f}:offset={offset:.3f}{out_lbl}")
                prev_lbl = out_lbl
                offset += all_slots[i] - xfade_d
        else:
            inputs_str = "".join(f"[{i}:v]" for i in range(len(all_clips)))
            f_chain.append(f"{inputs_str}concat=n={len(all_clips)}:v=1:a=0[cinema]")

        # Build HUD, Kinetic Opening Hook Title, and Millisecond Word-by-Word Karaoke Track
        hud_png = td_p / "hud.png"
        _build_base_hud_overlay(hud_png)
        use_kinetic_hook = hook_style in ("lead_punch", "highlight_block", "word_jump")
        if use_kinetic_hook:
            hook_bg_sample = td_p / "hook_bg_sample.png"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                    "-ss", "0.5", "-i", str(prep_clips[0]),
                    "-frames:v", "1", str(hook_bg_sample),
                ],
                check=True,
            )
            hook_mov = build_kinetic_hook_mov(
                style=hook_style,
                out_mov=td_p / f"hook_{hook_style}.mov",
                work_dir=td_p,
                pill_or_lead=hook_lead,
                hero_word=hook_hero,
                subline=hook_subline,
                duration_sec=3.0,
                bg_image_path=hook_bg_sample if hook_bg_sample.is_file() else None,
            )
        else:
            title_png = td_p / "title_stamp.png"
            _build_opening_title_stamp(title_png, series_label, opening_title)

        sub_mov = _build_subtitle_track_video(
            words,
            total_dur,
            td_p,
            style=subtitle_style,
            stop_before=end_card_start - 0.08,
        )

        idx_hud = len(all_clips)
        idx_title = idx_hud + 1
        idx_sub = idx_hud + 2
        idx_vo = idx_hud + 3
        idx_bgm = idx_hud + 4

        inp_args += ["-loop", "1", "-t", f"{total_dur:.3f}", "-i", str(hud_png)]
        if use_kinetic_hook:
            inp_args += ["-i", str(hook_mov)]
        else:
            inp_args += ["-loop", "1", "-t", "2.8", "-i", str(title_png)]
        inp_args += [
            "-i", str(sub_mov),
            "-i", str(vo_path),
            "-stream_loop", "-1", "-i", str(BGM_PATH),
        ]

        # Composite HUD, Kinetic Hook Title (0.0s..3.0s) or Minimal Title, and Big Readable Word Karaoke
        f_chain += [
            f"[{idx_hud}:v]format=rgba,fade=t=out:st={max(0.5, end_card_start - 0.30):.3f}:d=0.35:alpha=1[hud]",
            "[cinema][hud]overlay=0:0:shortest=1[v1]",
        ]
        if use_kinetic_hook:
            f_chain += [
                f"[v1][{idx_title}:v]overlay=0:0:eof_action=pass:enable='lte(t,3.05)'[v2]",
            ]
        else:
            f_chain += [
                f"[{idx_title}:v]format=rgba,fade=t=in:st=0.15:d=0.40:alpha=1,fade=t=out:st=2.05:d=0.45:alpha=1[tamp]",
                "[v1][tamp]overlay=0:78:enable='between(t,0.15,2.55)'[v2]",
            ]
        f_chain += [
            f"[v2][{idx_sub}:v]overlay=0:1380:shortest=1,fade=t=in:st=0:d=0.25,format=yuv420p[vout]",
            f"[{idx_vo}:a]adelay={int(vo_delay_sec * 1000)}|{int(vo_delay_sec * 1000)},volume=1.16,aresample=44100[vo]",
            f"[{idx_bgm}:a]atrim=0:{total_dur:.3f},volume={bgm_volume},afade=t=in:st=0:d=1.0,afade=t=out:st={max(0.5, total_dur - 1.5):.3f}:d=1.5,aresample=44100[bgm]",
            "[vo][bgm]amix=inputs=2:duration=longest:dropout_transition=2,alimiter=limit=0.95[aout]",
        ]

        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                *inp_args,
                "-filter_complex", ";".join(f_chain),
                "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-maxrate", "3000k", "-bufsize", "6000k",
                "-r", "30", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{total_dur:.3f}",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
        )
    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Render @culturegatha signature clean cinema Reel with word-by-word Marathi karaoke.")
    parser.add_argument("--date", default="2026-12-29")
    parser.add_argument(
        "--style",
        choices=["pip_frosted_gold", "pip_frosted_green", "bw_white_pill", "bw_ink_pill"],
        default="pip_frosted_gold",
    )
    parser.add_argument(
        "--hook-style",
        choices=["word_jump", "lead_punch", "highlight_block", "minimal"],
        default="word_jump",
    )
    parser.add_argument("--hook-lead", default="मकर संक्रांतीला...")
    parser.add_argument("--hook-hero", default="तिळगूळ")
    parser.add_argument("--hook-subline", default="का देतात?")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    media_dir = MEDIA_DIR / args.date
    clips_dir = media_dir / "clips"
    candidates = [
        clips_dir / "scene_1.mp4",
        clips_dir / "scene_5.mp4",
        clips_dir / "scene_2.mp4",
        clips_dir / "scene_4.mp4",
        clips_dir / "scene_3.mp4",
        clips_dir / "scene_6.mp4",
    ]
    ordered = [p for p in candidates if p.is_file() and p.stat().st_size > 50_000]
    sample_dir = media_dir / "master_sample"
    out = render_signature_reel(
        clip_paths=ordered,
        vo_path=sample_dir / "vo_master_rahul_v4_mr.mp3",
        timestamps_json=sample_dir / "vo_word_timestamps.json",
        out_mp4=Path(args.out),
        subtitle_style=args.style,
        hook_style=args.hook_style,
        hook_lead=args.hook_lead,
        hook_hero=args.hook_hero,
        hook_subline=args.hook_subline,
    )
    print(f"SIGNATURE_REEL_OK hook={args.hook_style} style={args.style} clips={len(ordered)} out={out} dur={probe_duration(out):.2f}s size={out.stat().st_size / 1024 / 1024:.2f}MB")


if __name__ == "__main__":
    main()
