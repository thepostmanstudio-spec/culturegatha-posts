"""Reusable automated AI motion-clip Reel stitcher strictly for @culturegatha.

Takes 3 AI-generated 9:16 motion clips (automatically generated via Lightricks LTX-2.3 /
Wan 2.2 14B Hugging Face ZeroGPU, Fal.ai, Kling, Runway, Luma, or Veo — or supplied via --clips),
pairs them with locked Rahul Patil (jNh7ZaswMsnIxNBrjgva, eleven_v4, language_code='mr')
Marathi voiceover segments, renders 2-beat gold-highlighted Marathi subtitles + crisp dual-font
Devanagari/Latin footer, blends seamless slow-motion ping-pong pacing (zero jump cuts), mixes
ducked heritage tanpura BGM + transition SFX, and appends the Culture Gatha End Card.

Usage:
    python3 -m automation.stitch_motion_reel --date 2026-12-29
    python3 -m automation.stitch_motion_reel --date 2026-12-29 --clips c1.mp4 c2.mp4 c3.mp4
"""
from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT
from automation.media_pipeline import animate_visual_clip

LOGO_PATH = REPO_ROOT / "assets" / "culturegatha" / "culturegatha_logo.png"
BGM_PATH = REPO_ROOT / "assets" / "audio" / "bgm" / "heritage_tanpura_ambient.wav"
SFX_WHOOSH_PATH = REPO_ROOT / "assets" / "audio" / "sfx" / "whoosh.wav"
FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"
FONT_LATIN_BOLD = str(REPO_ROOT / "engine" / "fonts" / "Poppins-Bold.ttf")


def _load_circular_logo(diameter: int) -> Image.Image:
    raw = Image.open(LOGO_PATH).convert("RGBA")
    side = min(raw.width, raw.height)
    sq = raw.crop(
        ((raw.width - side) // 2, (raw.height - side) // 2, (raw.width + side) // 2, (raw.height + side) // 2)
    ).resize((diameter, diameter), Image.Resampling.LANCZOS)
    mask = Image.new("L", (diameter, diameter), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, diameter - 1, diameter - 1), fill=255)
    out = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)
    ImageDraw.Draw(out).ellipse((2, 2, diameter - 3, diameter - 3), outline=(249, 209, 66, 235), width=4)
    return out


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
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


def _draw_centered_highlighted(
    draw: ImageDraw.ImageDraw,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    w: int,
    highlight_words: set[str],
    sw: int = 4,
    gap: int = 16,
    max_w: int = 860,
) -> int:
    cur_y = y
    for line in _wrap_text(draw, text, font, max_w):
        words = line.split()
        sp_w = draw.textlength(" ", font=font)
        word_ws = [draw.textlength(wd, font=font) for wd in words]
        total_w = sum(word_ws) + sp_w * max(0, len(words) - 1)
        x = (w - total_w) / 2
        bb_line = draw.textbbox((0, 0), line, font=font, stroke_width=sw)
        line_h = bb_line[3] - bb_line[1]
        for wd, wd_w in zip(words, word_ws):
            clean = wd.strip(".,!?-—")
            fill = (249, 209, 66, 255) if clean in highlight_words else (255, 250, 238, 255)
            draw.text(
                (x, cur_y - bb_line[1]),
                wd,
                font=font,
                fill=fill,
                stroke_width=sw,
                stroke_fill=(28, 6, 8, 245),
            )
            x += wd_w + sp_w
        cur_y += line_h + gap
    return cur_y


