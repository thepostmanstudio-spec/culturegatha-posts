"""Calendar-driven 4-slot daily kit builder strictly locked to @culturegatha.

Reads the exact immutable schedule from `brands/content_calendar.json` for `--date YYYY-MM-DD`
and produces all 4 locked Master Style deliverables under `posts/culturegatha/<YYYY-MM-DD>/`:
  1. `p1.png`                (09:00 IST — Static Feed Post, 1080x1350)
  2. `carousel/slide_1..5`   (13:00 IST — 5-Slide Carousel, 1080x1350)
  3. `reel.mp4` + `reel_cover.png` (19:00 IST — Marathi VO Reel, 1080x1920, Patil or Rahul Patil VO)
  4. `story.png`             (20:30 IST — Reel Promo Story, 1080x1920)
  + `publish.json` (locked to @culturegatha IG 41012951211653476) and `POST_GUIDE.md`
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from automation.config import (
    BRANDS_DIR,
    IST,
    LOCKED_FB_COMPOSIO_ACCOUNT,
    LOCKED_FB_PAGE_ID,
    LOCKED_FB_PAGE_NAME,
    LOCKED_IG_COMPOSIO_ACCOUNT,
    LOCKED_IG_USER_ID,
    LOCKED_IG_USERNAME,
    MEDIA_DIR,
    POSTS_DIR,
    REPO_ROOT,
    clean_caption,
    raw_github_url,
)
from automation.media_fetcher import (
    WikimediaCommonsClient,
    _resolve_approved_voice,
    generate_word_timed_vo,
    try_fetch_original_article_photos,
)
from automation.media_pipeline import animate_visual_clip
from automation.render_signature_reel import probe_duration, render_signature_reel
from automation.render_static_carousel import (
    render_carousel_content_slide,
    render_carousel_end_slide,
    render_reel_cover,
    render_static_post,
    render_story,
)

CALENDAR_PATH = BRANDS_DIR / "content_calendar.json"

_HERITAGE_FALLBACK_QUERIES: tuple[str, ...] = (
    "Maharashtra fort architecture",
    "Maharashtra temple stone",
    "Sahyadri mountain Maharashtra",
    "Ellora Caves Maharashtra",
    "Raigad fort Maharashtra",
    "Konkan coast Maharashtra",
)


def load_calendar_entry(date_str: str) -> dict[str, Any] | None:
    if not CALENDAR_PATH.is_file():
        return None
    doc = json.loads(CALENDAR_PATH.read_text(encoding="utf-8"))
    for item in doc.get("schedule", []):
        if item.get("date") == date_str:
            return item
    return None


def _find_local_images(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(folder.iterdir()):
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") and p.stat().st_size > 10_000:
            out.append(p)
    return out


def _fetch_heritage_images(
    *,
    queries: list[str],
    source_urls: list[str],
    dest_dir: Path,
    count: int,
    prefix: str,
    wm: WikimediaCommonsClient,
) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    existing = _find_local_images(dest_dir)
    if len(existing) >= count:
        return existing[:count]

    paths: list[Path] = list(existing)
    # 1. Try Wikimedia Commons / Wikipedia first (clean documentary heritage photography, zero watermarks)
    need = count - len(paths)
    if need > 0 and queries:
        try:
            items = wm.fetch_photos(queries, dest_dir, count=need, prefix=prefix)
            paths.extend(it.path for it in items)
        except Exception as exc:
            print(f"[calendar_build] Wikimedia query failed ({queries[:2]}): {exc}", flush=True)

    # 2. Try verified article og:image / inline photos from source_urls (skip PDFs)
    need = count - len(paths)
    web_urls = [u for u in source_urls if ".pdf" not in u.lower()]
    if need > 0 and web_urls:
        try:
            art_items = try_fetch_original_article_photos(web_urls, dest_dir, limit=need)
            paths.extend(it.path for it in art_items)
        except Exception:
            pass

    # 3. Guaranteed Maharashtra heritage fallback so automated daily builds never crash
    need = count - len(paths)
    if need > 0:
        try:
            fb_items = wm.fetch_photos(list(_HERITAGE_FALLBACK_QUERIES), dest_dir, count=need, prefix=f"{prefix}_fb")
            paths.extend(it.path for it in fb_items)
        except Exception:
            pass

    return paths[:count]


def _ken_burns_clip(image_path: Path, out_mp4: Path, *, duration_sec: float = 5.0, motion_idx: int = 0) -> Path:
    """Render a silky 30fps 1080x1920 cinematic Ken Burns clip from a still heritage frame."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = max(60, int(round(duration_sec * 30)))
    # Pre-scale high-res canvas (1620x2880) so zoompan has zero jitter or aliasing
    patterns = [
        # Slow smooth push-in centered
        f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,crop=1620:2880,"
        f"zoompan=z='1.0+0.11*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30",
        # Gentle drift left-to-right with slight zoom
        f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,crop=1620:2880,"
        f"zoompan=z='1.08':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30",
        # Slow pull-out reveal
        f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,crop=1620:2880,"
        f"zoompan=z='1.12-0.11*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30",
        # Gentle drift right-to-left with slight vertical tilt
        f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,crop=1620:2880,"
        f"zoompan=z='1.08':x='(iw-iw/zoom)*(1-on/{frames})':y='(ih-ih/zoom)*(0.45+0.10*on/{frames})':d={frames}:s=1080x1920:fps=30",
    ]
    vf = patterns[motion_idx % len(patterns)] + ",setsar=1,format=yuv420p"
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-y", "-loglevel", "error",
            "-loop", "1", "-i", str(image_path),
            "-vf", vf,
            "-t", f"{duration_sec:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4


