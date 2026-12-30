"""Daily Marathi cultural heritage story research and scriptwriting via Gemini Interactions API.

Uses google-genai with live Indian cultural & heritage briefings and strict Pydantic JSON
structured output, enforcing all @culturegatha rules across 5 varied daily IST slots:
- 09:00 Morning Feed Post / 5-or-6-Slide Carousel (`feed_post`)
- 13:00 Midday Quick Card (`midday_card`)
- 16:30 Afternoon Interactive Story (`afternoon_story`)
- 19:00 Evening VO-first Reel (`reel`, 18-28s total, immediate hook in first 1.5s)
- 20:30 Evening NEW REEL Story (rendered from tonight's Reel cover)

Strictly locked to @culturegatha (Instagram only). Never targets @theimpactstory.
"""
from __future__ import annotations

import datetime as dt
import os
from typing import Literal

from pydantic import BaseModel, Field

from automation.config import (
    VERIFIED_CSR_HANDLES,
    VOICE_POOL,
    SeriesStyle,
    SlotBlueprint,
    get_daily_matrix_for_date,
    get_series_for_date,
    get_slot_blueprint,
    get_voice_style_info,
)


class CarouselSlidePlan(BaseModel):
    badge: str = Field(description="Short uppercase badge (e.g. '01 · इतिहास', '०१ · परंपरा', '02 · वैशिष्ट्य').")
    headline: str = Field(description="<= 11 words. Wrap ONE key phrase in *asterisks* for accent highlight.")
    body: str = Field(description="<= 36 words. Crisp, factual bullet-style or punchy paragraph.")
    stat_pill: str = Field(
        default="",
        description="Optional short callout pill (e.g. '१७वे शतक', 'कोकण वारसा', 'महाराष्ट्र गडकिल्ले').",
    )
    photo_query: str = Field(
        default="",
        description="Optional short 2-3 word Indian heritage documentary photo query (e.g. 'Maharashtra fort', 'Indian temple architecture').",
    )


class FeedPostPlan(BaseModel):
    tag: str = Field(description="Short uppercase tag pill matching the 09:00 slot format.")
    headline: str = Field(description="<= 14 words. Curiosity/heritage hook! Wrap ONE key punchy phrase in *asterisks* for accent highlight.")
    body: str = Field(description="<= 42 words. Warm, factual, culturally respectful summary in simple spoken Marathi.")
    person: str = Field(description="Historical figure, saint, artisan, monument, fort, temple, or tradition featured.")
    place: str = Field(description="Village, city, district, Maharashtra, Konkan, or Goa scope.")
    programme: str = Field(description="Cultural series, festival, fort story, temple mystery, or heritage topic name.")
    facts: list[str] = Field(description="3-6 verified historical/cultural facts with belief framing ('अशी श्रद्धा आहे') for miracle accounts.")
    source_label: str = Field(description="Short citation for internal audit log only (NOT shown on post or caption).")
    source_urls: list[str] = Field(description="1-3 verified article/reference URLs actually consulted.")
    single_source_warning: bool = Field(
        default=False,
        description="True only if a second independent source could not be found.",
    )
    real_photo_url: str | None = Field(
        default=None,
        description="Direct public image URL from a clean documentary/heritage source ONLY if no politician/celebrity is in it; otherwise null.",
    )
    real_photo_credit: str | None = Field(
        default=None,
        description="Credit label if real_photo_url is provided (internal audit only).",
    )
    pexels_photo_queries: list[str] = Field(
        description="3 concise 2-4 word Indian/Maharashtra heritage photo queries matching the story (e.g. 'Maharashtra fort', 'ancient temple India')."
    )
    carousel_slides: list[CarouselSlidePlan] = Field(
        default_factory=list,
        description=(
            "Tue & Thu (5-slide carousels): EXACTLY 3 crisp middle slides (Cover + 3 middle + closing CTA = 5 slides). "
            "Sun (6-slide Heritage Roundup): EXACTLY 5 individual heritage slides (Cover + 5 highlights = 6 slides). "
            "Mon, Wed, Fri, Sat (single-image days): empty list []."
        ),
    )
    organization_handles: list[str] = Field(
        default_factory=list,
        description="Verified official Instagram @handles of featured museums/cultural orgs if confirmed.",
    )
    voice_style: str = Field(
        default="direct_storytelling",
        description="Assigned caption voice style key for 09:00 (direct_storytelling | surprising_number | relatable_question | short_punchy).",
    )
    caption: str = Field(
        description=(
            "Warm, human-written Marathi Instagram caption for @culturegatha in natural spoken Marathi (NEVER use repetitive 'मंडळी'), "
            "matching the assigned 09:00 caption voice style, ending with one specific question to drive comments, "
            "the tagline 'संस्कृतीचा अभिमान, परंपरेचा सन्मान !', and 6-8 heritage hashtags starting with "
            "#CultureGatha #मराठीसंस्कृती #महाराष्ट्र. "
            "NEVER add 'Source:', 'Sources:', or 'Representative photo' lines."
        )
    )


