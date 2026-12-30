"""One-command daily Reel generator & renderer for @culturegatha using the locked Master Packaging Style.

Reads hook metadata from `brands/content_calendar.json` for `--date YYYY-MM-DD`, animates any missing
scene frames in `media/culturegatha/<date>/frames/` via real AI Image-to-Video (`animate_visual_clip`),
renders `posts/culturegatha/<date>/reel.mp4` via `render_signature_reel` (Top-Center 160px official logo +
LOOK 3 WORD JUMP hook + PiP Frosted-Pill Gold millisecond word-synced subtitles + Bold Heritage End Card),
and flips the `reel` item in `publish.json` to `planned`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from automation.config import BRANDS_DIR, MEDIA_DIR, POSTS_DIR
from automation.media_pipeline import animate_visual_clip
from automation.render_signature_reel import probe_duration, render_signature_reel


def build_reel_for_date(date_str: str, *, clip_duration_sec: int = 4) -> Path:
    cal = json.loads((BRANDS_DIR / "content_calendar.json").read_text(encoding="utf-8"))
    entry = next((item for item in cal.get("schedule", []) if item.get("date") == date_str), None)
    if not entry:
        raise ValueError(f"Date {date_str} not found in brands/content_calendar.json")

    media_dir = MEDIA_DIR / date_str
    frames = sorted((media_dir / "frames").glob("scene_*.jpg")) + sorted((media_dir / "frames").glob("scene_*.png"))
    if not frames:
        raise FileNotFoundError(f"No scene frames found in {media_dir / 'frames'}")

    clips_dir = media_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []
    for idx, frame in enumerate(frames[:5], 1):
        dst = clips_dir / f"scene_{idx}.mp4"
        if dst.is_file() and dst.stat().st_size > 50_000:
            clips.append(dst)
            continue
        prompt = (
            f"Cinematic photorealistic slow camera motion, warm golden lighting and subtle atmospheric movement "
            f"bringing this Maharashtra heritage scene to life ({entry.get('topic_en', '')}), 35mm cinema film, no text, no watermark."
        )
        res = animate_visual_clip(frame, prompt, out_mp4=dst, duration_sec=clip_duration_sec, timeout_sec=180)
        if not res or not res.is_file():
            raise RuntimeError(f"AI video clip generation failed or quota exhausted on {frame.name}")
        clips.append(res)

    sample_dir = media_dir / "master_sample"
    vo_path = sample_dir / "vo_master_rahul_v4_mr.mp3"
    ts_json = sample_dir / "vo_word_timestamps.json"
    if not (vo_path.is_file() and ts_json.is_file()):
        raise FileNotFoundError(f"Missing word-timed VO in {sample_dir}")

    # Extract closing question from script if available
    ts_data = json.loads(ts_json.read_text(encoding="utf-8"))
    script = str(ts_data.get("script") or "")
    q_idx = script.rfind("तुम्ही")
    if q_idx == -1:
        q_idx = script.rfind("तुमच्या")
    end_q = script[q_idx:].strip() if q_idx != -1 else "कमेंटमध्ये नक्की सांगा!"

    out_mp4 = POSTS_DIR / date_str / "reel.mp4"
    render_signature_reel(
        clip_paths=clips,
        vo_path=vo_path,
        timestamps_json=ts_json,
        out_mp4=out_mp4,
        series_label=str(entry.get("series") or "महाराष्ट्राची गूढकथा"),
        hook_style="word_jump",
        hook_lead=str(entry.get("hook_lead") or "तुम्हाला माहित आहे का?"),
        hook_hero=str(entry.get("hook_hero") or "संस्कृती गाथा"),
        hook_subline=str(entry.get("hook_subline") or ""),
        end_question=end_q,
        subtitle_style="pip_frosted_gold",
    )

    pj = POSTS_DIR / date_str / "publish.json"
    if pj.is_file():
        data = json.loads(pj.read_text(encoding="utf-8"))
        for it in data.get("items", []):
            if it.get("id") == "reel":
                it["status"] = "planned"
        pj.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & render a daily @culturegatha Master Reel.")
    parser.add_argument("--date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--clip-sec", type=int, default=4)
    args = parser.parse_args()
    out = build_reel_for_date(args.date, clip_duration_sec=args.clip_sec)
    print(f"DAILY_REEL_READY: {out} dur={probe_duration(out):.2f}s size={out.stat().st_size / 1024 / 1024:.2f}MB")


if __name__ == "__main__":
    main()
