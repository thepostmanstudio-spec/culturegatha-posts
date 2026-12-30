"""Single-Scene Live AI Image-to-Video Upgrader strictly for @culturegatha.

Renders ONE scene clip at a time (Wan 2.2 14B Lightning primary -> Wan 2.2 14B ->
LTX-2.3 9:16 fallback -> optional FAL_KEY queue/timeout fallback) to avoid Hugging Face
ZeroGPU timeouts and stay cleanly inside the ~4 clips/day free ZeroGPU window.

Usage:
    python3 -m automation.upgrade_i2v_scene \
      --date 2027-01-01 --scene 2 --preset walking_people --rebuild-reel
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from automation.build_calendar_day import build_calendar_day
from automation.config import MEDIA_DIR, POSTS_DIR
from automation.media_pipeline import LIVE_I2V_MOTION_PRESETS, animate_visual_clip


def _pick_frame_for_scene(frames_dir: Path, scene_idx: int) -> Path:
    frames = sorted(
        p for p in frames_dir.iterdir()
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    )
    if not frames:
        raise FileNotFoundError(f"No heritage frames found in {frames_dir}")
    if scene_idx < 1 or scene_idx > len(frames):
        raise ValueError(f"--scene {scene_idx} out of range (1..{len(frames)} in {frames_dir})")
    return frames[scene_idx - 1]


def upgrade_single_scene(
    *,
    date_str: str,
    scene_idx: int,
    preset: str = "",
    prompt: str = "",
    negative_prompt: str = "",
    duration_sec: int = 4,
    timeout_sec: int = 180,
    rebuild_reel: bool = False,
) -> Path | None:
    has_hf = bool((os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip())
    has_fal = bool((os.getenv("FAL_KEY") or "").strip())
    print(
        f"[i2v_upgrade] date={date_str} scene={scene_idx} preset={preset or 'custom'} "
        f"HF_TOKEN={'SET' if has_hf else 'UNSET'} FAL_KEY={'SET' if has_fal else 'UNSET'}",
        flush=True,
    )

    frames_dir = MEDIA_DIR / date_str / "frames"
    clips_dir = MEDIA_DIR / date_str / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    src_frame = _pick_frame_for_scene(frames_dir, scene_idx)
    dst_clip = clips_dir / f"scene_{scene_idx}.mp4"
    tmp_clip = clips_dir / f"scene_{scene_idx}.i2v_tmp.mp4"

    t0 = time.monotonic()
    res = animate_visual_clip(
        src_frame,
        prompt=prompt,
        negative_prompt=negative_prompt or None,
        preset=preset or None,
        out_mp4=tmp_clip,
        duration_sec=duration_sec,
        timeout_sec=timeout_sec,
    )
    if res and res.is_file() and res.stat().st_size > 50_000:
        tmp_clip.replace(dst_clip)
        print(
            f"I2V_SCENE_UPGRADED date={date_str} scene={scene_idx} src={src_frame.name} "
            f"dst={dst_clip.name} size={dst_clip.stat().st_size / 1024 / 1024:.2f}MB elapsed={time.monotonic() - t0:.1f}s",
            flush=True,
        )
        if rebuild_reel:
            rmp4 = POSTS_DIR / date_str / "reel.mp4"
            if rmp4.exists():
                rmp4.unlink()
            build_calendar_day(
                date_str,
                animate_ai=False,
                force_rebuild=False,
                force_vo=False,
                preserve_existing_static_carousel=True,
            )
        return dst_clip

    if tmp_clip.exists():
        tmp_clip.unlink()
    print(
        f"I2V_SCENE_SKIPPED date={date_str} scene={scene_idx} (remote I2V quota/queue unavailable — kept existing clip intact)",
        flush=True,
    )
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Upgrade one @culturegatha Reel scene with live AI I2V (Wan 2.2 Lightning / LTX-2.3 / FAL).")
    parser.add_argument("--date", required=True, help="Target date YYYY-MM-DD (e.g. 2026-12-30 or 2027-01-01)")
    parser.add_argument("--scene", type=int, required=True, help="1-based scene number (1..5)")
    parser.add_argument(
        "--preset",
        choices=["", *sorted(LIVE_I2V_MOTION_PRESETS.keys())],
        default="",
        help="Curated live-action motion preset (walking_people | moving_hands | flowing_water)",
    )
    parser.add_argument("--prompt", default="", help="Optional additional scene-specific motion detail")
    parser.add_argument("--negative-prompt", default="", help="Optional custom negative prompt")
    parser.add_argument("--duration", type=int, default=4, help="Clip duration seconds (3..5)")
    parser.add_argument("--timeout", type=int, default=180, help="Hard per-scene timeout seconds")
    parser.add_argument("--rebuild-reel", action="store_true", help="Re-composite posts/culturegatha/<date>/reel.mp4 after upgrading scene")
    args = parser.parse_args()

    out = upgrade_single_scene(
        date_str=args.date,
        scene_idx=args.scene,
        preset=args.preset,
        prompt=args.prompt,
        negative_prompt=args.negative_prompt,
        duration_sec=args.duration,
        timeout_sec=args.timeout,
        rebuild_reel=args.rebuild_reel,
    )
    if out is None:
        sys.exit(2)


if __name__ == "__main__":
    main()