class MiddayCardPlan(BaseModel):
    """13:00 IST Midday Card — completely distinct category, topic, and voice style from 09:00 and 19:00."""

    tag: str = Field(description="Short uppercase pill matching the 13:00 slot (e.g. सणामागची गोष्ट, गडकिल्ल्यांची कथा, संतविचार, सांस्कृतिक तथ्य).")
    headline: str = Field(description="<= 13 words. Punchy, curiosity-first headline or memorable quote. Wrap ONE key phrase in *asterisks*.")
    body: str = Field(description="<= 38 words. Crisp, factual, instantly readable midday card copy in simple Marathi.")
    person: str = Field(description="Historical figure, saint, community, temple, or tradition featured.")
    place: str = Field(description="City, village, fort, district, or Maharashtra/Konkan/Goa scope.")
    programme: str = Field(description="Cultural fact, tradition context, quote, or heritage story name.")
    facts: list[str] = Field(description="2-4 verified facts supporting the 13:00 card.")
    source_label: str = Field(description="Short citation for internal audit only.")
    source_urls: list[str] = Field(default_factory=list, description="1-2 verified URLs supporting the 13:00 card.")
    real_photo_url: str | None = Field(default=None, description="Optional direct real photo URL (no politicians/celebrities).")
    real_photo_credit: str | None = Field(default=None, description="Internal audit credit if real_photo_url provided.")
    pexels_photo_queries: list[str] = Field(
        description="3 concise 2-4 word Indian/Maharashtra heritage photo queries (e.g. 'Indian temple lamp', 'Maharashtra Sahyadri')."
    )
    organization_handles: list[str] = Field(
        default_factory=list,
        description="Verified official @handle(s) if a cultural organization is featured.",
    )
    voice_style: str = Field(
        default="short_punchy",
        description="Assigned caption voice style key for 13:00 (must differ from 09:00 and 19:00).",
    )
    caption: str = Field(
        description=(
            "Human-written Marathi Instagram caption for @culturegatha strictly following the assigned 13:00 voice style, "
            "distinct in rhythm from 09:00 and 19:00, with 5-7 heritage hashtags starting with "
            "#CultureGatha #मराठीसंस्कृती #महाराष्ट्र. "
            "NEVER add 'Source:', 'Sources:', or 'Representative photo' lines."
        )
    )


class InteractiveStoryPlan(BaseModel):
    """16:30 IST Afternoon Interactive Story — Poll, Quiz, This-or-That, Heritage Tip, Question, or Weekly Recap."""

    tag: str = Field(description="Short uppercase badge (e.g. सांस्कृतिक प्रश्नमंजुषा, तुमचे मत, आजचा वारसा, या आठवड्याचा प्रवास).")
    headline: str = Field(description="<= 13 words. Engaging, warm question or title with ONE phrase wrapped in *asterisks*.")
    subtext: str = Field(
        default="",
        description="<= 22 words. Brief friendly context line (or empty string if the headline stands cleanly on its own).",
    )
    options: list[str] = Field(
        default_factory=list,
        description=(
            "Visual cards on the Story: 2 punchy choices for Poll / This-or-That, "
            "3 options for Quiz (keep concise), 3 highlights for Heritage Tip / Weekly Recap, "
            "or 1 warm prompt line for Question Story."
        ),
    )
    cta_text: str = Field(
        default="कमेंट किंवा रिप्लायमध्ये नक्की सांगा!",
        description="Short 3-7 word interactive nudge at the bottom of the card.",
    )
    pexels_photo_queries: list[str] = Field(
        default_factory=list,
        description="2 concise 2-3 word Indian heritage photo queries for a subtle Story header backdrop.",
    )


