"""Cinema Shot Generator & Live AI Video Upgrader for @culturegatha.

Works seamlessly across BOTH free-tier and Hugging Face PRO ($9/mo) tiers:
- `--mode free-vfx`: Populates missing shots in `media/culturegatha/<date>/cinema_clips/`
  using any existing real AI clips (`prebuilt_live_clip`) + upgraded 2.5D depth-parallax
  & animated living-element VFX (`render_vfx_cinema_shot`) so Reels can be previewed
  immediately at $0 cost while awaiting ZeroGPU quota resets or HF Pro upgrade.
- `--mode live-ai`: Upgrades shots in `ai_priority` order to 100% real Wan 2.2 14B
  Lightning / LTX-2.3 AI video clips (`HF_TOKEN` Free = ~6-8 clips/day after 4:10 PM IST;
  HF PRO = ~80-90 clips/day = all 18-20 shots in ~8 minutes!).
- `--render-reel`: Composites all 18-20 shots via `render_cinema_reel_from_shot_list`
  with hard beat cuts, teal-gold grade, whooshes/risers/hero hit, small face-safe
  subtitles, unmodified Top-Center logo, and short <=3s end card.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

from automation.cinema_motion import render_vfx_cinema_shot
from automation.cinema_reel_engine import render_cinema_reel_from_shot_list, validate_shot_list
from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT
from automation.media_pipeline import animate_visual_clip


def _build_shot_i2v_prompt(sh: dict[str, Any]) -> tuple[str, str]:
    prompt = (
        f"Photorealistic 35mm Marathi historical film shot ({sh['angle']}). "
        f"{sh['subject_action']}. Camera: {sh['camera_move']}. "
        f"Atmosphere: {sh['living_element']}. "
        f"Teal-green shadows and warm orange-gold sunrise highlights, 9:16 vertical, "
        f"smooth lifelike natural motion, no morphing, no distortion, no text, no watermark."
    )
    neg = (
        "static, frozen, slideshow, deformed face, extra fingers, extra person, "
        "lip-sync talking, modern clothes, jitter, flicker, text, watermark"
    )
    return prompt, neg


def populate_free_vfx_clips(shot_list_path: Path, *, force: bool = False) -> list[Path]:
    spec = json.loads(shot_list_path.read_text(encoding="utf-8"))
    errs = validate_shot_list(spec)
    if errs:
        raise ValueError("Invalid shot list:\n- " + "\n- ".join(errs))

    date_str = str(spec["date"])
    clips_dir = MEDIA_DIR / date_str / "cinema_clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    out_paths: list[Path] = []

    for sh in spec["shots"]:
        sid = int(sh["shot"])
        dst = clips_dir / f"shot_{sid:02d}.mp4"
        if dst.is_file() and dst.stat().st_size > 50_000 and not force:
            out_paths.append(dst)
            continue

        prebuilt = sh.get("prebuilt_live_clip")
        if prebuilt:
            src_clip = REPO_ROOT / str(prebuilt)
            if src_clip.is_file() and src_clip.stat().st_size > 50_000:
                shutil.copy2(src_clip, dst)
                print(f"[cinema_clips] Shot {sid:02d}: LIVE AI CLIP reused -> {src_clip.name}", flush=True)
                out_paths.append(dst)
                continue

        kf_rel = sh.get("keyframe")
        if not kf_rel:
            raise FileNotFoundError(f"Shot {sid:02d} missing 'keyframe' path in {shot_list_path}")
        kf_path = REPO_ROOT / str(kf_rel)
        if not kf_path.is_file():
            raise FileNotFoundError(f"Shot {sid:02d} keyframe not found: {kf_path}")

        crop_raw = sh.get("crop_box")
        crop_box = tuple(float(x) for x in crop_raw) if isinstance(crop_raw, list) and len(crop_raw) == 4 else None
        elems = tuple(str(x) for x in (sh.get("vfx_elements") or ["sunbeams", "dust"]))
        cam = str(sh.get("vfx_camera") or "push_in")
        dur = float(sh.get("duration_sec", 2.0)) + 0.35

        print(f"[cinema_clips] Shot {sid:02d} ({sh['angle']} / {cam} / {','.join(elems)}): rendering 2.5D VFX...", flush=True)
        render_vfx_cinema_shot(
            kf_path,
            dst,
            duration_sec=dur,
            camera_move=cam,
            living_elements=elems,
            seed=2000 + sid * 37,
            crop_box=crop_box,
        )
        out_paths.append(dst)

    return out_paths


def upgrade_shots_live_ai(
    shot_list_path: Path,
    *,
    max_clips: int = 8,
    only_shots: list[int] | None = None,
) -> int:
    """Upgrade prioritized shots to real Wan 2.2 / LTX-2.3 live AI video clips (stops cleanly on quota)."""
    spec = json.loads(shot_list_path.read_text(encoding="utf-8"))
    date_str = str(spec["date"])
    clips_dir = MEDIA_DIR / date_str / "cinema_clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    meta_file = clips_dir / "live_ai_status.json"
    done_map: dict[str, Any] = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.is_file() else {}

    candidates = sorted(spec["shots"], key=lambda s: (int(s.get("ai_priority", 50)), int(s["shot"])))
    upgraded = 0

    for sh in candidates:
        sid = int(sh["shot"])
        key = f"shot_{sid:02d}"
        if only_shots and sid not in only_shots:
            continue
        if sh.get("prebuilt_live_clip") or done_map.get(key, {}).get("source") == "live_ai":
            continue
        if upgraded >= max_clips:
            break

        kf_path = REPO_ROOT / str(sh["keyframe"])
        dst = clips_dir / f"{key}.mp4"
        tmp = clips_dir / f"{key}_live_try.mp4"
        prompt, neg = _build_shot_i2v_prompt(sh)
        print(f"[live_ai] Upgrading {key} ({sh['angle']}, priority={sh.get('ai_priority')})...", flush=True)
        res = animate_visual_clip(
            kf_path,
            prompt,
            out_mp4=tmp,
            duration_sec=3,
            timeout_sec=110,
            negative_prompt=neg,
        )
        if res and Path(res).is_file() and Path(res).stat().st_size > 50_000:
            shutil.move(res, dst)
            done_map[key] = {"source": "live_ai", "angle": sh["angle"], "bytes": dst.stat().st_size}
            meta_file.write_text(json.dumps(done_map, indent=2) + "\n", encoding="utf-8")
            upgraded += 1
            print(f"[live_ai] OK {key} -> {dst.stat().st_size // 1024}KB ({upgraded}/{max_clips})", flush=True)
        else:
            print(f"[live_ai] Quota or provider limit reached on {key}; stopping cleanly after {upgraded} upgrades.", flush=True)
            break

    return upgraded


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or upgrade @culturegatha 18-20 shot cinema clips.")
    parser.add_argument("--date", required=True, help="Target date YYYY-MM-DD")
    parser.add_argument("--mode", choices=("free-vfx", "live-ai"), default="free-vfx")
    parser.add_argument("--max-clips", type=int, default=8, help="Max live AI clips per run (8 for Free, 20 for HF Pro)")
    parser.add_argument("--shots", help="Optional comma-separated shot numbers (e.g. 1,5,8,9)")
    parser.add_argument("--force", action="store_true", help="Re-render existing VFX clips")
    parser.add_argument("--render-reel", action="store_true", help="Composite final posts/culturegatha/<date>/reel.mp4")
    args = parser.parse_args()

    sl_path = MEDIA_DIR / args.date / "cinema_shot_list.json"
    if not sl_path.is_file():
        raise SystemExit(f"Shot list not found: {sl_path}")

    if args.mode == "free-vfx":
        populate_free_vfx_clips(sl_path, force=args.force)
    else:
        only = [int(x.strip()) for x in args.shots.split(",") if x.strip()] if args.shots else None
        upgrade_shots_live_ai(sl_path, max_clips=args.max_clips, only_shots=only)

    if args.render_reel:
        sample_dir = MEDIA_DIR / args.date / "master_sample"
        ts_json = sample_dir / "vo_word_timestamps.json"
        mp3s = sorted(sample_dir.glob("vo_master_*.mp3"))
        if not mp3s or not ts_json.is_file():
            raise SystemExit(f"Missing cached VO or timestamps in {sample_dir}")
        out_mp4 = POSTS_DIR / args.date / "reel.mp4"
        render_cinema_reel_from_shot_list(
            sl_path,
            vo_path=mp3s[0],
            timestamps_json=ts_json,
            out_mp4=out_mp4,
        )
        print(f"CINEMA_REEL_READY {out_mp4} ({out_mp4.stat().st_size / 1e6:.2f}MB)", flush=True)


if __name__ == "__main__":
    main()
