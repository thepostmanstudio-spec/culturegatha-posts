# Culture Gatha (`@culturegatha`) — Automated Instagram Pipeline

> **संस्कृतीचा अभिमान, परंपरेचा सन्मान !**

This repository is strictly locked to **`@culturegatha`** (Instagram only) with its own brand config, assets, output paths, publish lock, and `[CULTUREGATHA]` Telegram alert prefix. It never targets `@theimpactstory` or any Facebook Page.

## Strict Isolation & Publish Lock
- **Locked Instagram Account:** `@culturegatha` (`ig_user_id: 41012951211653476`)
- **Composio Account Secret:** `COMPOSIO_IG_ACCOUNT_ID_CULTUREGATHA` (default `instagram_honey-wince`)
- **Facebook Publishing:** Disabled (`facebook_enabled: false`)
- **Telegram Prefix:** Every outbound Telegram alert, preview caption, status reply, and reminder is automatically prefixed with `[CULTUREGATHA]`.
- **Fail-Closed Guards:** `automation/config.py`, `automation/publish.py`, `automation/router.py`, `automation/telegram_ingest.py`, and `automation/telegram_alerts.py` reject any attempt to target `@theimpactstory` or any non-`@culturegatha` account.

## Daily 4-Slot Master Schedule (IST)
- **09:00 IST (`p1`)** — Static Feed Post (`1080×1350`, Top-Center logo + LOOK 3 WORD JUMP)
- **13:00 IST (`carousel`)** — 5-Slide Carousel (`1080×1350`, Cover + 3 Frosted Story Slides + Bold Heritage Gold CTA)
- **19:00 IST (`reel`)** — Marathi Voiceover Reel (`1080×1920`, **Patil** primary `a5gXotWlqK9kvnjESTr2` / **Rahul Patil** select commemorative reels `jNh7ZaswMsnIxNBrjgva`, `eleven_v4` `mr` + PiP Frosted-Pill Gold word-synced subtitles)
- **20:30 IST (`story`)** — Reel Promo Story (`1080×1920`, `नवीन रील आत्ताच पाहा · @culturegatha`)

## Repository Layout
- `brands/january_2027_topics.json` — Immutable January 2027 topic list (93 items across Jan 1–31)
- `brands/content_calendar.json` — Enhanced 33-day master production calendar (`2026-12-30` to `2027-01-31`) with scripts, hooks, 5-slide carousels, captions, and voice assignments
- `brands/culturegatha.json` — Brand kit, colors, typography, Marathi editorial rules, voice pool, and strict publish config
- `automation/build_calendar_day.py` — Unified 4-slot daily kit builder driven by `brands/content_calendar.json`
- `assets/culturegatha/` — Dedicated Culture Gatha logos & badges (`culturegatha_logo.png`, `culturegatha_badge.png`, `culturegatha_horizontal_light.png`, `culturegatha_horizontal_dark.png`)
- `assets/audio/` — Heritage tanpura ambient BGM & transition SFX
- `posts/culturegatha/` — Daily posting kits (`<YYYY-MM-DD>/`) and manual/AI Router outputs (`manual/<timestamp>/`, `manual/state.json`)
- `media/culturegatha/` — Generated voiceovers, heritage frames, and reusable archive (`_reusable/`)
- `.github/workflows/`:
  - `daily_build.yml` — Builds tomorrow's `@culturegatha` 4-slot daily kit
  - `daily_reminder.yml` — 08:30 IST `[CULTUREGATHA]` schedule & missing-assets reminder
  - `hourly_publish.yml` — Publishes due `@culturegatha` slots to Instagram via Composio
  - `hold_item.yml` — Holds/skips scheduled slots in `posts/culturegatha/<date>/publish.json`
  - `telegram_repost.yml` — Media Network Bot + Gemini AI Router strictly for `@culturegatha`

## Required GitHub Secrets (for redundant GitHub Actions execution)
Configure these in **Settings → Secrets and variables → Actions** for `thepostmanstudio-spec/culturegatha-posts`:
- `COMPOSIO_CONSUMER_KEY`
- `COMPOSIO_IG_ACCOUNT_ID_CULTUREGATHA` (`instagram_honey-wince`)
- `ELEVENLABS_SK_KEY` *(or `ELEVENLABS_API_KEY` starting with `sk_` for Patil & Rahul Patil `eleven_v4` `mr` VOs)*
- `HF_TOKEN` *(optional — free Hugging Face ZeroGPU I2V; smooth 30fps Ken Burns fallback if omitted)*
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` *(for Telegram alerts & reminders)*
- `GEMINI_API_KEY` *(needed for ad-hoc post-January dates beyond `content_calendar.json`)*