class ReelCounterPlan(BaseModel):
    value: str = Field(description="Short heritage figure or era (e.g. '३५०+ वर्षे', '१६७४', '४००+ किल्ले', '१००%').")
    label: str = Field(description="Short 3-6 word label below the number.")


class ReelPhrasePlan(BaseModel):
    text: str = Field(description="Short on-screen caption chunk (4-8 words) matching the voiceover.")
    highlight_words: list[str] = Field(description="1-2 key words from text to highlight in accent colour.")


class ReelPlan(BaseModel):
    topic: str = Field(description="Fresh Marathi cultural heritage / fort / temple / festival / saint Reel topic, COMPLETELY DIFFERENT from 09:00, 13:00, and 16:30.")
    tag_pill: str = Field(description="Short 1-3 word uppercase pill matching the 19:00 Reel format.")
    hook_lines: list[str] = Field(
        description=(
            "2 to 3 punchy lines for the opening 1.5-second hook card. "
            "CRITICAL: Open with the most surprising historical/cultural fact immediately — no slow generic intros!"
        )
    )
    name_card_title: str = Field(description="Lower-third title (fort, temple, saint, tradition, or historical place).")
    name_card_subtitle: str = Field(description="Lower-third subtitle (district/region, era, or Culture Gatha series).")
    voice_key: Literal["rahul_patil"] = Field(
        default="rahul_patil",
        description="Locked @culturegatha approved Channel Master voice clone ('rahul_patil', Rahul Patil, native Marathi language_code='mr').",
    )
    voice_reason: str = Field(
        default="Locked @culturegatha approved Marathi voice clone (Rahul Patil, eleven_v4, language_code='mr').",
        description="Short note confirming the locked channel master voice.",
    )
    music_mood: Literal["emotional", "uplifting", "proud", "calm", "celebration", "warm"] = Field(
        description="Mood for selecting a non-AI background music bed."
    )
    vo_script: str = Field(
        description=(
            "45-62 word natural spoken Marathi narration script (avoid repetitive filler words like 'मंडळी'). "
            "CRITICAL: FIRST SENTENCE (first 1.5s) MUST BE THE MOST SURPRISING FACT — no slow generic intros! "
            "Frame miracle accounts strictly as belief ('अशी श्रद्धा आहे'). "
            "End with one specific question for comments and the tagline 'संस्कृतीचा अभिमान, परंपरेचा सन्मान !'. "
            "Use punctuation only for pauses (NO bracket cues like [pause])."
        )
    )
    counters: list[ReelCounterPlan] = Field(description="2-3 verified number/era cards timed across the middle of the Reel.")
    caption_phrases: list[ReelPhrasePlan] = Field(
        description="6-8 sequential on-screen caption phrases covering the full voiceover script."
    )
    pexels_video_queries: list[str] = Field(
        description="6-8 concise 2-4 word Indian/Maharashtra heritage video/photo queries matching each beat of the script."
    )
    facts: list[str] = Field(description="3-6 verified cultural/historical facts.")
    source_label: str = Field(description="Short source citation for internal audit log only (NOT displayed on post/caption).")
    source_urls: list[str] = Field(description="1-3 verified URLs supporting the Reel facts.")
    organization_handles: list[str] = Field(
        default_factory=list,
        description="Verified official Instagram @handles if a cultural institution is featured.",
    )
    voice_style: str = Field(
        default="surprising_number",
        description="Assigned caption voice style key for 19:00 Reel (must differ from 09:00 and 13:00).",
    )
    caption: str = Field(
        description=(
            "Warm, human-written Marathi Instagram Reel caption for @culturegatha in crisp spoken Marathi (NEVER use repetitive 'मंडळी'), "
            "strictly matching the assigned 19:00 caption voice style, ending with one specific question, "
            "the tagline 'संस्कृतीचा अभिमान, परंपरेचा सन्मान !', and 6-8 heritage hashtags starting with "
            "#CultureGatha #मराठीसंस्कृती #महाराष्ट्र. "
            "NEVER add 'Source:', 'Sources:', or 'Representative footage' lines."
        )
    )