def _resolve_or_generate_vo(
    *,
    media_dir: Path,
    script: str,
    voice_key: str,
    force_vo: bool = False,
) -> tuple[Path, Path, str, str]:
    """Reuse existing word-timed VO if matching voice exists, else generate via ElevenLabs eleven_v4 (mr)."""
    resolved_key, voice_id, voice_name = _resolve_approved_voice(voice_key)
    sample_dir = media_dir / "master_sample"
    sample_dir.mkdir(parents=True, exist_ok=True)

    ts_json = sample_dir / "vo_word_timestamps.json"
    preferred_mp3 = sample_dir / f"vo_master_{resolved_key}_v4_mr.mp3"
    legacy_mp3 = sample_dir / "vo_master_rahul_v4_mr.mp3"

    if not force_vo and ts_json.is_file():
        try:
            existing_ts = json.loads(ts_json.read_text(encoding="utf-8"))
            existing_mp3 = preferred_mp3 if preferred_mp3.is_file() else (legacy_mp3 if legacy_mp3.is_file() else None)
            if existing_mp3 and existing_mp3.stat().st_size > 10_000 and existing_ts.get("words"):
                ex_vid = str(existing_ts.get("voice_id") or "")
                if not ex_vid or ex_vid == voice_id:
                    print(f"[calendar_build] Reusing existing VO {existing_mp3.name} ({voice_name})", flush=True)
                    return existing_mp3, ts_json, voice_name, voice_id
        except Exception:
            pass

    print(f"[calendar_build] Generating ElevenLabs eleven_v4 (mr) VO with {voice_name} ({voice_id})...", flush=True)
    mp3_path, ts_path, dur = generate_word_timed_vo(
        script,
        voice_key=resolved_key,
        out_mp3=preferred_mp3,
        out_timestamps_json=ts_json,
    )
    print(f"[calendar_build] VO ready: {mp3_path.name} ({dur:.2f}s, {voice_name})", flush=True)
    return mp3_path, ts_path, voice_name, voice_id


def _load_existing_statuses(pub_file: Path) -> dict[str, dict[str, Any]]:
    """Preserve already-published item records if rebuilding a date."""
    if not pub_file.is_file():
        return {}
    try:
        doc = json.loads(pub_file.read_text(encoding="utf-8"))
        return {
            str(it.get("id")): it
            for it in doc.get("items", [])
            if str(it.get("status") or "").lower() == "published"
        }
    except Exception:
        return {}


from automation.cinema_reel_engine import (
    CinemaQuotaOrClipMissingError,
    estimate_reel_quota_and_cost,
    is_cinema_mode_date,
    render_cinema_reel_from_shot_list,
)