def _draw_dual_font_footer(draw: ImageDraw.ImageDraw, w: int, y_top: int) -> None:
    """Draw Marathi tagline in Devanagari font + @culturegatha in Latin Poppins font (zero tofu boxes)."""
    f_deva = ImageFont.truetype(FONT_BOLD, 25)
    f_latin = ImageFont.truetype(FONT_LATIN_BOLD, 25)
    part_mr = "संस्कृतीचा अभिमान, परंपरेचा सन्मान !"
    part_handle = "@culturegatha"
    gap_px = 20

    bb_mr = draw.textbbox((0, 0), part_mr, font=f_deva, stroke_width=3)
    bb_h = draw.textbbox((0, 0), part_handle, font=f_latin, stroke_width=3)
    w_mr = bb_mr[2] - bb_mr[0]
    w_h = bb_h[2] - bb_h[0]
    total_w = w_mr + gap_px + w_h
    x0 = (w - total_w) // 2

    draw.text(
        (x0 - bb_mr[0], y_top - bb_mr[1]),
        part_mr,
        font=f_deva,
        fill=(249, 209, 66, 245),
        stroke_width=3,
        stroke_fill=(24, 6, 8, 245),
    )
    draw.text(
        (x0 + w_mr + gap_px - bb_h[0], y_top - bb_h[1] + 2),
        part_handle,
        font=f_latin,
        fill=(255, 250, 238, 245),
        stroke_width=3,
        stroke_fill=(24, 6, 8, 245),
    )