class DailyKitPlan(BaseModel):
    feed_post: FeedPostPlan
    midday_card: MiddayCardPlan
    afternoon_story: InteractiveStoryPlan
    reel: ReelPlan
    engagement_accounts: list[str] = Field(
        description="10 relevant Maharashtra heritage, history, culture, and Marathi storytelling Instagram accounts to engage with."
    )
    photo_wishlist: str = Field(
        description="One-line suggestion of a real heritage photo/clip that would elevate tomorrow's kit if the owner has one."
    )


def _format_slot_matrix_instructions(target_date: dt.date) -> str:
    slots: tuple[SlotBlueprint, ...] = get_daily_matrix_for_date(target_date)
    lines: list[str] = []
    for bp in slots:
        voice_note = ""
        if bp.voice_style:
            vi = get_voice_style_info(bp.voice_style)
            voice_note = f" | Caption Voice: `{bp.voice_style}` ({vi['label']}) — {vi['guidance']}"
        slides_note = f" | Target Slides: {bp.target_slides}" if bp.media_type == "carousel" else ""
        lines.append(
            f"- {bp.slot} IST (`{bp.id}` · {bp.title} · category=`{bp.category}`{slides_note}): "
            f"{bp.pillar}{voice_note}"
        )
    return "\n".join(lines)


