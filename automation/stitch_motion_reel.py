"""Reusable motion-clip Reel stitcher strictly for @culturegatha.

Takes 3 user-generated AI motion clips (e.g. from Google Flow / Gemini App Veo 9:16),
pairs them with locked Rahul Patil (jNh7ZaswMsnIxNBrjgva, eleven_v4, language_code='mr')
Marathi voiceover segments, overlays Culture Gatha logo/series pill/Marathi subtitles,
appends the Culture Gatha tagline end card, and mixes ducked heritage tanpura BGM.

Usage:
    python3 -m automation.stitch_motion_reel \
        --date 2026-12-29 \
        --clips media/culturegatha/2026-12-29/clips/scene_1.mp4 \
                media/culturegatha/2026-12-29/clips/scene_2.mp4 \
                media/culturegatha/2026-12-29/clips/scene_3.mp4
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT

LOGO_PATH = REPO_ROOT / "assets" / "culturegatha" / "culturegatha_logo.png"
BGM_PATH = REPO_ROOT / "assets" / "audio" / "bgm" / "heritage_tanpura_ambient.wav"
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


def _draw_centered(draw, y, text, font, w, fill, sw=4, gap=16, max_w=880) -> int:
    cur_y = y
    for line in _wrap_text(draw, text, font, max_w):
        bb = draw.textbbox((0, 0), line, font=font, stroke_width=sw)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text(((w - tw) // 2 - bb[0], cur_y - bb[1]), line, font=font, fill=fill, stroke_width=sw, stroke_fill=(28, 6, 8, 245))
        cur_y += th + gap
    return cur_y


def render_caption_overlay(caption_text: str, out_png: Path, series_label: str) -> None:
    w, h = 1080, 1920
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    logo = _load_circular_logo(92)
    ov.alpha_composite(logo, (52, 140))

    f_ser = ImageFont.truetype(FONT_BOLD, 28)
    sb = draw.textbbox((0, 0), series_label, font=f_ser)
    pw, ph = (sb[2] - sb[0]) + 40, (sb[3] - sb[1]) + 20
    draw.rounded_rectangle((160, 160, 160 + pw, 160 + ph), radius=ph // 2, fill=(105, 32, 17, 225), outline=(249, 209, 66, 225), width=2)
    draw.text((180 - sb[0], 170 - sb[1]), series_label, font=f_ser, fill=(249, 209, 66, 255))

    f_cap = ImageFont.truetype(FONT_BOLD, 44)
    lines = _wrap_text(draw, caption_text, f_cap, 880)
    hs = [draw.textbbox((0, 0), ln, font=f_cap, stroke_width=4)[3] - draw.textbbox((0, 0), ln, font=f_cap, stroke_width=4)[1] for ln in lines]
    box_h = sum(hs) + max(0, len(lines) - 1) * 16 + 52
    box_y = 1480 - box_h
    draw.rounded_rectangle((68, box_y, w - 68, box_y + box_h), radius=28, fill=(42, 6, 12, 220), outline=(249, 209, 66, 215), width=3)
    _draw_centered(draw, box_y + 26, caption_text, f_cap, w, (255, 250, 236, 255), sw=4, gap=16, max_w=880)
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
    bg.alpha_composite(logo, ((w - 290) // 2, 430))

    f_q = ImageFont.truetype(FONT_BOLD, 46)
    y_after = _draw_centered(draw, 780, question_text, f_q, w, (255, 255, 255, 255), sw=4, gap=18, max_w=880)
    div_y = y_after + 34
    draw.line((w // 2 - 180, div_y, w // 2 + 180, div_y), fill=(249, 209, 66, 230), width=4)

    f_tag = ImageFont.truetype(FONT_BOLD, 46)
    y_tag = _draw_centered(draw, div_y + 42, "संस्कृतीचा अभिमान, परंपरेचा सन्मान !", f_tag, w, (249, 209, 66, 255), sw=4, gap=16, max_w=880)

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


def stitch_motion_reel(
    date_str: str,
    clip_paths: list[Path],
    *,
    audio_paths: list[Path] | None = None,
    captions: list[str] | None = None,
    series_label: str = "सणामागची गोष्ट",
    end_question: str = "तुमच्या घरी तिळगूळ लाडू, वडी की गुळाची पोळी — काय जास्त आवडतं? कमेंटमध्ये सांगा!",
    bgm_volume: float = 0.11,
) -> Path:
    """Stitch Flow/Veo motion clips with Rahul Patil Marathi VO segments into posts/culturegatha/<date>/reel.mp4."""
    media_dir = MEDIA_DIR / date_str
    out_dir = POSTS_DIR / date_str
    out_dir.mkdir(parents=True, exist_ok=True)

    if audio_paths is None:
        audio_paths = sorted(media_dir.glob("seg_*_rahul_v4_mr.mp3"))
    if len(audio_paths) < len(clip_paths) + 1:
        raise ValueError(f"Expected at least {len(clip_paths) + 1} voiceover segments in {media_dir}, found {len(audio_paths)}")

    default_caps = [
        "मकर संक्रांतीला तिळगूळ देण्यामागचं खरं कारण तुम्हाला माहित आहे का?",
        "थंडीच्या काळात तीळ आणि गूळ शरीराला नैसर्गिक उब आणि ऊर्जा देतात!",
        "सगळे रुसवे-फुगवे विसरून नात्यात गोडवा जपण्याची ही मराठी परंपरा!",
    ]
    cap_list = captions or default_caps

    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        seg_mp4s: list[Path] = []

        for idx, clip in enumerate(clip_paths):
            vo_path = audio_paths[idx]
            vo_dur = probe_duration(vo_path)
            target_dur = vo_dur + 0.55
            clip_dur = probe_duration(clip)
            ov_png = td_p / f"ov_{idx + 1}.png"
            render_caption_overlay(cap_list[idx % len(cap_list)], ov_png, series_label=series_label)

            seg_out = td_p / f"seg_{idx + 1}.mp4"
            # Smoothly time-fit clip: slight slow-mo if clip is >= 65% of target_dur, else seamless loop
            if clip_dur > 0 and clip_dur < target_dur and (target_dur / clip_dur) <= 1.45:
                pts_factor = target_dur / clip_dur
                in_args = ["-i", str(clip)]
                v_prep = (
                    f"[0:v]setpts={pts_factor:.4f}*PTS,"
                    f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1[bg]"
                )
            else:
                in_args = ["-stream_loop", "-1", "-i", str(clip)]
                v_prep = "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1[bg]"

            fc = (
                f"{v_prep};"
                f"[bg][1:v]overlay=0:0:shortest=1,"
                f"fade=t=in:st=0:d=0.30,fade=t=out:st={max(0.1, target_dur - 0.25):.3f}:d=0.25,format=yuv420p[v]"
            )
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                    *in_args,
                    "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(ov_png),
                    "-i", str(vo_path),
                    "-filter_complex", fc,
                    "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                    "-t", f"{target_dur:.3f}", str(seg_out),
                ],
                check=True,
            )
            seg_mp4s.append(seg_out)

        # End card segment
        end_vo = audio_paths[len(clip_paths)]
        end_dur = probe_duration(end_vo) + 1.2
        end_png = td_p / "end_card.png"
        render_end_card(end_png, end_question)
        end_mp4 = td_p / "seg_end.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-loop", "1", "-t", f"{end_dur:.3f}", "-i", str(end_png),
                "-i", str(end_vo),
                "-vf", f"scale=1080:1920,format=yuv420p,fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.1, end_dur - 0.4):.3f}:d=0.4",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30",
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
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-i", str(merged), "-stream_loop", "-1", "-i", str(BGM_PATH),
                "-filter_complex",
                f"[0:a]volume=1.14,aresample=44100[vo];"
                f"[1:a]atrim=0:{total_dur:.3f},volume={bgm_volume},afade=t=in:st=0:d=0.9,afade=t=out:st={max(0.5, total_dur - 1.4):.3f}:d=1.4,aresample=44100[bgm];"
                f"[vo][bgm]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
                "-movflags", "+faststart", str(final_reel),
            ],
            check=True,
        )
    return final_reel


def main() -> None:
    parser = argparse.ArgumentParser(description="Stitch Google Flow / Veo motion clips into a @culturegatha Reel.")
    parser.add_argument("--date", required=True, help="Kit date YYYY-MM-DD (e.g. 2026-12-29)")
    parser.add_argument("--clips", nargs="+", required=True, help="3 motion MP4 clips (scene 1..3)")
    parser.add_argument("--series", default="सणामागची गोष्ट", help="Marathi series badge label")
    parser.add_argument("--question", default="तुमच्या घरी तिळगूळ लाडू, वडी की गुळाची पोळी — काय जास्त आवडतं? कमेंटमध्ये सांगा!")
    args = parser.parse_args()

    out = stitch_motion_reel(
        args.date,
        [Path(c) for c in args.clips],
        series_label=args.series,
        end_question=args.question,
    )
    print(f"STITCHED_MOTION_REEL_OK: {out} dur={probe_duration(out):.2f}s size={out.stat().st_size / 1024 / 1024:.2f}MB")


if __name__ == "__main__":
    main()
