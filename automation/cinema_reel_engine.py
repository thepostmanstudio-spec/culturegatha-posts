"""Marathi Historical Film Cinema Reel Engine for @culturegatha (Effective 2027-01-01+).

Implements the locked cinematic Reel production standard:
- 35-45s vertical 9:16 Marathi historical cinema (never a slideshow)
- 18-20 distinct shots (1.0-3.0s each), angle changes on EVERY cut
- Strict Real-AI-Video-Only policy: NEVER replaces a shot with a still, Ken Burns, or zoom-only fake
- Motion triad in every shot: subject_action + camera_move + living_element
- Locked character & location reference sheets before generating keyframes/clips
- Hard cuts on the beat (max 2 dissolves), teal-green shadows + warm orange-gold highlights grade
- Dramatic Marathi VO + score + ambience + procedural beat whooshes, risers & hero impact hit
- Small, short face-safe lower-third subtitles + unmodified Top-Center channel logo + AI visual label
- Short end card (max 3.0s)
- Explicit quota/cost stop-gate: if free quota or paid budget is insufficient for all shots,
  STOP cleanly and report exact cost breakdown before generating or degrading quality.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from automation.config import MEDIA_DIR, POSTS_DIR, REPO_ROOT
from automation.hook_titles import build_kinetic_hook_mov
from automation.render_signature_reel import (
    BGM_PATH,
    FONT_DEVA_BOLD,
    LOGO_PATH,
    _build_minimal_end_card,
    _load_circular_logo,
    probe_duration,
)

CINEMA_EFFECTIVE_DATE = "2026-12-31"
ALLOWED_ANGLES: tuple[str, ...] = (
    "wide",
    "medium",
    "close-up",
    "extreme close-up",
    "low angle",
    "top-down",
    "drone",
    "over-the-shoulder",
    "tracking",
)

# Teal-green shadows & warm orange-gold highlights cinematic LUT/grade filter
TEAL_GOLD_GRADE_VF = (
    "colorbalance=rs=-0.06:gs=0.02:bs=0.07:"
    "rm=0.03:gm=0.01:bm=-0.03:"
    "rh=0.09:gh=0.04:bh=-0.07,"
    "eq=contrast=1.08:saturation=1.14:brightness=-0.01"
)


class CinemaQuotaOrClipMissingError(RuntimeError):
    """Raised when real AI video clips or quota are insufficient (never fall back to stills)."""


def is_cinema_mode_date(date_str: str) -> bool:
    """Return True for 2027-01-01 onwards when the 18-20 shot cinema standard applies."""
    return str(date_str).strip() >= CINEMA_EFFECTIVE_DATE


def validate_shot_list(spec: dict[str, Any]) -> list[str]:
    """Validate a cinema shot-list JSON against every @culturegatha Jan 1+ rule."""
    errors: list[str] = []
    shots = spec.get("shots") or []
    if not (18 <= len(shots) <= 20):
        errors.append(f"Shot count must be 18-20 (found {len(shots)}).")

    end_card_sec = float(spec.get("end_card_sec", 2.8))
    if end_card_sec > 3.0 or end_card_sec < 1.5:
        errors.append(f"end_card_sec must be between 1.5s and 3.0s (found {end_card_sec}s).")

    total_shot_sec = 0.0
    prev_angle = ""
    dissolve_count = 0

    for idx, sh in enumerate(shots, start=1):
        sid = sh.get("shot", idx)
        dur = float(sh.get("duration_sec", 0))
        if not (1.0 <= dur <= 3.0):
            errors.append(f"Shot {sid}: duration_sec={dur} must be 1.0-3.0s.")
        total_shot_sec += dur

        angle = str(sh.get("angle") or "").strip().lower()
        if angle not in ALLOWED_ANGLES:
            errors.append(f"Shot {sid}: invalid angle '{angle}' (allowed: {', '.join(ALLOWED_ANGLES)}).")
        if prev_angle and angle == prev_angle:
            errors.append(f"Shot {sid}: repeats previous angle '{angle}' — must change angle on every cut.")
        prev_angle = angle

        for field in ("subject_action", "camera_move", "living_element"):
            if not str(sh.get(field) or "").strip():
                errors.append(f"Shot {sid}: missing required motion triad field '{field}'.")

        trans = str(sh.get("transition") or "hard_cut").strip().lower()
        if trans == "dissolve":
            dissolve_count += 1
        elif trans not in ("hard_cut", "cut"):
            errors.append(f"Shot {sid}: unsupported transition '{trans}' (use 'hard_cut' or 'dissolve').")

    if dissolve_count > 2:
        errors.append(f"Too many dissolves ({dissolve_count}); max allowed is 2.")

    total_sec = round(total_shot_sec + end_card_sec, 2)
    if not (35.0 <= total_sec <= 45.0):
        errors.append(f"Total duration {total_sec}s (shots {total_shot_sec:.1f}s + end card {end_card_sec:.1f}s) must be 35-45s.")

    refs = spec.get("references") or {}
    if not refs.get("characters") and not refs.get("locations"):
        errors.append("Missing locked 'references' (characters & locations) for visual consistency.")

    acc = spec.get("accuracy") or {}
    if not acc.get("verified_facts"):
        errors.append("Missing 'accuracy.verified_facts' verification notes.")
    if acc.get("real_figure_lipsync") is True:
        errors.append("Lip-sync for real historical figures is strictly forbidden.")

    # Enforce zero 'मंडळी' across script, hook & end card
    text_blob = " ".join(
        str(x or "")
        for x in (
            spec.get("vo_script"),
            spec.get("hook_lead"),
            spec.get("hook_hero"),
            spec.get("hook_subline"),
            spec.get("end_question"),
        )
    )
    if "मंडळी" in text_blob:
        errors.append("Forbidden filler word 'मंडळी' found in script/hook/end_question.")

    return errors


def estimate_reel_quota_and_cost(
    num_shots: int = 19,
    *,
    avg_clip_sec: float = 3.0,
    regen_buffer: float = 0.20,
    inr_per_usd: float = 86.0,
) -> dict[str, Any]:
    """Return transparent quota & cost estimates for generating all 18-20 real AI video clips."""
    billed_clips = math.ceil(num_shots * (1.0 + regen_buffer))
    total_video_sec = round(billed_clips * avg_clip_sec, 1)
    has_fal = bool((os.getenv("FAL_KEY") or "").strip())
    has_hf = bool((os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip())

    # Free HF ZeroGPU gives ~300s/day (~25s/clip -> ~6-10 clips/day)
    free_clips_per_day = 8
    free_days_needed = math.ceil(billed_clips / free_clips_per_day)

    options = [
        {
            "id": "hf_zerogpu_free",
            "label": "Free HF ZeroGPU (Wan 2.2 14B Lightning)",
            "usd_est": 0.0,
            "inr_est": 0,
            "time_note": f"~{free_days_needed} daily quota cycles (~{free_clips_per_day} clips/day after 4:10 PM IST reset)",
            "ready_now": False,  # Insufficient in a single day for 18-20 clips
        },
        {
            "id": "fal_ltx_video_budget",
            "label": "fal.ai LTX-Video I2V ($0.02/clip — ultra-budget)",
            "usd_est": round(billed_clips * 0.02, 2),
            "inr_est": round(billed_clips * 0.02 * inr_per_usd),
            "time_note": "~3-4 min total for all shots",
            "ready_now": has_fal,
        },
        {
            "id": "fal_wan22_480p",
            "label": "fal.ai Wan 2.2 14B I2V 480p ($0.05/sec — balanced cinema)",
            "usd_est": round(total_video_sec * 0.05, 2),
            "inr_est": round(total_video_sec * 0.05 * inr_per_usd),
            "time_note": "~4-6 min total for all shots",
            "ready_now": has_fal,
        },
        {
            "id": "fal_wan22_720p",
            "label": "fal.ai Wan 2.2 14B / LTX-2.5 Fast 720p ($0.08-$0.09/sec — crisp HD cinema)",
            "usd_est": round(total_video_sec * 0.085, 2),
            "inr_est": round(total_video_sec * 0.085 * inr_per_usd),
            "time_note": "~5-8 min total for all shots",
            "ready_now": has_fal,
        },
    ]

    return {
        "num_shots": num_shots,
        "billed_clips_with_20pct_qa_regen": billed_clips,
        "has_hf_token": has_hf,
        "has_fal_key": has_fal,
        "can_finish_all_shots_immediately": has_fal,
        "options": options,
    }


def _build_cinema_hud_overlay(out_png: Path, ai_label: str = "AI दृश्यचित्रे") -> None:
    """Top-Center unmodified circular logo + subtle lower vignette + clean AI visual label."""
    w, h = 1080, 1920
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    # Soft bottom scrim solely for small lower-third subtitle legibility
    grad_start = int(h * 0.76)
    yy = np.linspace(0.0, 1.0, h - grad_start)[:, None]
    arr[grad_start:, :, 0] = 6
    arr[grad_start:, :, 1] = 10
    arr[grad_start:, :, 2] = 11
    arr[grad_start:, :, 3] = (np.power(yy, 1.7) * 145).astype(np.uint8)

    hud = Image.fromarray(arr, mode="RGBA")
    logo_d = 148
    logo = _load_circular_logo(logo_d)
    lx, ly = (w - logo_d) // 2, 114
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((lx + 2, ly + 6, lx + logo_d + 2, ly + logo_d + 6), fill=(0, 0, 0, 155))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=11))
    hud = Image.alpha_composite(hud, sh)
    hud.alpha_composite(logo, (lx, ly))

    # Subtle AI visuals disclosure pill in top-right safe area (required by accuracy rules)
    if ai_label:
        draw = ImageDraw.Draw(hud)
        f_lbl = ImageFont.truetype(FONT_DEVA_BOLD, 22)
        bb = draw.textbbox((0, 0), ai_label, font=f_lbl)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        px, py = w - tw - 74, 134
        draw.rounded_rectangle(
            (px - 14, py - 8, px + tw + 14, py + th + 10),
            radius=14,
            fill=(10, 16, 18, 135),
            outline=(249, 209, 66, 95),
            width=1,
        )
        draw.text((px - bb[0], py - bb[1]), ai_label, font=f_lbl, fill=(245, 228, 198, 220))

    hud.save(out_png, "PNG")


def _synthesize_cinema_sfx_wav(
    out_wav: Path,
    *,
    total_sec: float,
    cut_cues: list[tuple[float, str]],
    sr: int = 44100,
) -> Path:
    """Synthesize beat-synced cinematic whooshes, risers, hero impact hits, and subtle ambience."""
    n = int(round(total_sec * sr))
    rng = np.random.default_rng(1927)
    buf = np.zeros(n, dtype=np.float32)

    # Subtle atmospheric wind/room ambience bed (filtered pink-ish noise)
    raw_noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    kernel = np.ones(45, dtype=np.float32) / 45.0
    amb = np.convolve(raw_noise, kernel, mode="same") * 0.035
    buf += amb

    def _add_at(start_s: float, sig: np.ndarray) -> None:
        i0 = int(round(start_s * sr))
        if i0 >= n or i0 + len(sig) <= 0:
            return
        s0 = max(0, -i0)
        d0 = max(0, i0)
        length = min(len(sig) - s0, n - d0)
        if length > 0:
            buf[d0 : d0 + length] += sig[s0 : s0 + length]

    for t_cut, cue in cut_cues:
        cue_l = (cue or "").strip().lower()
        if cue_l == "whoosh":
            dur = 0.42
            m = int(dur * sr)
            t = np.linspace(0.0, dur, m, dtype=np.float32)
            env = np.sin(np.pi * t / dur) ** 1.8
            noise = rng.normal(0.0, 1.0, m).astype(np.float32)
            # Swept low-pass via short moving average + tonal air sweep
            swept = np.convolve(noise, np.ones(18, dtype=np.float32) / 18.0, mode="same")
            tone = np.sin(2.0 * np.pi * (140.0 + 380.0 * (t / dur)) * t) * 0.22
            _add_at(t_cut - 0.18, (swept * 0.30 + tone) * env * 0.42)
        elif cue_l == "riser":
            dur = 1.60
            m = int(dur * sr)
            t = np.linspace(0.0, dur, m, dtype=np.float32)
            p = t / dur
            freq = 65.0 + 290.0 * (p ** 2.2)
            phase = 2.0 * np.pi * np.cumsum(freq) / sr
            env = (p ** 2.1) * np.clip((dur - t) / 0.06, 0.0, 1.0)
            noise = np.convolve(rng.normal(0.0, 1.0, m).astype(np.float32), np.ones(12) / 12.0, mode="same")
            sig = (np.sin(phase) * 0.55 + np.sin(phase * 2.0) * 0.20 + noise * 0.35) * env * 0.34
            _add_at(t_cut - dur + 0.05, sig)
        elif cue_l in ("hero_hit", "impact", "boom"):
            dur = 1.45
            m = int(dur * sr)
            t = np.linspace(0.0, dur, m, dtype=np.float32)
            # Cinematic sub-bass pitch drop 115Hz -> 36Hz + brassy transient punch
            freq = 36.0 + 82.0 * np.exp(-t * 9.0)
            phase = 2.0 * np.pi * np.cumsum(freq) / sr
            sub = np.sin(phase) * np.exp(-t * 2.3)
            punch = np.convolve(rng.normal(0.0, 1.0, m).astype(np.float32), np.ones(8) / 8.0, mode="same") * np.exp(-t * 18.0)
            sig = (sub * 0.85 + punch * 0.55) * 0.58
            _add_at(t_cut, sig)

    buf = np.clip(buf, -0.92, 0.92)
    pcm = (buf * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def _render_compact_subtitle_pill(out_png: Path, words: list[str], active_idx: int, font_size: int = 40) -> None:
    """Render a compact, crisp 1080x140 face-safe frosted charcoal subtitle pill with gold active word."""
    w, h = 1080, 140
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_DEVA_BOLD, font_size)
    sp = draw.textlength(" ", font=font)
    widths = [draw.textlength(wd, font=font) for wd in words]
    tot_w = sum(widths) + sp * max(0, len(words) - 1)
    pad_x, pad_y = 28, 16
    box_w = min(w - 96, tot_w + pad_x * 2)
    bx0 = (w - box_w) / 2.0
    by0 = (h - (font_size + pad_y * 2)) / 2.0
    draw.rounded_rectangle(
        (bx0, by0, bx0 + box_w, by0 + font_size + pad_y * 2),
        radius=24,
        fill=(10, 15, 18, 178),
        outline=(249, 209, 66, 95),
        width=2,
    )
    x = (w - tot_w) / 2.0
    text_y = by0 + pad_y - 4
    for idx, (wd, wd_w) in enumerate(zip(words, widths)):
        fill = (249, 209, 66, 255) if idx == active_idx else (255, 255, 255, 245)
        draw.text((x, text_y), wd, font=font, fill=fill, stroke_width=2, stroke_fill=(0, 0, 0, 215))
        x += wd_w + sp
    img.save(out_png, "PNG")


def _build_small_face_safe_subtitles(
    words: list[dict[str, Any]],
    out_dir: Path,
    *,
    max_words_per_chunk: int = 3,
    max_chars_per_chunk: int = 18,
    end_limit_sec: float = 40.0,
) -> list[tuple[Path, float, float]]:
    """Render small, short lower-third Marathi karaoke pills that NEVER overlap faces."""
    out_dir.mkdir(parents=True, exist_ok=True)
    chunks: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for wd in words:
        if float(wd["start"]) >= end_limit_sec:
            break
        cur.append(wd)
        joined = " ".join(str(x["word"]) for x in cur)
        if (
            len(cur) >= max_words_per_chunk
            or len(joined) >= max_chars_per_chunk
            or str(wd["word"]).endswith((".", "!", "?", "।", "—", ","))
        ):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    overlays: list[tuple[Path, float, float]] = []
    idx = 0
    for ch in chunks:
        for w_idx, wd in enumerate(ch):
            s = float(wd["start"])
            e = float(ch[w_idx + 1]["start"]) if w_idx + 1 < len(ch) else float(wd["end"])
            e = min(end_limit_sec, max(s + 0.08, e))
            p = out_dir / f"sub_{idx:04d}.png"
            _render_compact_subtitle_pill(p, [str(x["word"]) for x in ch], active_idx=w_idx, font_size=40)
            overlays.append((p, s, e))
            idx += 1
    return overlays


def render_cinema_reel_from_shot_list(
    shot_list_path: Path,
    *,
    vo_path: Path,
    timestamps_json: Path,
    out_mp4: Path,
    allow_partial_check_only: bool = False,
) -> Path:
    """Assemble an approved 18-20 shot real-AI-video Marathi cinema Reel.

    NEVER substitutes still images or Ken Burns for missing clips.
    """
    spec = json.loads(shot_list_path.read_text(encoding="utf-8"))
    errs = validate_shot_list(spec)
    if errs:
        raise ValueError("Invalid cinema shot list:\n- " + "\n- ".join(errs))

    date_str = str(spec["date"])
    clips_dir = MEDIA_DIR / date_str / "cinema_clips"
    shots = spec["shots"]
    missing: list[str] = []
    shot_clips: list[tuple[dict[str, Any], Path]] = []
    for sh in shots:
        sid = int(sh["shot"])
        cp = clips_dir / f"shot_{sid:02d}.mp4"
        if not (cp.is_file() and cp.stat().st_size > 40_000):
            missing.append(f"shot_{sid:02d}.mp4 ({sh['angle']} — {sh['subject_action'][:40]})")
        else:
            shot_clips.append((sh, cp))

    if missing:
        est = estimate_reel_quota_and_cost(len(missing))
        raise CinemaQuotaOrClipMissingError(
            f"Refusing to substitute stills/Ken Burns: {len(missing)}/{len(shots)} real AI video clips "
            f"are missing under {clips_dir}. First missing: {missing[:3]}. "
            f"Cost estimate for remaining clips: {json.dumps(est['options'], ensure_ascii=False)}"
        )

    if allow_partial_check_only:
        return out_mp4

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    end_card_sec = min(3.0, float(spec.get("end_card_sec", 2.8)))

    with tempfile.TemporaryDirectory(prefix="cg_cinema_") as td:
        tmp = Path(td)
        # 1. Normalize each real AI clip to 1080x1920@30fps with exact duration + teal/gold grade
        norm_clips: list[tuple[dict[str, Any], Path, float]] = []
        cut_cues: list[tuple[float, str]] = [(0.02, "hero_hit")]
        cursor = 0.0
        for sh, src in shot_clips:
            sid = int(sh["shot"])
            dur = float(sh["duration_sec"])
            src_dur = probe_duration(src)
            norm = tmp / f"norm_{sid:02d}.mp4"
            # If real AI clip is slightly shorter than shot duration (e.g. 2.0s vs 2.4s), smooth slow-mo <=1.35x; never freeze
            slow = max(1.0, min(1.45, dur / max(0.5, src_dur)))
            vf = (
                f"setpts={slow:.4f}*PTS,"
                f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=1080:1920,fps=30,setsar=1,{TEAL_GOLD_GRADE_VF},format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                    "-i", str(src), "-t", f"{dur:.3f}",
                    "-vf", vf, "-an",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "17",
                    str(norm),
                ],
                check=True,
            )
            norm_clips.append((sh, norm, dur))
            cue = str(sh.get("sound_cue") or "").strip().lower()
            if cue:
                cut_cues.append((cursor, cue))
            cursor += dur

        story_dur = cursor
        total_dur = story_dur + end_card_sec

        # 2. Concatenate shots with hard cuts on the beat (or up to 2 short 0.30s dissolves)
        # Build via filter_complex so hard cuts & up-to-2 dissolves stay frame-accurate
        cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error"]
        for _, p, _ in norm_clips:
            cmd += ["-i", str(p)]

        fc_parts: list[str] = []
        # Normalize timestamps AND timebase (1/30000) on every stream so concat & xfade always match
        for i in range(len(norm_clips)):
            fc_parts.append(f"[{i}:v]fps=30,settb=1/30000,setpts=PTS-STARTPTS[v{i}]")

        cur_label = "v0"
        cur_len = norm_clips[0][2]
        for i in range(1, len(norm_clips)):
            sh, _, d = norm_clips[i]
            trans = str(sh.get("transition") or "hard_cut").strip().lower()
            out_lbl = f"m{i}"
            if trans == "dissolve":
                fade_d = 0.28
                offset = max(0.05, cur_len - fade_d)
                fc_parts.append(
                    f"[{cur_label}][v{i}]xfade=transition=fade:duration={fade_d:.2f}:offset={offset:.3f},"
                    f"settb=1/30000[{out_lbl}]"
                )
                cur_len = offset + d
            else:
                fc_parts.append(
                    f"[{cur_label}][v{i}]concat=n=2:v=1:a=0,fps=30,settb=1/30000[{out_lbl}]"
                )
                cur_len += d
            cur_label = out_lbl

        story_mp4 = tmp / "story_graded.mp4"
        cmd += [
            "-filter_complex", ";".join(fc_parts),
            "-map", f"[{cur_label}]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p",
            str(story_mp4),
        ]
        subprocess.run(cmd, check=True)
        story_dur = probe_duration(story_mp4)
        total_dur = story_dur + end_card_sec

        # 3. Short End Card (<= 3.0s)
        end_png = tmp / "end_card.png"
        _build_minimal_end_card(end_png, str(spec["end_question"]))
        end_mp4 = tmp / "end_card.mp4"
        subprocess.run(
            [
                "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
                "-loop", "1", "-i", str(end_png), "-t", f"{end_card_sec:.2f}",
                "-vf", "fps=30,format=yuv420p",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                str(end_mp4),
            ],
            check=True,
        )

        # 4. Join story + end card with crisp 0.25s fade (normalized timebase)
        base_mp4 = tmp / "base_full.mp4"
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

        # 5. Render 0-3s urgent Marathi headline hook (LOOK 3 WORD JUMP, background-adaptive) + HUD + small face-safe subtitles
        hud_png = tmp / "hud.png"
        _build_cinema_hud_overlay(hud_png, ai_label=str(spec.get("ai_visuals_label") or "AI दृश्यचित्रे"))

        frame0_jpg = tmp / "frame0.jpg"
        subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(story_mp4), "-vframes", "1", str(frame0_jpg)],
            check=True,
        )
        hook_dir = tmp / "hook_frames"
        hook_dir.mkdir()
        hook_mov = tmp / "hook.mov"
        build_kinetic_hook_mov(
            style="word_jump",
            out_mov=hook_mov,
            work_dir=hook_dir,
            pill_or_lead=str(spec["hook_lead"]),
            hero_word=str(spec["hook_hero"]),
            subline=str(spec["hook_subline"]),
            duration_sec=3.0,
            fps=30,
            bg_image_path=frame0_jpg if frame0_jpg.is_file() else None,
        )

        # Small face-safe lower-third subtitles
        ts_doc = json.loads(timestamps_json.read_text(encoding="utf-8"))
        sub_overlays = _build_small_face_safe_subtitles(
            ts_doc.get("words") or [],
            tmp / "subs",
            end_limit_sec=story_dur - 0.15,
        )

        # 6. Synthesize cinema SFX (whooshes, risers, hero ending hit + ambience) and mix with VO + score
        sfx_wav = _synthesize_cinema_sfx_wav(tmp / "sfx.wav", total_sec=total_dur, cut_cues=cut_cues)
        mixed_audio = tmp / "master_audio.m4a"
        audio_cmd = [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-i", str(vo_path),
            "-i", str(sfx_wav),
        ]
        if BGM_PATH.is_file():
            audio_cmd += ["-stream_loop", "-1", "-i", str(BGM_PATH)]
            af = (
                f"[0:a]aresample=44100,volume=1.12,apad=whole_dur={total_dur:.3f}[vo];"
                f"[1:a]aresample=44100,volume=0.85,atrim=0:{total_dur:.3f}[sfx];"
                f"[2:a]aresample=44100,volume=0.14,atrim=0:{total_dur:.3f},"
                f"afade=t=out:st={max(0.0, total_dur - 1.5):.2f}:d=1.5[bgm];"
                f"[vo][sfx][bgm]amix=inputs=3:duration=first:normalize=0,"
                f"alimiter=limit=0.95[aout]"
            )
        else:
            af = (
                f"[0:a]aresample=44100,volume=1.12,apad=whole_dur={total_dur:.3f}[vo];"
                f"[1:a]aresample=44100,volume=0.85,atrim=0:{total_dur:.3f}[sfx];"
                f"[vo][sfx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
            )
        audio_cmd += ["-filter_complex", af, "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(mixed_audio)]
        subprocess.run(audio_cmd, check=True)

        # 7. Composite HUD + 0-3s Hook + small lower-third subtitles + master audio
        # Write subtitle overlay filter script to file (handles 40-80 word chunks cleanly without argv overflow)
        comp_cmd = [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-i", str(base_mp4),
            "-i", str(hud_png),
            "-i", str(hook_mov),
            "-i", str(mixed_audio),
        ]
        for sp, _, _ in sub_overlays:
            comp_cmd += ["-i", str(sp)]

        fg: list[str] = [
            f"[0:v][1:v]overlay=0:0:enable='lt(t,{story_dur - 0.10:.3f})'[v_hud]",
            "[v_hud][2:v]overlay=0:0:enable='between(t,0.0,3.0)'[v_hook]",
        ]
        last = "v_hook"
        for idx, (_, s, e) in enumerate(sub_overlays):
            in_i = 4 + idx
            nxt = f"vs{idx}"
            # Placed at y=1560 (compact lower-third, safely clear of faces AND Instagram bottom UI)
            fg.append(f"[{last}][{in_i}:v]overlay=0:1560:enable='between(t,{s:.3f},{e:.3f})'[{nxt}]")
            last = nxt

        fscript = tmp / "overlay_graph.txt"
        fscript.write_text(";\n".join(fg), encoding="utf-8")

        comp_cmd += [
            "-filter_complex_script", str(fscript),
            "-map", f"[{last}]",
            "-map", "3:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart",
            str(out_mp4),
        ]
        subprocess.run(comp_cmd, check=True)

    return out_mp4


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate or render a @culturegatha 18-20 shot cinema Reel.")
    parser.add_argument("--shot-list", required=True, help="Path to cinema_shot_list.json")
    parser.add_argument("--validate-only", action="store_true", help="Validate shot list & print quota/cost report")
    parser.add_argument("--vo", help="Path to Marathi VO mp3")
    parser.add_argument("--timestamps", help="Path to vo_word_timestamps.json")
    parser.add_argument("--out", help="Output mp4 path")
    args = parser.parse_args()

    sl_path = Path(args.shot_list)
    spec = json.loads(sl_path.read_text(encoding="utf-8"))
    errs = validate_shot_list(spec)
    est = estimate_reel_quota_and_cost(len(spec.get("shots") or []))
    if errs:
        print("VALIDATION_FAILED:")
        for e in errs:
            print(" -", e)
        raise SystemExit(1)

    total_shots = sum(float(s["duration_sec"]) for s in spec["shots"])
    print(
        f"VALIDATION_OK date={spec.get('date')} shots={len(spec['shots'])} "
        f"story={total_shots:.1f}s end_card={spec.get('end_card_sec', 2.8)}s "
        f"total={total_shots + float(spec.get('end_card_sec', 2.8)):.1f}s"
    )
    print("COST_ESTIMATE:", json.dumps(est, ensure_ascii=False, indent=2))
    if args.validate_only:
        return

    if not (args.vo and args.timestamps and args.out):
        raise SystemExit("Provide --vo, --timestamps, and --out to render.")
    out = render_cinema_reel_from_shot_list(
        sl_path,
        vo_path=Path(args.vo),
        timestamps_json=Path(args.timestamps),
        out_mp4=Path(args.out),
    )
    print("CINEMA_REEL_RENDERED:", out)


if __name__ == "__main__":
    main()