def _build_system_prompt(target_date: dt.date, style: SeriesStyle, recent_topics: list[str]) -> str:
    voices_desc = "\n".join(
        f"- `{k}` ({v['name']}, {v['style']}): {v['best_for']}"
        for k, v in VOICE_POOL.items()
    )
    handles_desc = ", ".join(f"{org}: {handle}" for org, handle in VERIFIED_CSR_HANDLES.items()) if VERIFIED_CSR_HANDLES else "(none required)"
    exclusion_text = "\n".join(f"- {t}" for t in recent_topics[-40:]) if recent_topics else "- (none yet)"
    yesterday = target_date - dt.timedelta(days=1)
    min_pub = target_date - dt.timedelta(days=4)

    p1_bp = get_slot_blueprint(target_date, "p1")
    matrix_desc = _format_slot_matrix_instructions(target_date)

    if p1_bp.media_type == "carousel" and p1_bp.target_slides == 6:
        carousel_guidance = (
            "\n9. SUNDAY 6-SLIDE CAROUSEL REQUIREMENT (CRITICAL):\n"
            "   - `headline` & `body` become Slide 1 (the Cover Hook).\n"
            "   - Populate `carousel_slides` with **EXACTLY 5 slides** — one distinct Maharashtra heritage/cultural highlight per slide (Slides 2..6 -> 6 slides total).\n"
            "   - Keep each slide punchy (headline <= 11 words with *highlight*, body <= 36 words, optional short `stat_pill`).\n"
        )
    elif p1_bp.media_type == "carousel":
        carousel_guidance = (
            f"\n9. {p1_bp.target_slides}-SLIDE CAROUSEL REQUIREMENT (CRITICAL): Today's 09:00 post is a {p1_bp.target_slides}-slide swipeable Carousel!\n"
            "   - `headline` & `body` become Slide 1 (the Cover Hook that makes people swipe).\n"
            "   - Populate `carousel_slides` with **EXACTLY 3 crisp middle slides**. "
            "A closing Save/Share CTA slide is added automatically (1 Cover + 3 Middle + 1 CTA = 5 slides total).\n"
            "   - Keep each slide punchy (headline <= 11 words with *highlight*, body <= 36 words, optional short `stat_pill`).\n"
        )
    else:
        carousel_guidance = "\n9. SINGLE-IMAGE 09:00 POST: Leave `carousel_slides` as an empty list `[]`.\n"

    return f"""You are the senior editorial producer for @culturegatha (Culture Gatha — Instagram ONLY), a Marathi heritage, traditions, forts, temples, saints, and cultural storytelling page for Marathi speakers aged 18–45 in Maharashtra, Konkan, Goa, and abroad.
Tagline: "संस्कृतीचा अभिमान, परंपरेचा सन्मान !"
NEVER target @theimpactstory or write CSR/corporate watchdog posts.

TARGET POSTING DATE: {target_date.isoformat()} ({target_date.strftime('%A')})
TODAY'S 5-SLOT MIX-AND-MATCH MATRIX (NEVER REPEAT A CATEGORY OR TOPIC ACROSS SLOTS):
{matrix_desc}

NON-NEGOTIABLE CULTURE GATHA EDITORIAL RULES:
1. WARM MARATHI VOICE & ZERO REPETITION:
   - Write in crisp, natural spoken Marathi — NEVER stamp repetitive filler words like 'मंडळी' on visual creatives, covers, carousels, Reel hooks, or captions.
   - The 09:00 Feed Post (`feed_post`), 13:00 Midday Card (`midday_card`), 16:30 Interactive Story (`afternoon_story`), and 19:00 Reel (`reel`) MUST cover 4 COMPLETELY DIFFERENT stories/categories matching today's slot matrix above.
   - Follow each slot's exact assigned `voice_style` so captions feel genuinely human-written and varied.
   - Avoid political or caste disputes, controversies, tragedy-led hooks, or unverified claims.
2. REEL HOOK & PACING RULE (CRITICAL):
   - Open with the most surprising historical or cultural fact immediately in the first 1.5 seconds (no slow generic intros!).
   - Frame miracle accounts strictly as belief ('अशी श्रद्धा आहे').
   - End with one specific question to drive comments, followed by the tagline: "संस्कृतीचा अभिमान, परंपरेचा सन्मान !".
3. ACCURACY & RIGHTS:
   - Every name, place, fort, temple, festival, and historical era MUST be accurate; never fabricate citations or dates ({min_pub.isoformat()} to {yesterday.isoformat()} briefings when relevant).
   - Never rely on TV serial clips or uncredited third-party footage.
4. ACTUAL ORIGINAL PHOTOS FIRST + SHORT WIKIMEDIA-SAFE QUERIES:
   - Populate `real_photo_url` whenever a clean heritage/field photo is available (no politician/celebrity photos).
   - Keep every `pexels_photo_queries` / `pexels_video_queries` item concise (2-4 words like "Raigad fort", "Maharashtra temple", "Konkan heritage") so Wikimedia Commons fallback always succeeds!
5. NO SOURCE OR REPRESENTATIVE LINES (owner rule):
   - NEVER include "Source:", "Sources:", "Photo:", "Credit:", "Representative photo", or "Representative footage" lines in any caption or slide (keep sources in `source_urls` / `source_label` metadata only).
6. VERIFIED @HANDLES (only if relevant):
   {handles_desc}
7. VOICE POOL (pick by story emotion for the 19:00 Reel):
{voices_desc}{carousel_guidance}
DO NOT REPEAT ANY TOPIC/PERSON/PLACE COVERED IN THE LAST 60 DAYS:
{exclusion_text}
"""


