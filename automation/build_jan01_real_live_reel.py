"""Animate REAL archival photographs of Dr. Babasaheb Ambedkar & Koregaon Bhima Vijaystambh
into 100% real Wan 2.2 14B Lightning AI video clips (ZERO 2.5D photo-motion / ZERO Ken Burns / ZERO SFX).

Run right after HF ZeroGPU quota reset (4:12 PM IST / 10:42 UTC):
    python3 -m automation.build_jan01_real_live_reel
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT
from automation.hook_titles import build_kinetic_hook_mov
from automation.media_pipeline import animate_visual_clip
from automation.render_signature_reel import (
    BGM_PATH,
    _build_minimal_end_card,
    _load_circular_logo,
    probe_duration,
)
from automation.cinema_reel_engine import _build_cinema_hud_overlay, _build_small_face_safe_subtitles

DATE_STR = "2027-01-01"
REAL_DIR = MEDIA_DIR / DATE_STR / "real_photos"
LIVE_DIR = MEDIA_DIR / DATE_STR / "real_live_clips"
EXISTING_LIVE = MEDIA_DIR / DATE_STR / "clips"

# Exact 9:16 real archival photographs to animate via Wan 2.2 14B Lightning (no lip-sync, no face distortion)
REAL_PHOTO_SHOTS = [
    {
        "id": "real_01_obelisk",
        "image": REAL_DIR / "reel_9x16_vijaystambh_obelisk.jpg",
        "dur": 3,
        "prompt": (
            "Documentary 35mm vertical 9:16 shot of the real Koregaon Bhima Vijaystambh stone obelisk, "
            "slow steady camera push-in, gentle breeze rustling surrounding green tree leaves, "
            "soft drifting clouds in sky, authentic natural daylight, smooth photorealistic motion, no distortion."
        ),
        "neg": "static, frozen, blurry, morphing, extra people, distorted pillar, watermark, text",
    },
    {
        "id": "real_02_inscription",
        "image": REAL_DIR / "reel_9x16_marathi_inscription.jpg",
        "dur": 3,
        "prompt": (
            "Slow dignified documentary camera gently gliding smoothly across the historic 1822 Marathi inscription tablet, "
            "subtle warm natural light shift across archival stone paper texture, razor sharp letters, smooth 9:16 motion."
        ),
        "neg": "blurry, warped letters, jitter, flicker, morphing, watermark",
    },
    {
        "id": "real_03_ambedkar_1927",
        "image": REAL_DIR / "reel_9x16_ambedkar_1927.jpg",
        "dur": 3,
        "prompt": (
            "Respectful historical documentary slow camera push-in on this authentic 1927 archival black-and-white photograph "
            "of Dr. Babasaheb Ambedkar and his companions at Bhima Koregaon Vijaystambh, subtle gentle atmospheric dust motes "
            "in soft light, keep every face and frame 100% intact and undistorted, zero lip-sync, smooth 9:16 motion."
        ),
        "neg": "morphed faces, distorted eyes, talking, lip-sync, modern color, extra limbs, jitter, blur",
    },
    {
        "id": "real_04_ambedkar_portrait",
        "image": REAL_DIR / "framed_ambedkar_reel_cover.jpg",
        "dur": 3,
        "prompt": (
            "Dignified archival documentary slow subtle push-in on this real monochrome studio portrait of Dr. Babasaheb Ambedkar, "
            "subtle natural eye blink and soft warm rim light breathing gently across the studio backdrop, "
            "face and round glasses remain 100% identical, mouth closed in composed silence, zero lip-sync, 9:16 vertical."
        ),
        "neg": "morphed face, warped glasses, smiling weirdly, talking, lip-sync, blur, jitter, distortion",
    },
    {
        "id": "real_05_jan1_garlands",
        "image": REAL_DIR / "real_vijaystambh_jan1_garlands.jpg",
        "dur": 3,
        "prompt": (
            "Cinematic documentary shot looking up at the real Koregaon Bhima Vijaystambh draped in orange marigold garlands "
            "on 1 January dawn, gentle morning breeze swaying the floral garlands, peaceful visitors walking softly below, "
            "natural sunrise glow, smooth 9:16 vertical motion."
        ),
        "neg": "static, frozen, blurry faces, warped pillar, jitter, morphing, watermark, text",
    },
    {
        "id": "real_06_flowers_hero",
        "image": REAL_DIR / "real_vijaystambh_flowers_vertical.jpg",
        "dur": 3,
        "prompt": (
            "Grand reverent documentary shot slowly tilting upward along the marigold-and-flower adorned Vijaystambh monument "
            "against clear dawn sky, gentle wind fluttering floral garlands and marigold petals, peaceful crowd at base, "
            "photorealistic smooth 9:16 vertical motion."
        ),
        "neg": "static, frozen, distorted pillar, morphing, jitter, blur, watermark, text",
    },
]


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips-only", action="store_true", help="Only generate/verify the 6 real-photo live AI clips")
    args = ap.parse_args()

    LIVE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Animate all 6 real archival photos into 100% real Wan 2.2 AI video clips (zero 2.5D fallback!)
    generated_real: dict[str, Path] = {}
    for sh in REAL_PHOTO_SHOTS:
        dst = LIVE_DIR / f"{sh['id']}.mp4"
        if dst.is_file() and dst.stat().st_size > 50_000:
            print(f"[jan01_live] Reusing existing real AI clip: {dst.name}", flush=True)
            generated_real[sh["id"]] = dst
            continue
        tmp = LIVE_DIR / f"{sh['id']}_try.mp4"
        print(f"[jan01_live] Animating REAL photo {sh['image'].name} -> {dst.name}...", flush=True)
        res = animate_visual_clip(
            sh["image"],
            sh["prompt"],
            out_mp4=tmp,
            duration_sec=int(sh["dur"]),
            timeout_sec=110,
            negative_prompt=sh["neg"],
        )
        if not (res and Path(res).is_file() and Path(res).stat().st_size > 50_000):
            raise SystemExit(
                f"STOPPED: Live AI video failed/quota exhausted on {sh['id']} — refusing to fall back to stills or 2.5D photo motion."
            )
        shutil.move(res, dst)
        generated_real[sh["id"]] = dst
        print(f"[jan01_live] OK {dst.name} ({dst.stat().st_size // 1024}KB)", flush=True)

    if args.clips_only:
        print("ALL_6_REAL_LIVE_CLIPS_READY", flush=True)
        return

    # 2. Sequence 9 QA-VERIFIED 100% REAL LIVE WAN 2.2 AI CLIPS synced to Rahul Patil's 44.38s VO
    # Format: (clip_path, start_trim_sec, target_dur_sec)
    timeline = [
        (generated_real["real_05_jan1_garlands"], 0.00, 4.80),    # 0.00-4.80s: Hook — 1 Jan 2027 Centenary (Real marigold Vijaystambh)
        (generated_real["real_03_ambedkar_1927"], 0.00, 5.00),    # 4.80-9.80s: REAL 1 Jan 1927 archival photo at Vijaystambh
        (generated_real["real_04_ambedkar_portrait"], 0.45, 3.70),# 9.80-13.50s: REAL iconic Dr. Ambedkar portrait on "भारतरत्न डॉ. बाबासाहेब आंबेडकर"
        (generated_real["real_01_obelisk"], 0.00, 3.30),          # 13.50-16.80s: REAL Koregaon Bhima Vijaystambh obelisk
        (generated_real["real_02_inscription"], 0.00, 4.70),      # 16.80-21.50s: REAL 1822 Marathi inscription tablet
        (EXISTING_LIVE / "scene_2.mp4", 0.00, 3.80),              # 21.50-25.30s: Live Wan 2.2 Dr. Ambedkar solo walking toward Vijaystambh
        (EXISTING_LIVE / "scene_3.mp4", 0.00, 4.20),              # 25.30-29.50s: Live Wan 2.2 marigold garland tribute hands
        (EXISTING_LIVE / "scene_4.mp4", 0.00, 5.60),              # 29.50-35.10s: Live Wan 2.2 peaceful 1 Jan visitors
        (generated_real["real_06_flowers_hero"], 0.00, 4.50),     # 35.10-39.60s: Hero wide REAL flower-draped Vijaystambh with floating petals
    ]
    for cp, _, _ in timeline:
        if not (cp.is_file() and cp.stat().st_size > 50_000):
            raise SystemExit(f"Missing real live AI clip: {cp}")

    sample_dir = MEDIA_DIR / DATE_STR / "master_sample"
    vo_mp3 = sorted(sample_dir.glob("vo_master_*.mp3"))[0]
    ts_json = sample_dir / "vo_word_timestamps.json"
    out_mp4 = POSTS_DIR / DATE_STR / "reel.mp4"
    end_card_sec = 4.95  # Runs cleanly from 39.60s..44.55s while Rahul Patil asks the closing comment question

    with tempfile.TemporaryDirectory(prefix="cg_jan01_live_") as td:
        tmp = Path(td)
        norm_paths = []
        for idx, (src, trim_start, dur) in enumerate(timeline, start=1):
            src_dur = max(0.5, probe_duration(src) - trim_start)
            # Smooth gentle cinema slow-motion so each live AI clip fills its exact VO beat without jumping or looping
            slow = max(1.0, min(1.85, dur / src_dur))
            norm = tmp / f"n_{idx:02d}.mp4"
            vf = (
                f"trim=start={trim_start:.2f},setpts={slow:.4f}*(PTS-STARTPTS),"
                f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=1080:1920,fps=30,settb=1/30000,setsar=1,format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                    "-i", str(src), "-t", f"{dur:.3f}", "-vf", vf, "-an",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                    str(norm),
                ],
                check=True,
            )
            norm_paths.append(norm)

        # Clean hard cuts on beat (zero wavy/blurry warp!)
        concat_txt = tmp / "list.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in norm_paths) + "\n", encoding="utf-8")
        story_mp4 = tmp / "story.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
                str(story_mp4),
            ],
            check=True,
        )
        story_dur = probe_duration(story_mp4)

        end_png = tmp / "end.png"
        _build_minimal_end_card(end_png, "तुम्ही कधी या ऐतिहासिक विजयस्तंभाला भेट दिली आहे का? कमेंटमध्ये नक्की सांगा!")
        end_mp4 = tmp / "end.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-loop", "1", "-i", str(end_png), "-t", f"{end_card_sec:.2f}",
                "-vf", "fps=30,settb=1/30000,format=yuv420p",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                str(end_mp4),
            ],
            check=True,
        )
        base_mp4 = tmp / "base.mp4"
        fade_off = max(0.1, story_dur - 0.25)
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-i", str(story_mp4), "-i", str(end_mp4),
                "-filter_complex",
                f"[0:v]fps=30,settb=1/30000,setpts=PTS-STARTPTS[s0];"
                f"[1:v]fps=30,settb=1/30000,setpts=PTS-STARTPTS[s1];"
                f"[s0][s1]xfade=transition=fade:duration=0.25:offset={fade_off:.3f}[v]",
                "-map", "[v]", "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
                str(base_mp4),
            ],
            check=True,
        )
        total_dur = probe_duration(base_mp4)

        hud_png = tmp / "hud.png"
        _build_cinema_hud_overlay(hud_png, ai_label="मूळ छायाचित्रे + AI अ‍ॅनिमेशन")

        frame0_jpg = tmp / "f0.jpg"
        subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(story_mp4), "-vframes", "1", str(frame0_jpg)], check=True)
        hook_mov = tmp / "hook.mov"
        build_kinetic_hook_mov(
            style="word_jump",
            out_mov=hook_mov,
            work_dir=tmp / "hk",
            pill_or_lead="१ जानेवारी १९२७...",
            hero_word="शताब्दी वर्ष",
            subline="कोरेगाव भीमा आणि डॉ. बाबासाहेब आंबेडकर",
            duration_sec=3.0,
            fps=30,
            bg_image_path=frame0_jpg,
        )

        # Clean Marathi VO + subtle tanpura BGM ONLY (NO SFX over VO!)
        mixed_audio = tmp / "audio.m4a"
        audio_cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(vo_mp3)]
        if BGM_PATH.is_file():
            audio_cmd += ["-stream_loop", "-1", "-i", str(BGM_PATH)]
            af = (
                f"[0:a]aresample=44100,volume=1.12,apad=whole_dur={total_dur:.3f}[vo];"
                f"[1:a]aresample=44100,volume=0.11,atrim=0:{total_dur:.3f},"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.0, total_dur - 1.5):.2f}:d=1.5[bgm];"
                f"[vo][bgm]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
            )
        else:
            af = f"[0:a]aresample=44100,volume=1.12,apad=whole_dur={total_dur:.3f},alimiter=limit=0.95[aout]"
        audio_cmd += ["-filter_complex", af, "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(mixed_audio)]
        subprocess.run(audio_cmd, check=True)

        ts_doc = json.loads(ts_json.read_text(encoding="utf-8"))
        sub_overlays = _build_small_face_safe_subtitles(ts_doc.get("words") or [], tmp / "subs", end_limit_sec=story_dur - 0.15)

        comp_cmd = [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-i", str(base_mp4), "-i", str(hud_png), "-i", str(hook_mov), "-i", str(mixed_audio),
        ]
        for sp, _, _ in sub_overlays:
            comp_cmd += ["-i", str(sp)]
        fg = [
            f"[0:v][1:v]overlay=0:0:enable='lt(t,{story_dur - 0.10:.3f})'[v_hud]",
            "[v_hud][2:v]overlay=0:0:enable='between(t,0.0,3.0)'[v_hook]",
        ]
        last = "v_hook"
        for idx, (_, s, e) in enumerate(sub_overlays):
            nxt = f"vs{idx}"
            fg.append(f"[{last}][{4 + idx}:v]overlay=0:1560:enable='between(t,{s:.3f},{e:.3f})'[{nxt}]")
            last = nxt
        fscript = tmp / "fg.txt"
        fscript.write_text(";\n".join(fg), encoding="utf-8")
        comp_cmd += [
            "-filter_complex_script", str(fscript),
            "-map", f"[{last}]", "-map", "3:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart",
            str(out_mp4),
        ]
        subprocess.run(comp_cmd, check=True)

    print(f"JAN01_REAL_LIVE_REEL_READY {out_mp4} ({probe_duration(out_mp4):.2f}s / {out_mp4.stat().st_size / 1e6:.2f}MB)", flush=True)


if __name__ == "__main__":
    main()