def build_calendar_day(
    date_str: str,
    *,
    animate_ai: bool = True,
    force_rebuild: bool = False,
    force_vo: bool = False,
    preserve_existing_static_carousel: bool = False,
    approve_cinema_reel: bool = False,
    strict_cinema: bool = False,
) -> Path:
    """Build all 4 locked Master Style deliverables + publish.json for a calendar date.

    Automatically uses the 18-20 shot cinema engine whenever `cinema_shot_list.json` is
    explicitly configured for the date (or `strict_cinema=True`), while keeping standard
    daily automated builds (`daily_build.yml`) flowing on schedule with live Wan 2.2 I2V.
    """
    entry = load_calendar_entry(date_str)
    if not entry:
        raise ValueError(f"Date {date_str} not found in {CALENDAR_PATH}")

    out_dir = POSTS_DIR / date_str
    car_dir = out_dir / "carousel"
    media_dir = MEDIA_DIR / date_str
    out_dir.mkdir(parents=True, exist_ok=True)
    car_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    cinema_mode = bool(strict_cinema or (is_cinema_mode_date(date_str) and (media_dir / "cinema_shot_list.json").is_file()))

    slots = entry["slots"]
    static_cfg = slots["static"]
    car_cfg = slots["carousel"]
    reel_cfg = slots["reel"]
    story_cfg = slots["story"]
    wm = WikimediaCommonsClient()

    # --- 1. Resolve Reel Frames & Clips ---
    frames_dir = media_dir / "frames"
    reel_frames = _find_local_images(frames_dir)
    if not reel_frames and reel_cfg.get("reusable_frames_dir"):
        reuse_f = REPO_ROOT / str(reel_cfg["reusable_frames_dir"])
        reel_frames = _find_local_images(reuse_f)
    if len(reel_frames) < 4:
        fetched = _fetch_heritage_images(
            queries=list(reel_cfg.get("scene_queries") or []),
            source_urls=list(reel_cfg.get("source_urls") or []),
            dest_dir=frames_dir,
            count=4,
            prefix="scene",
            wm=wm,
        )
        reel_frames = _find_local_images(frames_dir) or fetched
    if not reel_frames:
        raise RuntimeError(f"Could not obtain any heritage frames for {date_str} Reel.")

    # Resolve/build MP4 video clips
    # From 2027-01-01 onwards (cinema_mode), NEVER generate 4-clip Ken Burns / 2.5D still slideshows.
    clips_dir = media_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []
    if not cinema_mode:
        if reel_cfg.get("reusable_clips_dir"):
            reuse_c = REPO_ROOT / str(reel_cfg["reusable_clips_dir"])
            if reuse_c.is_dir():
                clips = sorted(
                    p for p in reuse_c.iterdir()
                    if p.is_file() and p.suffix.lower() == ".mp4" and p.stat().st_size > 50_000
                )
        if not clips:
            for idx, frame in enumerate(reel_frames[:5], start=1):
                dst = clips_dir / f"scene_{idx}.mp4"
                if dst.is_file() and dst.stat().st_size > 50_000 and not force_rebuild:
                    clips.append(dst)
                    continue
                animated: Path | None = None
                if animate_ai:
                    low_hint = f"{frame.name} {reel_cfg.get('concept', '')}".lower()
                    auto_preset = ""
                    if any(k in low_hint for k in ("river", "water", "indrayani", "ghat", "sea", "wave", "lake", "lotus")):
                        auto_preset = "flowing_water"
                    elif any(k in low_hint for k in ("hand", "tribute", "archive", "sculptor", "pothi", "writing", "tilgul", "offer", "bhakti")):
                        auto_preset = "moving_hands"
                    elif any(k in low_hint for k in ("walk", "visitor", "crowd", "ambedkar", "procession", "march")):
                        auto_preset = "walking_people"
                    prompt = (
                        f"Bring this Maharashtra heritage scene to life ({reel_cfg.get('concept', '')}), "
                        f"photorealistic 35mm cinema, 9:16 vertical, smooth natural motion, no text, no watermark."
                    )
                    try:
                        animated = animate_visual_clip(
                            frame,
                            prompt,
                            out_mp4=dst,
                            duration_sec=4,
                            timeout_sec=150,
                            preset=auto_preset or None,
                        )
                    except Exception as exc:
                        print(f"[calendar_build] AI motion fallback to 2.5D cinema parallax on {frame.name}: {exc}", flush=True)
                        animated = None
                if animated and animated.is_file() and animated.stat().st_size > 50_000:
                    clips.append(animated)
                else:
                    clips.append(_ken_burns_clip(frame, dst, duration_sec=5.5, motion_idx=idx - 1))

    # --- 2. Resolve Static Post Background & Render p1.png (09:00 IST) ---
    p1_out = out_dir / "p1.png"
    if not (preserve_existing_static_carousel and p1_out.is_file() and p1_out.stat().st_size > 50_000):
        static_dir = media_dir / "static"
        static_imgs = _find_local_images(static_dir)
        if not static_imgs:
            static_imgs = _fetch_heritage_images(
                queries=list(static_cfg.get("image_queries") or []),
                source_urls=list(static_cfg.get("source_urls") or []),
                dest_dir=static_dir,
                count=1,
                prefix="static",
                wm=wm,
            )
        static_bg = static_imgs[0] if static_imgs else reel_frames[0]
        render_static_post(
            bg_image=static_bg,
            out_png=p1_out,
            lead_serif=str(static_cfg["lead_serif"]),
            hero_title=str(static_cfg["hero_title"]),
            subline=str(static_cfg["subline"]),
            pill_text=str(static_cfg.get("series_pill") or entry.get("series") or "विसरलेला सुवर्णकाळ"),
        )

    # --- 3. Resolve Carousel Backgrounds & Render 5-Slide Deck (13:00 IST) ---
    car_slides_out = [car_dir / f"slide_{i}.png" for i in range(1, 6)]
    have_all_car = all(p.is_file() and p.stat().st_size > 50_000 for p in car_slides_out)
    if not (preserve_existing_static_carousel and have_all_car):
        car_media_dir = media_dir / "carousel"
        car_imgs = _find_local_images(car_media_dir)
        if len(car_imgs) < 4:
            q_list = list(car_cfg.get("image_queries") or [])
            for sl in car_cfg.get("slides", []):
                if sl.get("image_query"):
                    q_list.append(str(sl["image_query"]))
            car_imgs = _fetch_heritage_images(
                queries=q_list,
                source_urls=list(car_cfg.get("source_urls") or []),
                dest_dir=car_media_dir,
                count=4,
                prefix="car",
                wm=wm,
            )
        while len(car_imgs) < 4:
            car_imgs.append(reel_frames[len(car_imgs) % len(reel_frames)])

        reuse_map = dict(car_cfg.get("reusable_slide_images") or {})

        def _pick_car_bg(slide_idx: int) -> Path:
            key = f"slide_{slide_idx}"
            if key in reuse_map:
                rp = REPO_ROOT / str(reuse_map[key])
                if rp.is_file():
                    return rp
            return car_imgs[(slide_idx - 1) % len(car_imgs)]

        # Slide 1 Cover
        render_static_post(
            bg_image=_pick_car_bg(1),
            out_png=car_dir / "slide_1.png",
            lead_serif=str(car_cfg["lead_serif"]),
            hero_title=str(car_cfg["hero_title"]),
            subline=str(car_cfg["subline"]),
            pill_text="पुढे स्वाइप करा",
        )
        # Slides 2..4 Content
        for idx, sl in enumerate(car_cfg["slides"][:3], start=2):
            render_carousel_content_slide(
                bg_image=_pick_car_bg(idx),
                out_png=car_dir / f"slide_{idx}.png",
                step_label=str(sl["step_label"]),
                headline=str(sl["headline"]),
                body=str(sl["body"]),
                slide_num=idx,
                total_slides=5,
            )
        # Slide 5 Bold Heritage End CTA
        render_carousel_end_slide(
            out_png=car_dir / "slide_5.png",
            question_text=str(car_cfg["end_question"]),
        )

    # --- 4. Render Reel Cover (1080x1920) & Story (1080x1920) ---
    cover_out = out_dir / "reel_cover.png"
    story_out = out_dir / "story.png"
    if not (preserve_existing_static_carousel and cover_out.is_file() and cover_out.stat().st_size > 50_000):
        render_reel_cover(
            bg_image=reel_frames[0],
            out_png=cover_out,
            lead_serif=str(reel_cfg["hook_lead"]),
            hero_title=str(reel_cfg["hook_hero"]),
            subline=str(reel_cfg["hook_subline"]),
            pill_text=str(reel_cfg.get("series_pill") or entry.get("series") or "महाराष्ट्राची गूढकथा"),
        )
    if not (preserve_existing_static_carousel and story_out.is_file() and story_out.stat().st_size > 50_000):
        story_bg = reel_frames[min(3, len(reel_frames) - 1)]
        render_story(
            bg_image=story_bg,
            out_png=story_out,
            lead_serif=str(story_cfg["lead_serif"]),
            hero_title=str(story_cfg["hero_title"]),
            subline=str(story_cfg["subline"]),
            cta_text=str(story_cfg.get("cta_text") or "नवीन रील आत्ताच पाहा"),
        )

    # --- 5. Generate/Reuse Word-Timed Marathi VO & Render Reel (19:00 IST) ---
    reel_out = out_dir / "reel.mp4"
    cinema_reel_ready = False
    cinema_hold_reason = ""

    if cinema_mode:
        shot_list_path = media_dir / "cinema_shot_list.json"
        if shot_list_path.is_file():
            vo_mp3, vo_ts, voice_name, voice_id = _resolve_or_generate_vo(
                media_dir=media_dir,
                script=str(json.loads(shot_list_path.read_text(encoding="utf-8")).get("vo_script") or reel_cfg["vo_script"]),
                voice_key=str(reel_cfg.get("voice") or "patil"),
                force_vo=force_vo,
            )
            try:
                if force_rebuild or not (reel_out.is_file() and reel_out.stat().st_size > 100_000):
                    render_cinema_reel_from_shot_list(
                        shot_list_path,
                        vo_path=vo_mp3,
                        timestamps_json=vo_ts,
                        out_mp4=reel_out,
                    )
                else:
                    render_cinema_reel_from_shot_list(
                        shot_list_path,
                        vo_path=vo_mp3,
                        timestamps_json=vo_ts,
                        out_mp4=reel_out,
                        allow_partial_check_only=True,
                    )
                cinema_reel_ready = True
            except CinemaQuotaOrClipMissingError as exc:
                cinema_hold_reason = str(exc)
                print(f"[CINEMA_GATE] {date_str}: {cinema_hold_reason}", flush=True)
        else:
            resolved_key, voice_id, voice_name = _resolve_approved_voice(str(reel_cfg.get("voice") or "patil"))
            est = estimate_reel_quota_and_cost(19)
            cinema_hold_reason = (
                f"Awaiting approved 18-20 shot cinema_shot_list.json under {media_dir} "
                f"(no Ken Burns/still fallback allowed from 2027-01-01). "
                f"Estimated paid FAL cost if free quota is insufficient: "
                f"${est['options'][1]['usd_est']}-${est['options'][2]['usd_est']}/Reel."
            )
            print(f"[CINEMA_GATE] {date_str}: {cinema_hold_reason}", flush=True)
    else:
        vo_mp3, vo_ts, voice_name, voice_id = _resolve_or_generate_vo(
            media_dir=media_dir,
            script=str(reel_cfg["vo_script"]),
            voice_key=str(reel_cfg.get("voice") or "patil"),
            force_vo=force_vo,
        )
        if force_rebuild or not (reel_out.is_file() and reel_out.stat().st_size > 100_000):
            raw_scene_durs = reel_cfg.get("scene_durations")
            scene_durs = [float(x) for x in raw_scene_durs] if isinstance(raw_scene_durs, list) else None
            render_signature_reel(
                clip_paths=clips,
                vo_path=vo_mp3,
                timestamps_json=vo_ts,
                out_mp4=reel_out,
                series_label=str(reel_cfg.get("series_pill") or entry.get("series") or "महाराष्ट्राची गूढकथा"),
                hook_style="word_jump",
                hook_lead=str(reel_cfg["hook_lead"]),
                hook_hero=str(reel_cfg["hook_hero"]),
                hook_subline=str(reel_cfg["hook_subline"]),
                end_question=str(reel_cfg["end_question"]),
                subtitle_style="pip_frosted_gold",
                scene_durations=scene_durs,
            )

    if reel_out.is_file() and reel_out.stat().st_size > 50_000:
        reel_dur = probe_duration(reel_out)
        reel_mb = reel_out.stat().st_size / (1024 * 1024)
    else:
        reel_dur = 0.0
        reel_mb = 0.0

    # --- 6. Write publish.json (preserving any already-published slots) ---
    pub_file = out_dir / "publish.json"
    already_pub = _load_existing_statuses(pub_file)

    reel_status = "planned"
    story_status = "planned"
    hold_note = ""
    if cinema_mode and not (cinema_reel_ready and approve_cinema_reel):
        reel_status = "hold"
        story_status = "hold"
        hold_note = cinema_hold_reason or (
            "Held automatically per Jan 1+ Marathi Historical Cinema standard "
            "(18-20 real AI video clips + preview approval required before publishing)."
        )

    reel_item: dict[str, Any] = {
        "id": "reel",
        "calendar_id": str(reel_cfg.get("id") or f"CG-{date_str}-reel"),
        "slot": str(reel_cfg.get("slot") or "19:00"),
        "publish_at": str(reel_cfg.get("slot") or "19:00"),
        "category": "marathi_cinema_reel" if cinema_mode else "marathi_reel",
        "topic": f"{reel_cfg['concept']} ({voice_name} VO)",
        "voice": str(reel_cfg.get("voice") or "patil"),
        "voice_name": voice_name,
        "voice_id": voice_id,
        "type": "reel",
        "networks": ["instagram", "facebook"],
        "media": [raw_github_url(f"posts/culturegatha/{date_str}/reel.mp4")],
        "cover": raw_github_url(f"posts/culturegatha/{date_str}/reel_cover.png"),
        "cover_offset_ms": 1000,
        "share_to_feed": True,
        "caption": clean_caption(str(reel_cfg["caption"])),
        "ai_generated": True if cinema_mode else False,
        "status": reel_status,
    }
    story_item: dict[str, Any] = {
        "id": "story",
        "calendar_id": str(story_cfg.get("id") or f"CG-{date_str}-story"),
        "slot": str(story_cfg.get("slot") or "20:30"),
        "publish_at": str(story_cfg.get("slot") or "20:30"),
        "category": "reel_promo_story",
        "topic": f"NEW REEL — {reel_cfg['hook_hero']}",
        "type": "story",
        "networks": ["instagram", "facebook"],
        "media": [raw_github_url(f"posts/culturegatha/{date_str}/story.png")],
        "caption": "",
        "ai_generated": False,
        "status": story_status,
    }
    if hold_note:
        reel_item["hold_reason"] = hold_note
        story_item["hold_reason"] = hold_note

    items = [
        {
            "id": "p1",
            "calendar_id": str(static_cfg.get("id") or f"CG-{date_str}-static"),
            "slot": str(static_cfg.get("slot") or "09:00"),
            "publish_at": str(static_cfg.get("slot") or "09:00"),
            "category": "static_post",
            "topic": str(static_cfg["concept"]),
            "type": "image",
            "networks": ["instagram", "facebook"],
            "media": [raw_github_url(f"posts/culturegatha/{date_str}/p1.png")],
            "caption": clean_caption(str(static_cfg["caption"])),
            "ai_generated": False,
            "status": "planned",
        },
        {
            "id": "carousel",
            "calendar_id": str(car_cfg.get("id") or f"CG-{date_str}-carousel"),
            "slot": str(car_cfg.get("slot") or "13:00"),
            "publish_at": str(car_cfg.get("slot") or "13:00"),
            "category": "carousel_5_slide",
            "topic": str(car_cfg["concept"]),
            "type": "carousel",
            "networks": ["instagram", "facebook"],
            "media": [raw_github_url(f"posts/culturegatha/{date_str}/carousel/slide_{i}.png") for i in range(1, 6)],
            "caption": clean_caption(str(car_cfg["caption"])),
            "ai_generated": False,
            "status": "planned",
        },
        reel_item,
        story_item,
    ]

    final_items = []
    for it in items:
        prev = already_pub.get(it["id"])
        if prev:
            final_items.append(prev)
        else:
            final_items.append(it)

    pub_doc = {
        "date": date_str,
        "timezone": "Asia/Kolkata",
        "rule": (
            "Publisher checks dynamically against IST slot times (09:00 Static, 13:00 Carousel, "
            "19:00 Reel, 20:30 Story) and posts every item whose status is 'planned' to Instagram + Facebook. 'hold' = do not post."
        ),
        "page_lock": {
            "instagram_user_id": LOCKED_IG_USER_ID,
            "instagram_username": LOCKED_IG_USERNAME,
            "composio_account": LOCKED_IG_COMPOSIO_ACCOUNT,
            "facebook_page_id": LOCKED_FB_PAGE_ID,
            "facebook_page_name": LOCKED_FB_PAGE_NAME,
            "fb_composio_account": LOCKED_FB_COMPOSIO_ACCOUNT,
        },
        "items": final_items,
    }
    pub_file.write_text(json.dumps(pub_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # --- 7. Write POST_GUIDE.md ---
    p1_im = Image.open(p1_out)
    st_im = Image.open(story_out)
    guide = f"""# Culture Gatha Daily Kit — {date_str} ({entry.get('weekday', '')})

Locked exclusively to Instagram **`@culturegatha`** (`ig_user_id: {LOCKED_IG_USER_ID}`) + Facebook **`{LOCKED_FB_PAGE_NAME}`** (`fb_page_id: {LOCKED_FB_PAGE_ID}`) · **Master Style:** Royal Heritage v2 (Velvet Maroon + Glowing Medallion + Embossed Metallic Gold `Mukta-ExtraBold` + Painted Heritage Art + Fort CTA End Card) + PiP Frosted-Pill Gold Reel Subtitles{' + Jan 1+ 18-20 Shot Cinema Standard (Approval-Gated)' if cinema_mode else ''}.

| Time (IST) | Slot | Format | Status | Topic |
|---|---|---|---|---|
| 09:00 | `p1` | Static (`{p1_im.width}x{p1_im.height}`) | `{final_items[0]['status']}` | {static_cfg['concept']} |
| 13:00 | `carousel` | 5-Slide Carousel (`1080x1350`) | `{final_items[1]['status']}` | {car_cfg['concept']} |
| 19:00 | `reel` | Marathi Reel (`{reel_dur:.1f}s`, `{reel_mb:.1f} MB`, VO: **{voice_name}**) | `{final_items[2]['status']}` | {reel_cfg['concept']} |
| 20:30 | `story` | Reel Promo Story (`{st_im.width}x{st_im.height}`) | `{final_items[3]['status']}` | {story_cfg['hero_title']} — {story_cfg['subline']} |

## Voiceover Script ({voice_name} · `{voice_id}` · `eleven_v4` · `mr`)
> {reel_cfg['vo_script']}

**Tagline:** संस्कृतीचा अभिमान, परंपरेचा सन्मान !
"""
    (out_dir / "POST_GUIDE.md").write_text(guide, encoding="utf-8")

    print(
        f"CALENDAR_KIT_READY date={date_str} voice={voice_name} cinema_mode={cinema_mode} "
        f"reel_status={final_items[2]['status']} reel={reel_dur:.2f}s/{reel_mb:.2f}MB slides=5 pub={pub_file}",
        flush=True,
    )
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Build complete 4-slot @culturegatha daily kit from content_calendar.json.")
    parser.add_argument("--date", help="Target date YYYY-MM-DD (default: tomorrow IST)")
    parser.add_argument("--no-ai-video", action="store_true", help="Skip remote AI I2V (pre-2027-01-01 dates only; forbidden for 2027-01-01+ Reels)")
    parser.add_argument("--force-rebuild", action="store_true", help="Re-render existing assets and reel")
    parser.add_argument("--force-vo", action="store_true", help="Regenerate ElevenLabs VO even if cached")
    parser.add_argument("--preserve-existing-graphics", action="store_true", help="Keep already-rendered p1/carousel/cover/story PNGs")
    parser.add_argument("--approve-cinema-reel", action="store_true", help="Mark verified 2027-01-01+ cinema Reel & promo Story as 'planned' after preview approval")
    args = parser.parse_args()

    target_date = args.date or (dt.datetime.now(IST).date() + dt.timedelta(days=1)).isoformat()
    build_calendar_day(
        target_date,
        animate_ai=not args.no_ai_video,
        force_rebuild=args.force_rebuild,
        force_vo=args.force_vo,
        preserve_existing_static_carousel=args.preserve_existing_graphics,
        approve_cinema_reel=args.approve_cinema_reel,
    )


if __name__ == "__main__":
    main()