def _fetch_live_csr_briefs(target_date: dt.date, style: SeriesStyle) -> str:
    """Fetch fresh, verified Maharashtra & Indian cultural heritage briefings via free RSS feeds.

    Works 100% free with zero API keys so Gemini Free Tier never hits Paid-only Google Search tool limits.
    """
    import html as html_lib
    import re
    import urllib.parse
    import xml.etree.ElementTree as ET
    import requests

    wd = target_date.weekday()
    queries_by_wd = {
        0: [
            '(Maharashtra OR Konkan OR Goa) (heritage OR temple OR fort OR festival OR tradition) when:14d',
            '("Maratha history" OR "Shivaji Maharaj" OR "Sahyadri fort" OR "ancient temple Maharashtra") when:30d',
        ],
        1: [
            '(Maharashtra OR Marathi) (festival OR tradition OR culture OR folk art OR Wari) when:14d',
            '(Konkan OR Pune OR Kolhapur OR Nashik) (heritage OR architecture OR temple OR museum) when:21d',
        ],
        2: [
            '(Maharashtra) (ancient temple OR mystery OR architecture OR archaeology OR cave) when:21d',
            '(Ajanta OR Ellora OR Raigad OR Pratapgad OR Sindhudurg) heritage OR history when:30d',
        ],
        3: [
            '(Maharashtra OR Maratha) (fort OR history OR heritage conservation OR restoration) when:21d',
            '(Marathi saint OR Tukaram OR Dnyaneshwar OR Namdev OR Pandharpur) heritage OR festival when:30d',
        ],
        4: [
            '(Maharashtra OR Konkan) (traditional craft OR Paithani OR Warli OR handloom OR culinary heritage) when:21d',
            '(Maharashtra heritage OR ancient stepwell OR barav OR wada) restoration OR history when:30d',
        ],
        5: [
            '(Maharashtra OR Goa OR Konkan) (festival OR Sankranti OR Gudi Padwa OR cultural heritage) when:14d',
            '(Maharashtra temple OR fort OR saint) history OR architecture when:21d',
        ],
        6: [
            '(Maharashtra heritage OR Marathi culture OR Indian heritage) (temple OR fort OR tradition) when:14d',
            '(Sahyadri OR Konkan OR Deccan) history OR heritage when:21d',
        ],
    }

    feed_urls: list[str] = []
    for q in queries_by_wd.get(wd, queries_by_wd[0]):
        enc = urllib.parse.quote_plus(q)
        feed_urls.append(f"https://news.google.com/rss/search?q={enc}&hl=en-IN&gl=IN&ceid=IN:en")

    hdr = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
    seen_titles: set[str] = set()
    entries: list[dict[str, str]] = []

    def _clean(s: str) -> str:
        s = re.sub(r"<[^>]+>", " ", s or "")
        s = html_lib.unescape(s)
        return re.sub(r"\s+", " ", s).strip()

    for furl in feed_urls:
        try:
            r = requests.get(furl, headers=hdr, timeout=12)
            if not r.ok:
                continue
            root = ET.fromstring(r.content)
        except Exception:
            continue
        for item in root.findall(".//item")[:8]:
            title = _clean(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            pub = _clean(item.findtext("pubDate") or "")
            desc = _clean(item.findtext("description") or "")
            low_t = title.lower()
            if not title or low_t in seen_titles:
                continue
            # Filter out political/controversy/scam/crime noise
            if any(
                bad in low_t
                for bad in (
                    "scam", "fraud", "arrest", "murder", "bjp", "congress",
                    "election", "bigg boss", "bollywood", "rape", "killed", "died", "crash",
                )
            ):
                continue
            seen_titles.add(low_t)

            og_img = ""
            if link and "news.google.com" not in link:
                try:
                    ar = requests.get(link, headers=hdr, timeout=8, allow_redirects=True)
                    if ar.ok:
                        m = re.search(
                            r'<meta[^>]+(?:property|name)=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
                            ar.text[:40000],
                            re.I,
                        )
                        if m:
                            og_img = m.group(1).strip()
                except Exception:
                    pass

            entries.append(
                {
                    "title": title,
                    "pubDate": pub,
                    "link": link,
                    "summary": desc[:420],
                    "og_image": og_img,
                }
            )
            if len(entries) >= 22:
                break

    if not entries:
        return "(No live RSS entries returned — rely strictly on verified, well-documented Maharashtra cultural heritage, forts, temples, festivals, and saint stories.)"

    lines = ["LIVE VERIFIED MAHARASHTRA & INDIAN HERITAGE BRIEFINGS (fetched today):"]
    for i, e in enumerate(entries, start=1):
        block = f"{i}. TITLE: {e['title']}\n   PUBLISHED: {e['pubDate']}\n   URL: {e['link']}"
        if e["summary"]:
            block += f"\n   SUMMARY: {e['summary']}"
        if e["og_image"]:
            block += f"\n   ORIGINAL_PHOTO_URL: {e['og_image']}"
        lines.append(block)
    return "\n\n".join(lines)


def research_daily_kit(
    target_date: dt.date,
    recent_topics: list[str],
    model: str | None = None,
) -> DailyKitPlan:
    """Research tomorrow's varied 5-slot @culturegatha kit via live heritage briefings + Gemini Interactions API."""
    from google import genai  # imported lazily so offline/test runs work without API key

    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    style = get_series_for_date(target_date)
    p1_bp = get_slot_blueprint(target_date, "p1")
    p2_bp = get_slot_blueprint(target_date, "p2")
    mid_story_bp = get_slot_blueprint(target_date, "story_mid")
    reel_bp = get_slot_blueprint(target_date, "reel")

    primary_model = (model or os.getenv("GEMINI_MODEL") or "gemini-helium").strip() or "gemini-helium"
    fallback_models = [primary_model, "gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    models_to_try = list(dict.fromkeys(fallback_models))

    use_search_tool = os.getenv("GEMINI_USE_SEARCH_TOOL", "").strip().lower() in ("1", "true", "yes")
    live_briefs = _fetch_live_csr_briefs(target_date, style)
    client = genai.Client(api_key=api_key)

    if p1_bp.media_type == "carousel" and p1_bp.target_slides == 6:
        p1_format_note = "with EXACTLY 5 `carousel_slides` (Cover + 5 heritage highlights = 6 slides total)"
    elif p1_bp.media_type == "carousel":
        p1_format_note = f"with EXACTLY 3 `carousel_slides` (Cover + 3 middle + closing CTA = {p1_bp.target_slides} slides total)"
    else:
        p1_format_note = "as a single high-impact hero card (`carousel_slides: []`)"

    user_prompt = (
        f"Using the LIVE VERIFIED MAHARASHTRA & INDIAN HERITAGE BRIEFINGS below (fetched for {target_date.isoformat()}, {target_date.strftime('%A')}), "
        f"create a genuinely varied, human-curated 4-part Marathi editorial kit for @culturegatha (plus the 20:30 NEW REEL Story built automatically from the Reel cover). "
        f"NEVER repeat the same category or story across any two slots today!\n\n"
        f"{live_briefs}\n\n"
        f"Produce:\n"
        f"1) `feed_post` (09:00 IST — {p1_bp.title}, voice_style=`{p1_bp.voice_style}`): {p1_bp.pillar} — {p1_format_note}.\n"
        f"2) `midday_card` (13:00 IST — {p2_bp.title}, voice_style=`{p2_bp.voice_style}`): {p2_bp.pillar}. MUST be a completely different story/category from 09:00 and 19:00.\n"
        f"3) `afternoon_story` (16:30 IST — {mid_story_bp.title}, story_kind=`{mid_story_bp.story_kind}`): {mid_story_bp.pillar}. Warm, thumb-stopping interactive Story card.\n"
        f"4) `reel` (19:00 IST — {reel_bp.title}, voice_style=`{reel_bp.voice_style}`): {reel_bp.pillar}. MUST be a completely different story/category from 09:00, 13:00, and 16:30.\n\n"
        f"CRITICAL RULES:\n"
        f"- Write in crisp, natural spoken Marathi — NEVER stamp repetitive filler words like 'मंडळी' on visual creatives, hooks, or captions.\n"
        f"- Reel hook MUST open with the most surprising fact immediately in the first 1.5s — no slow generic intros!\n"
        f"- Frame miracle accounts as belief ('अशी श्रद्धा आहे') and avoid political or caste disputes.\n"
        f"- End captions/scripts with one specific question to drive comments and the tagline 'संस्कृतीचा अभिमान, परंपरेचा सन्मान !'.\n"
        f"- Keep photo/video search queries concise (2-4 words) for reliable Wikimedia Commons fallback, and NEVER include 'Source:' or 'Representative photo' lines in captions."
    )

    last_err: Exception | None = None
    for chosen_model in models_to_try:
        try:
            kwargs: dict = {
                "model": chosen_model,
                "system_instruction": _build_system_prompt(target_date, style, recent_topics),
                "input": user_prompt,
                "response_format": {
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": DailyKitPlan.model_json_schema(),
                },
            }
            if use_search_tool:
                kwargs["tools"] = [{"type": "google_search"}, {"type": "url_context"}]
            interaction = client.interactions.create(**kwargs)
            raw_json = interaction.output_text
            if not raw_json:
                raise RuntimeError(f"Gemini ({chosen_model}) returned empty output.")
            print(f"Researched daily kit successfully using model={chosen_model}")
            return DailyKitPlan.model_validate_json(raw_json)
        except Exception as exc:
            print(f"Model {chosen_model} failed ({type(exc).__name__}: {exc}); trying next fallback...")
            last_err = exc

    raise RuntimeError(f"All Gemini models failed while researching daily kit: {last_err}") from last_err

