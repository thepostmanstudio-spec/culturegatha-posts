# Culture Gatha (`@culturegatha`) — Automated Instagram Pipeline

> **संस्कृतीचा अभिमान, परंपरेचा सन्मान !**

This repository is strictly locked to **`@culturegatha`** (Instagram only) with its own brand config, assets, output paths, publish lock, and `[CULTUREGATHA]` Telegram alert prefix. It never targets `@theimpactstory` or any Facebook Page.

## Strict Isolation & Publish Lock
- **Locked Instagram Account:** `@culturegatha` (`ig_user_id: 41012951211653476`)
- **Composio Account Secret:** `COMPOSIO_IG_ACCOUNT_ID_CULTUREGATHA` (default `instagram_honey-wince`)
- **Facebook Publishing:** Disabled (`facebook_enabled: false`)
- **Telegram Prefix:** Every outbound Telegram alert, preview caption, status reply, and reminder is automatically prefixed with `[CULTUREGATHA]`.
- **Fail-Closed Guards:** `automation/config.py`, `automation/publish.py`, `automation/router.py`, `automation/telegram_ingest.py`, and `automation/telegram_alerts.py` reject any attempt to target `@theimpactstory` or any non-`@culturegatha` account.

## Repository Layout
- `brands/culturegatha.json` — Brand kit, colors, typography, Marathi editorial rules, launch queue, and strict publish config
- `assets/culturegatha/` — Dedicated Culture Gatha logos & badges (`culturegatha_logo.png`, `culturegatha_badge.png`, `culturegatha_horizontal_light.png`, `culturegatha_horizontal_dark.png`)
- `assets/audio/` — Heritage tanpura ambient BGM & transition SFX
- `posts/culturegatha/` — Daily posting kits (`<YYYY-MM-DD>/`) and manual/AI Router outputs (`manual/<timestamp>/`, `manual/state.json`)
- `media/culturegatha/` — Generated voiceovers and intermediate media
- `.github/workflows/`:
  - `daily_build.yml` — Builds tomorrow's `@culturegatha` daily kit
  - `daily_reminder.yml` — 08:30 IST `[CULTUREGATHA]` schedule & missing-assets reminder
  - `hourly_publish.yml` — Publishes due `@culturegatha` slots to Instagram via Composio
  - `hold_item.yml` — Holds/skips scheduled slots in `posts/culturegatha/<date>/publish.json`
  - `telegram_repost.yml` — Media Network Bot + Gemini AI Router strictly for `@culturegatha`

## Required GitHub Secrets
Configure these in **Settings → Secrets and variables → Actions** for `thepostmanstudio-spec/culturegatha-posts`:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `GEMINI_API_KEY`
- `COMPOSIO_CONSUMER_KEY`
- `COMPOSIO_IG_ACCOUNT_ID_CULTUREGATHA` (`instagram_honey-wince`)
- `ELEVENLABS_API_KEY` *(optional — free gTTS fallback if omitted)*
- `PEXELS_API_KEY` *(optional — Wikimedia Commons fallback if omitted)*