def render_caption_overlay(
    caption_text: str,
    out_png: Path,
    series_label: str,
    *,
    highlight_words: set[str] | None = None,
    progress_frac: float = 0.5,
) -> None:
    w, h = 1080, 1920
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Top circular logo + series pill
    logo = _load_circular_logo(94)
    ov.alpha_composite(logo, (52, 138))

    f_ser = ImageFont.truetype(FONT_BOLD, 28)
    sb = draw.textbbox((0, 0), series_label, font=f_ser)
    pw, ph = (sb[2] - sb[0]) + 42, (sb[3] - sb[1]) + 22
    draw.rounded_rectangle(
        (162, 158, 162 + pw, 158 + ph),
        radius=ph // 2,
        fill=(92, 24, 14, 225),
        outline=(249, 209, 66, 225),
        width=2,
    )
    draw.text((183 - sb[0], 169 - sb[1]), series_label, font=f_ser, fill=(249, 209, 66, 255))

    # Subtitle card with saffron accent bar
    f_cap = ImageFont.truetype(FONT_BOLD, 44)
    lines = _wrap_text(draw, caption_text, f_cap, 860)
    hs = [
        draw.textbbox((0, 0), ln, font=f_cap, stroke_width=4)[3]
        - draw.textbbox((0, 0), ln, font=f_cap, stroke_width=4)[1]
        for ln in lines
    ]
    box_h = sum(hs) + max(0, len(lines) - 1) * 16 + 56
    box_y = 1488 - box_h
    draw.rounded_rectangle(
        (68, box_y, w - 68, box_y + box_h),
        radius=28,
        fill=(42, 8, 12, 218),
        outline=(249, 209, 66, 215),
        width=3,
    )
    # Top saffron progress accent pill centered on card border
    bar_w = int(180 + 180 * max(0.0, min(1.0, progress_frac)))
    draw.rounded_rectangle(
        ((w - bar_w) // 2, box_y - 4, (w + bar_w) // 2, box_y + 5),
        radius=4,
        fill=(236, 77, 37, 255),
    )
    _draw_centered_highlighted(
        draw,
        box_y + 28,
        caption_text,
        f_cap,
        w,
        highlight_words or set(),
        sw=4,
        gap=16,
        max_w=860,
    )
    _draw_dual_font_footer(draw, w, box_y + box_h + 26)
    ov.save(out_png, "PNG")


def render_end_card(out_png: Path, question_text: str) -> None:
    w, h = 1080, 1920
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.sqrt(((xx - w / 2) / (w * 0.6)) ** 2 + ((yy - h / 2) / (h * 0.5)) ** 2)
    glow = np.clip(1.0 - dist, 0.0, 1.0) ** 1.6
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 0] = (58 + glow * 85).astype(np.uint8)
    arr[:, :, 1] = (14 + glow * 26).astype(np.uint8)
    arr[:, :, 2] = (10 + glow * 14).astype(np.uint8)
    arr[:, :, 3] = 255
    bg = Image.fromarray(arr, mode="RGBA")
    draw = ImageDraw.Draw(bg)
    draw.rectangle((36, 36, w - 36, h - 36), outline=(245, 228, 198, 220), width=4)
    draw.rectangle((50, 50, w - 50, h - 50), outline=(249, 209, 66, 200), width=2)

    logo = _load_circular_logo(290)
    bg.alpha_composite(logo, ((w - 290) // 2, 420))

    f_q = ImageFont.truetype(FONT_BOLD, 46)
    y_after = _draw_centered_highlighted(draw, 770, question_text, f_q, w, {"तिळगूळ", "लाडू,", "वडी", "गुळाची", "पोळी"}, sw=4, gap=18, max_w=880)
    div_y = y_after + 34
    draw.line((w // 2 - 180, div_y, w // 2 + 180, div_y), fill=(249, 209, 66, 230), width=4)

    f_tag = ImageFont.truetype(FONT_BOLD, 46)
    y_tag = _draw_centered_highlighted(
        draw,
        div_y + 42,
        "संस्कृतीचा अभिमान, परंपरेचा सन्मान !",
        f_tag,
        w,
        {"संस्कृतीचा", "अभिमान,", "परंपरेचा", "सन्मान"},
        sw=4,
        gap=16,
        max_w=880,
    )

    f_h = ImageFont.truetype(FONT_LATIN_BOLD, 36)
    htxt = "Follow @culturegatha"
    hb = draw.textbbox((0, 0), htxt, font=f_h)
    pw, ph = (hb[2] - hb[0]) + 68, (hb[3] - hb[1]) + 28
    px, py = (w - pw) // 2, y_tag + 48
    draw.rounded_rectangle((px, py, px + pw, py + ph), radius=ph // 2, fill=(236, 77, 37, 255))
    draw.text((px + 34 - hb[0], py + 14 - hb[1]), htxt, font=f_h, fill=(255, 255, 255, 255))
    bg.convert("RGB").save(out_png, "PNG", optimize=True)


def probe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def ensure_motion_clips(date_str: str, prompts: list[str] | None = None) -> list[Path]:
    """Return existing clips in media/culturegatha/<date>/clips/, or auto-generate from frames/ via AI I2V."""
    media_dir = MEDIA_DIR / date_str
    clips_dir = media_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(clips_dir.glob("scene_*.mp4"))
    if len(existing) >= 3:
        return existing[:3]

    frames = sorted((media_dir / "frames").glob("*.jpg")) + sorted((media_dir / "frames").glob("*.png"))
    if not frames:
        raise FileNotFoundError(f"No clips in {clips_dir} and no source frames in {media_dir / 'frames'}")

    out_clips: list[Path] = []
    for idx, frame in enumerate(frames[:3], 1):
        dst = clips_dir / f"scene_{idx}.mp4"
        if dst.is_file() and dst.stat().st_size > 50_000:
            out_clips.append(dst)
            continue
        p = (prompts[idx - 1] if prompts and idx - 1 < len(prompts) else
             "Smooth cinematic camera movement, warm golden light, organic natural motion, photorealistic heritage film, no text.")
        res = animate_visual_clip(frame, p, out_mp4=dst, duration_sec=5, timeout_sec=210)
        if not res or not res.is_file():
            raise RuntimeError(f"Automated AI image-to-video generation failed for {frame.name}")
        out_clips.append(res)
    return out_clips


def stitch_motion_reel(
    date_str: str,
    clip_paths: list[Path] | None = None,
    *,
    audio_paths: list[Path] | None = None,
    beat_captions: list[tuple[str, str]] | None = None,
    series_label: str = "सणामागची गोष्ट",
    end_question: str = "तुमच्या घरी तिळगूळ लाडू, वडी की गुळाची पोळी — काय जास्त आवडतं? कमेंटमध्ये सांगा!",
    bgm_volume: float = 0.11,
) -> Path:
    """Stitch real AI motion clips with Rahul Patil Marathi VO segments into posts/culturegatha/<date>/reel.mp4."""
    media_dir = MEDIA_DIR / date_str
    out_dir = POSTS_DIR / date_str
    out_dir.mkdir(parents=True, exist_ok=True)

    clips = clip_paths or ensure_motion_clips(date_str)
    if audio_paths is None:
        audio_paths = sorted(media_dir.glob("seg_*_rahul_v4_mr.mp3"))
    if len(audio_paths) < len(clips) + 1:
        raise ValueError(f"Expected at least {len(clips) + 1} voiceover segments in {media_dir}, found {len(audio_paths)}")

    default_beats: list[tuple[str, str]] = [
        (
            "मंडळी, मकर संक्रांतीला आपण तिळगूळ का देतो?",
            "यामागे एक सुंदर वैज्ञानिक आणि सांस्कृतिक कारण आहे!",
        ),
        (
            "सूर्य उत्तरायणात प्रवेश करतो आणि थंडी शिगेला असते",
            "तीळ आणि गूळ शरीराला नैसर्गिक उब आणि ऊर्जा देतात",
        ),
        (
            "तिळगूळ घ्या, गोड गोड बोला!",
            "सगळे रुसवे-फुगवे विसरून नात्यात गोडवा जपण्याची मराठी परंपरा",
        ),
    ]
    beats = beat_captions or default_beats
    highlights = {"मंडळी", "मकर", "संक्रांतीला", "तिळगूळ", "वैज्ञानिक", "सांस्कृतिक", "उत्तरायणात", "तीळ", "गूळ", "ऊर्जा", "गोड", "गोडवा", "मराठी"}

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        seg_mp4s: list[Path] = []
        seg_durs: list[float] = []

        for idx, clip in enumerate(clips):
            vo_path = audio_paths[idx]
            vo_dur = probe_duration(vo_path)
            target_dur = vo_dur + 0.55
            clip_dur = probe_duration(clip)

            b1, b2 = beats[idx % len(beats)]
            ov1 = td_p / f"ov_{idx + 1}_a.png"
            ov2 = td_p / f"ov_{idx + 1}_b.png"
            render_caption_overlay(b1, ov1, series_label=series_label, highlight_words=highlights, progress_frac=(idx * 2 + 1) / (len(clips) * 2 + 1))
            render_caption_overlay(b2, ov2, series_label=series_label, highlight_words=highlights, progress_frac=(idx * 2 + 2) / (len(clips) * 2 + 1))

            # Seamless ping-pong slow-mo time-fit: forward + smooth reverse -> zero jump cuts!
            seg_out = td_p / f"seg_{idx + 1}.mp4"
            half_t = target_dur * 0.50
            if clip_dur > 0 and target_dur <= clip_dur * 1.45:
                pts_factor = target_dur / clip_dur
                v_prep = (
                    f"[0:v]setpts={pts_factor:.4f}*PTS,"
                    f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
                    f"crop=1080:1920,unsharp=5:5:0.45:5:5:0.0,fps=30,setsar=1[bg]"
                )
            else:
                # Stretch gently so forward + reversed clip covers target_dur seamlessly
                pass_pts = max(1.0, (target_dur / max(0.5, clip_dur * 2.0)) * 1.04)
                v_prep = (
                    f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
                    f"crop=1080:1920,unsharp=5:5:0.45:5:5:0.0,setpts={pass_pts:.4f}*PTS,fps=30,setsar=1,split=2[f1][f2];"
                    f"[f2]reverse,setpts=PTS-STARTPTS[rev];"
                    f"[f1][rev]concat=n=2:v=1:a=0,trim=0:{target_dur:.3f},setpts=PTS-STARTPTS[bg]"
                )

            fc = (
                f"{v_prep};"
                f"[bg][1:v]overlay=0:0:enable='lt(t,{half_t:.3f})'[v1];"
                f"[v1][2:v]overlay=0:0:enable='gte(t,{half_t:.3f})',"
                f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, target_dur - 0.30):.3f}:d=0.30,format=yuv420p[v]"
            )
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                    "-i", str(clip),
                    "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(ov1),
                    "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(ov2),
                    "-i", str(vo_path),
                    "-filter_complex", fc,
                    "-map", "[v]", "-map", "3:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-r", "30",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                    "-t", f"{target_dur:.3f}", str(seg_out),
                ],
                check=True,
            )
            seg_mp4s.append(seg_out)
            seg_durs.append(probe_duration(seg_out))

        # Branded End Card segment with subtle slow zoom-in + locked Marathi closing VO
        end_vo = audio_paths[len(clips)]
        end_dur = probe_duration(end_vo) + 1.25
        end_png = td_p / "end_card.png"
        render_end_card(end_png, end_question)
        end_mp4 = td_p / "seg_end.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{end_dur:.3f}", "-i", str(end_png),
                "-i", str(end_vo),
                "-vf", (
                    f"scale=1080:1920,format=yuv420p,"
                    f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, end_dur - 0.45):.3f}:d=0.45"
                ),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-r", "30",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-t", f"{end_dur:.3f}", str(end_mp4),
            ],
            check=True,
        )
        seg_mp4s.append(end_mp4)

        concat_txt = td_p / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in seg_mp4s) + "\n", encoding="utf-8")
        merged = td_p / "merged.mp4"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(merged)],
            check=True,
        )
        total_dur = probe_duration(merged)
        final_reel = out_dir / "reel.mp4"

        # Mix VO + ducked heritage tanpura BGM + subtle transition whoosh SFX at scene boundaries
        inputs = ["-i", str(merged), "-stream_loop", "-1", "-i", str(BGM_PATH)]
        amix_labels = ["[vo]", "[bgm]"]
        f_parts = [
            "[0:a]volume=1.15,aresample=44100[vo]",
            f"[1:a]atrim=0:{total_dur:.3f},volume={bgm_volume},afade=t=in:st=0:d=0.9,afade=t=out:st={max(0.5, total_dur - 1.4):.3f}:d=1.4,aresample=44100[bgm]",
        ]
        if SFX_WHOOSH_PATH.is_file():
            cum = 0.0
            for s_idx, sd in enumerate(seg_durs):
                cum += sd
                delay_ms = max(0, int((cum - 0.22) * 1000))
                inp_i = 2 + s_idx
                inputs += ["-i", str(SFX_WHOOSH_PATH)]
                lbl = f"[sfx{s_idx}]"
                f_parts.append(f"[{inp_i}:a]volume=0.22,adelay={delay_ms}|{delay_ms},aresample=44100{lbl}")
                amix_labels.append(lbl)

        f_parts.append(f"{''.join(amix_labels)}amix=inputs={len(amix_labels)}:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]")
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                *inputs,
                "-filter_complex", ";".join(f_parts),
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-movflags", "+faststart", str(final_reel),
            ],
            check=True,
        )
    return final_reel


def main() -> None:
    parser = argparse.ArgumentParser(description="Automatically generate/stitch real AI motion clips into a @culturegatha Reel.")
    parser.add_argument("--date", required=True, help="Kit date YYYY-MM-DD (e.g. 2026-12-29)")
    parser.add_argument("--clips", nargs="*", default=None, help="Optional motion MP4 clips (auto-generated from frames/ if omitted)")
    parser.add_argument("--series", default="सणामागची गोष्ट", help="Marathi series badge label")
    parser.add_argument("--question", default="तुमच्या घरी तिळगूळ लाडू, वडी की गुळाची पोळी — काय जास्त आवडतं? कमेंटमध्ये सांगा!")
    args = parser.parse_args()

    out = stitch_motion_reel(
        args.date,
        [Path(c) for c in args.clips] if args.clips else None,
        series_label=args.series,
        end_question=args.question,
    )
    print(f"STITCHED_MOTION_REEL_OK: {out} dur={probe_duration(out):.2f}s size={out.stat().st_size / 1024 / 1024:.2f}MB")


if __name__ == "__main__":
    main()
