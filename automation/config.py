"""Brand configuration, weekday series rules, voice pool, page lock, and history helpers."""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
BRANDS_DIR = REPO_ROOT / "brands"
FONTS_DIR = REPO_ROOT / "engine" / "fonts"
LOGOS_DIR = REPO_ROOT / "assets" / "culturegatha"
POSTS_DIR = REPO_ROOT / "posts" / "culturegatha"
MEDIA_DIR = REPO_ROOT / "media" / "culturegatha"

IST = ZoneInfo("Asia/Kolkata")
HANDLE = "@culturegatha"
BRAND_KEY = "culturegatha"
BRAND_DISPLAY_NAME = "Culture Gatha"
BRAND_TAGLINE = "संस्कृतीचा अभिमान, परंपरेचा सन्मान !"
TELEGRAM_ALERT_PREFIX = "[CULTUREGATHA]"
REPO_SLUG = os.getenv("GITHUB_REPOSITORY", "thepostmanstudio-spec/culturegatha-posts")
REPO_BRANCH = os.getenv("CULTUREGATHA_BRANCH", os.getenv("IMPACTSTORY_BRANCH", "main"))

# Hard page lock: strictly @culturegatha Instagram + Culture Gatha Facebook Page ONLY
# (NEVER target @theimpactstory or The Impact Story FB Page 1537359822783407 from this project)
LOCKED_IG_USER_ID = "41012951211653476"
LOCKED_IG_USERNAME = "culturegatha"
DEFAULT_IG_COMPOSIO_ACCOUNT = "culturegatha"
DEPRECATED_IG_COMPOSIO_ACCOUNTS = frozenset({"instagram_honey-wince"})
_raw_ig_composio_account = os.getenv("COMPOSIO_IG_ACCOUNT_ID_CULTUREGATHA", "").strip()
LOCKED_IG_COMPOSIO_ACCOUNT = (
    DEFAULT_IG_COMPOSIO_ACCOUNT
    if (not _raw_ig_composio_account or _raw_ig_composio_account in DEPRECATED_IG_COMPOSIO_ACCOUNTS)
    else _raw_ig_composio_account
)
LOCKED_FB_PAGE_ID = "1532219553310911"
LOCKED_FB_PAGE_NAME = "Culture Gatha"
DEFAULT_FB_COMPOSIO_ACCOUNT = "facebook_fare-varied"
_raw_fb_composio_account = os.getenv("COMPOSIO_FB_ACCOUNT_ID_CULTUREGATHA", "").strip()
LOCKED_FB_COMPOSIO_ACCOUNT = _raw_fb_composio_account or DEFAULT_FB_COMPOSIO_ACCOUNT

# Explicit forbidden targets — raises immediately if anything attempts to target @theimpactstory
FORBIDDEN_IG_USER_IDS = frozenset({"30356690913932651"})
FORBIDDEN_IG_USERNAMES = frozenset({"theimpactstory", "impact"})
FORBIDDEN_IG_COMPOSIO_ACCOUNTS = frozenset({"instagram_furred-loined", "theimpactstory"})
FORBIDDEN_FB_PAGE_IDS = frozenset({"1537359822783407"})
FORBIDDEN_FB_COMPOSIO_ACCOUNTS = frozenset({"facebook_seege-cork", "the impact story page"})


def assert_culturegatha_target(
    *,
    ig_user_id: str | None = None,
    ig_username: str | None = None,
    ig_account: str | None = None,
    fb_page_id: str | None = None,
    fb_account: str | None = None,
    brand_name: str | None = None,
) -> None:
    """Hard safety lock: fail closed if any caller tries to target @theimpactstory or any non-@culturegatha page."""
    if ig_user_id is not None:
        uid = str(ig_user_id).strip()
        if uid in FORBIDDEN_IG_USER_IDS or (uid and uid != LOCKED_IG_USER_ID):
            raise ValueError(
                f"ACCOUNT LOCK VIOLATION: project is strictly locked to @{LOCKED_IG_USERNAME} "
                f"({LOCKED_IG_USER_ID}); refusing target ig_user_id={uid!r}."
            )
    if ig_username is not None:
        uname = str(ig_username).strip().lstrip("@").lower()
        if uname in FORBIDDEN_IG_USERNAMES or (uname and uname not in ("culturegatha", "gatha")):
            raise ValueError(
                f"ACCOUNT LOCK VIOLATION: project is strictly locked to @{LOCKED_IG_USERNAME}; "
                f"refusing target ig_username={ig_username!r}."
            )
    if ig_account is not None:
        acct = str(ig_account).strip()
        if acct in FORBIDDEN_IG_COMPOSIO_ACCOUNTS or (acct and acct != LOCKED_IG_COMPOSIO_ACCOUNT):
            raise ValueError(
                f"ACCOUNT LOCK VIOLATION: project is strictly locked to Composio account "
                f"{LOCKED_IG_COMPOSIO_ACCOUNT!r} (@{LOCKED_IG_USERNAME}); refusing {acct!r}."
            )
    if fb_page_id is not None:
        fpid = str(fb_page_id).strip()
        if fpid in FORBIDDEN_FB_PAGE_IDS or (fpid and fpid != LOCKED_FB_PAGE_ID):
            raise ValueError(
                f"ACCOUNT LOCK VIOLATION: Facebook is strictly locked to {LOCKED_FB_PAGE_NAME} "
                f"({LOCKED_FB_PAGE_ID}); refusing fb_page_id={fpid!r}."
            )
    if fb_account is not None:
        facct = str(fb_account).strip()
        if facct.lower() in FORBIDDEN_FB_COMPOSIO_ACCOUNTS:
            raise ValueError(
                f"ACCOUNT LOCK VIOLATION: refusing forbidden Facebook Composio account {facct!r} "
                f"(locked to {LOCKED_FB_COMPOSIO_ACCOUNT!r} / {LOCKED_FB_PAGE_NAME} {LOCKED_FB_PAGE_ID})."
            )
    if brand_name is not None:
        b = str(brand_name).strip().lstrip("@").lower()
        if b in FORBIDDEN_IG_USERNAMES or (b and b not in ("culturegatha", "gatha")):
            raise ValueError(
                f"ACCOUNT LOCK VIOLATION: project is strictly locked to @{LOCKED_IG_USERNAME}; "
                f"refusing brand={brand_name!r}."
            )


@dataclass(frozen=True)
class SeriesStyle:
    name: str
    tag_default: str
    pillar: str
    panel_hex: str
    pill_hex: str
    pill_text_hex: str
    headline_hex: str
    highlight_hex: str
    body_hex: str
    credit_hex: str
    logo_variant: str  # "light" | "dark" | "badge"
    post_format: str = "single"  # "single" | "carousel"


# 4 human-curated caption voice & hook styles rotated across slots so no two slots sound templated
CAPTION_VOICE_STYLES: dict[str, dict[str, str]] = {
    "direct_storytelling": {
        "label": "Direct Marathi Storytelling",
        "guidance": (
            "Write in natural, warm, crisp spoken Marathi (never stamp repetitive filler words like 'मंडळी'). "
            "Open immediately with the most surprising cultural or historical fact, share the story respectfully, and end with one specific question."
        ),
    },
    "surprising_number": {
        "label": "Surprising Fact Hook",
        "guidance": (
            "Lead line 1 with ONE striking, verifiable historical fact, ritual detail, or architectural mystery "
            "from Maharashtra, then unpack its meaning in crisp spoken Marathi."
        ),
    },
    "relatable_question": {
        "label": "Relatable Question Hook",
        "guidance": (
            "Open with a question every Marathi household recognizes about a festival, ritual, fort, or saint, "
            "explain the real story behind it, and invite comments with one specific ending question."
        ),
    },
    "short_punchy": {
        "label": "Short Crisp Punchy",
        "guidance": (
            "Tight, respectful spoken Marathi storytelling — zero slow intros, frame miracle accounts as belief "
            "('अशी श्रद्धा आहे'), and close with the Culture Gatha tagline."
        ),
    },
}


@dataclass(frozen=True)
class SlotBlueprint:
    """Blueprint for one scheduled IST slot in the Culture Gatha publishing schedule."""

    id: str  # "p1" | "p2" | "story_mid" | "reel" | "story"
    slot: str  # "09:00" | "13:00" | "16:30" | "19:00" | "20:30"
    title: str  # Human-readable slot format title
    category: str  # Unique category key per day (never repeated across slots on the same day)
    media_type: str  # "image" | "carousel" | "story" | "reel"
    tag_default: str  # Short badge/pill default
    pillar: str  # Editorial direction for this specific slot
    voice_style: str = ""  # Key in CAPTION_VOICE_STYLES (for captioned feed/reel slots)
    target_slides: int = 1  # Total slides for carousels
    story_kind: str = ""  # "poll" | "quiz" | "this_or_that" | "tip" | "question" | "recap" | "reel_promo"


# 7-day Culture Gatha brand-kit palette (Deep Maroon, Temple Brown, Night Brown, Saffron-Red, Marigold, Parchment)
SERIES_BY_WEEKDAY: dict[int, SeriesStyle] = {
    0: SeriesStyle(  # Monday — सणामागची गोष्ट
        name="सणामागची गोष्ट",
        tag_default="सणामागची गोष्ट",
        pillar="The surprising story and ritual meaning behind a Maharashtra festival in simple spoken Marathi",
        panel_hex="#692011",
        pill_hex="#EC4D25",
        pill_text_hex="#FFFFFF",
        headline_hex="#F5E4C6",
        highlight_hex="#F9D142",
        body_hex="#F5E4C6",
        credit_hex="#F9D142",
        logo_variant="light",
        post_format="single",
    ),
    1: SeriesStyle(  # Tuesday — महाराष्ट्राची गूढकथा
        name="महाराष्ट्राची गूढकथा",
        tag_default="महाराष्ट्राची गूढकथा",
        pillar="Temple, fort, and village mysteries of Maharashtra framed accurately with belief ('अशी श्रद्धा आहे')",
        panel_hex="#331108",
        pill_hex="#F9D142",
        pill_text_hex="#331108",
        headline_hex="#F5E4C6",
        highlight_hex="#F9D142",
        body_hex="#F5E4C6",
        credit_hex="#EC4D25",
        logo_variant="light",
        post_format="carousel",
    ),
    2: SeriesStyle(  # Wednesday — विसरलेला सुवर्णकाळ
        name="विसरलेला सुवर्णकाळ",
        tag_default="विसरलेला सुवर्णकाळ",
        pillar="Forgotten Maharashtra history, forts, rulers, and inspiring unsung figures in simple spoken Marathi",
        panel_hex="#893B17",
        pill_hex="#F9D142",
        pill_text_hex="#331108",
        headline_hex="#FFFFFF",
        highlight_hex="#F9D142",
        body_hex="#F5E4C6",
        credit_hex="#F5E4C6",
        logo_variant="light",
        post_format="single",
    ),
    3: SeriesStyle(  # Thursday — संतांच्या गाथा
        name="संतांच्या गाथा",
        tag_default="संतांच्या गाथा",
        pillar="Stories and timeless wisdom of Maharashtra's saints, framing miracle accounts as belief ('अशी श्रद्धा आहे')",
        panel_hex="#692011",
        pill_hex="#F9D142",
        pill_text_hex="#331108",
        headline_hex="#F5E4C6",
        highlight_hex="#F9D142",
        body_hex="#F5E4C6",
        credit_hex="#F9D142",
        logo_variant="light",
        post_format="carousel",
    ),
    4: SeriesStyle(  # Friday — सणामागची गोष्ट
        name="सणामागची गोष्ट",
        tag_default="सणामागची गोष्ट",
        pillar="Rituals, food traditions, and folk customs of Maharashtra, Konkan, and Goa",
        panel_hex="#331108",
        pill_hex="#EC4D25",
        pill_text_hex="#FFFFFF",
        headline_hex="#F5E4C6",
        highlight_hex="#F9D142",
        body_hex="#F5E4C6",
        credit_hex="#F9D142",
        logo_variant="light",
        post_format="single",
    ),
    5: SeriesStyle(  # Saturday — महाराष्ट्राची गूढकथा
        name="महाराष्ट्राची गूढकथा",
        tag_default="महाराष्ट्राची गूढकथा",
        pillar="Architectural marvels and unexplained temple or fort features across Maharashtra",
        panel_hex="#893B17",
        pill_hex="#EC4D25",
        pill_text_hex="#FFFFFF",
        headline_hex="#F5E4C6",
        highlight_hex="#F9D142",
        body_hex="#F5E4C6",
        credit_hex="#F9D142",
        logo_variant="light",
        post_format="single",
    ),
    6: SeriesStyle(  # Sunday — विसरलेला सुवर्णकाळ
        name="विसरलेला सुवर्णकाळ",
        tag_default="विसरलेला सुवर्णकाळ",
        pillar="Deep-dive Sunday heritage carousel from Maharashtra's forgotten golden chapters",
        panel_hex="#F5E4C6",
        pill_hex="#692011",
        pill_text_hex="#F5E4C6",
        headline_hex="#331108",
        highlight_hex="#EC4D25",
        body_hex="#692011",
        credit_hex="#893B17",
        logo_variant="dark",
        post_format="carousel",
    ),
}


# Per-slot mix-and-match matrix across 5 dynamic IST slots (never repeating a category on the same day)
DAILY_SLOT_MATRIX: dict[int, tuple[SlotBlueprint, ...]] = {
    0: (  # Monday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="CSR Spotlight",
            category="csr_spotlight",
            media_type="image",
            tag_default="CSR SPOTLIGHT",
            pillar="Indian corporate CSR flagship programme told through real human/beneficiary impact",
            voice_style="direct_storytelling",
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="Quick Eco Fact",
            category="eco_fact",
            media_type="image",
            tag_default="QUICK ECO FACT",
            pillar="One crisp, verified Indian green energy, water conservation, biodiversity, or climate-action fact people love sharing",
            voice_style="short_punchy",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="Poll Story",
            category="interactive_poll",
            media_type="story",
            tag_default="COMMUNITY POLL",
            pillar="Warm 2-option poll asking followers about an everyday sustainability, education, or kindness habit in India",
            story_kind="poll",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="Human Transformation Reel",
            category="human_transformation",
            media_type="reel",
            tag_default="REAL CHANGE",
            pillar="Heartwarming individual or village life-transformation story in India — lead with the person's moment, NOT a company name",
            voice_style="surprising_number",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
    1: (  # Tuesday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="5-Slide CSR Scholarships Carousel",
            category="csr_scholarships",
            media_type="carousel",
            tag_default="CSR SCHOLARSHIPS",
            pillar="5-slide save-worthy guide to active Indian corporate CSR scholarships, fellowships, or student grants people can apply for",
            voice_style="relatable_question",
            target_slides=5,
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="Grassroots Quote",
            category="grassroots_quote",
            media_type="image",
            tag_default="GRASSROOTS VOICE",
            pillar="Inspiring, authentic quote or lived wisdom from an Indian rural changemaker, teacher, farmer, or NGO founder",
            voice_style="direct_storytelling",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="Quiz Story",
            category="interactive_quiz",
            media_type="story",
            tag_default="IMPACT QUIZ",
            pillar="Fun 3-option multiple-choice trivia quiz celebrating a real Indian sustainability, literacy, or social-impact milestone",
            story_kind="quiz",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="Green & ESG Innovation Reel",
            category="green_esg_innovation",
            media_type="reel",
            tag_default="GREEN INDIA",
            pillar="Breakthrough Indian clean-tech, solar, waste-to-wealth, or circular-economy innovation changing real lives on the ground",
            voice_style="short_punchy",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
    2: (  # Wednesday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="NGO Partner Story",
            category="ngo_partner",
            media_type="image",
            tag_default="NGO PARTNER",
            pillar="Deep human-interest spotlight on a credible Indian NGO or foundation partner solving a real community problem",
            voice_style="direct_storytelling",
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="CSR in Numbers Card",
            category="csr_numbers",
            media_type="image",
            tag_default="CSR IN NUMBERS",
            pillar="One verified, eye-opening Indian CSR or philanthropy data point turned into an instant-read stat card",
            voice_style="surprising_number",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="This-or-That Story",
            category="interactive_this_or_that",
            media_type="story",
            tag_default="THIS OR THAT",
            pillar="Playful 2-choice This-or-That story around eco-living, volunteering, or supporting local Indian artisans",
            story_kind="this_or_that",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="Quick Feel-Good Reel",
            category="feel_good_quick",
            media_type="reel",
            tag_default="GOOD NEWS INDIA",
            pillar="Crisp, uplifting everyday Indian kindness, student win, or community joy Reel (18-24s) that makes viewers smile instantly",
            voice_style="relatable_question",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
    3: (  # Thursday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="5-Slide Before→After Carousel",
            category="before_after_transformation",
            media_type="carousel",
            tag_default="BEFORE → AFTER",
            pillar="5-slide visual journey (Before -> Action -> Numbers -> Today) of an Indian village, lake, school, or livelihood transformed",
            voice_style="surprising_number",
            target_slides=5,
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="Free Skill Program Card",
            category="free_skill_program",
            media_type="image",
            tag_default="FREE SKILL PROGRAM",
            pillar="Verified free vocational, digital, coding, or livelihood skill programme offered by an Indian foundation or CSR arm",
            voice_style="relatable_question",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="Sustainability Tip Story",
            category="sustainability_tip",
            media_type="story",
            tag_default="GREEN TIP",
            pillar="One practical, zero-preachy Indian household sustainability habit broken into 3 easy steps",
            story_kind="tip",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="Corporate CSR Spotlight Reel",
            category="corporate_csr_spotlight",
            media_type="reel",
            tag_default="CSR IMPACT",
            pillar="Flagship Indian corporate CSR initiative told human-first — open with the beneficiary outcome before naming the company",
            voice_style="direct_storytelling",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
    4: (  # Friday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="CSR in Numbers Infographic",
            category="csr_numbers_infographic",
            media_type="image",
            tag_default="CSR IN NUMBERS",
            pillar="High-impact verified Indian CSR, ESG, healthcare, or rural-impact milestone visualised around standout figures",
            voice_style="surprising_number",
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="Unsung Hero Card",
            category="unsung_hero",
            media_type="image",
            tag_default="UNSUNG HERO",
            pillar="Warm portrait of an everyday Indian changemaker — teacher, nurse, farmer, innovator, or volunteer quietly transforming lives",
            voice_style="direct_storytelling",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="Poll Story",
            category="interactive_poll",
            media_type="story",
            tag_default="FRIDAY POLL",
            pillar="Engaging 2-option community poll asking which social-impact theme or cause followers want featured next week",
            story_kind="poll",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="NGO Grassroots Collab Reel",
            category="ngo_grassroots_collab",
            media_type="reel",
            tag_default="NGO COLLAB",
            pillar="Powerful corporate-NGO or community partnership story in India showing what happens when grassroots teams get backed",
            voice_style="short_punchy",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
    5: (  # Saturday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="Green & ESG India Post",
            category="green_esg_india",
            media_type="image",
            tag_default="GREEN & ESG",
            pillar="Indian corporate sustainability, solar, water positivity, reforestation, or zero-waste initiative delivering measurable climate impact",
            voice_style="relatable_question",
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="Scholarship Alert Card",
            category="scholarship_alert",
            media_type="image",
            tag_default="SCHOLARSHIP ALERT",
            pillar="Actionable, verified Indian foundation/CSR scholarship or fellowship alert with clear eligibility and benefit details",
            voice_style="short_punchy",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="Question Story",
            category="interactive_question",
            media_type="story",
            tag_default="ASK INDIA",
            pillar="Open-ended warm question box inviting followers to nominate a local hero, NGO, or inspiring community story from their city",
            story_kind="question",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="Before→After Emotional Reel",
            category="before_after_emotional",
            media_type="reel",
            tag_default="TRANSFORMATION",
            pillar="Deeply human before-and-after transformation Reel — start inside the struggle or turning point and build to the joyful outcome",
            voice_style="direct_storytelling",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
    6: (  # Sunday
        SlotBlueprint(
            id="p1",
            slot="09:00",
            title="6-Slide Top 5 CSR Wins Carousel",
            category="top5_csr_wins",
            media_type="carousel",
            tag_default="TOP 5 CSR WINS",
            pillar="6-slide Sunday roundup (Cover + 5 individual CSR win slides) celebrating 5 verified Indian corporate/NGO impact wins and tagging 5 brands",
            voice_style="short_punchy",
            target_slides=6,
        ),
        SlotBlueprint(
            id="p2",
            slot="13:00",
            title="Feel-Good Sunday Card",
            category="feel_good_sunday",
            media_type="image",
            tag_default="SUNDAY GOOD NEWS",
            pillar="Warm, uplifting Sunday human-interest story — everyday generosity, animal care, senior joy, or neighbourhood warmth in India",
            voice_style="relatable_question",
        ),
        SlotBlueprint(
            id="story_mid",
            slot="16:30",
            title="Weekly Recap Story",
            category="weekly_recap",
            media_type="story",
            tag_default="WEEKLY RECAP",
            pillar="Crisp 3-bullet Sunday recap highlighting the week's brightest Indian impact milestones and inviting followers to save their favourite",
            story_kind="recap",
        ),
        SlotBlueprint(
            id="reel",
            slot="19:00",
            title="Best-of-Week Highlight Reel",
            category="best_of_week_highlight",
            media_type="reel",
            tag_default="WEEK IN IMPACT",
            pillar="Celebratory Sunday highlight Reel showcasing an unforgettable verified Indian impact win from the week — human hook first",
            voice_style="surprising_number",
        ),
        SlotBlueprint(
            id="story",
            slot="20:30",
            title="NEW REEL Story",
            category="reel_promo",
            media_type="story",
            tag_default="NEW REEL",
            pillar="Promo story framing tonight's 19:00 Reel cover",
            story_kind="reel_promo",
        ),
    ),
}

# Verified official Instagram handles of Indian CSR foundations & NGOs (checked directly from org websites)
VERIFIED_CSR_HANDLES: dict[str, str] = {
    "Tata Trusts": "@tata_trusts",
    "Reliance Foundation": "@reliancefoundation",
    "SBI Foundation": "@sbifoundation",
    "Adani Foundation": "@foundation.adani",
    "Wipro Foundation": "@wipro.foundation",
    "Tech Mahindra Foundation": "@tech_mahindra_foundation",
    "Project Nanhi Kali": "@nanhikali",
    "Mahindra Group": "@mahindrarise",
    "The Hans Foundation": "@thehansfoundation",
    "Dr. Reddy's Foundation": "@drf_india",
    "HDFC Bank": "@hdfcbank",
    "HCLTech": "@hcltech",
    "ITC Limited": "@itc_limited",
    "JSW Group": "@jsw.group",
    "Godrej Enterprises Group": "@godrejenterprisesgroup",
    "Bajaj Finance": "@bajajfinance",
    "Asian Paints": "@asianpaints",
    "Marico": "@maricolimited",
    "Hero MotoCorp": "@heromotocorp",
    "Narayana Health": "@narayanahealthindia",
    "Goonj": "@goonj",
    "Teach For India": "@teachforindia",
    "GiveIndia": "@give_india",
    "HelpAge India": "@helpageindia",
    "Robin Hood Army": "@rha_india",
    "Feeding India": "@feedingindia",
    "Magic Bus India": "@magic.bus",
    "Bhumi": "@bhumiorg",
    "SankalpTaru Foundation": "@sankalptaru_foundation",
    "Paani Foundation": "@paanifoundation",
    "Katha India": "@kathaindia",
    "Uday Foundation": "@udayfoundation",
    "SEWA Bharat": "@sewa.bharat",
    "SELCO Foundation": "@selcoofficial",
    "Ketto": "@kettoindia",
    "UNICEF India": "@unicefindia",
    "TERI India": "@teriindia",
}

# Owner's 5-voice pool (README.md, 2 Dec 2026)
# Approved Channel Master Voiceover lock for @culturegatha (owner-approved voice clone)
# Uses ONLY ElevenLabs models with native Marathi support (has_mr=True) + language_code="mr"
# so Marathi retroflex 'ळ' (मंडळी, सोळाशे, तिळगूळ, मावळे, सगळे) is never flattened to Hindi 'ल'.
LOCKED_VO_KEY = "rahul_patil"
LOCKED_VO_NAME = "Rahul Patil"
LOCKED_VO_ID = "jNh7ZaswMsnIxNBrjgva"
LOCKED_VO_LANGUAGE_CODE = "mr"
LOCKED_VO_PRIMARY_MODEL = "eleven_v4"
LOCKED_VO_ALLOWED_MODELS: tuple[str, ...] = ("eleven_v4", "eleven_v4_turbo", "eleven_v3")
FORBIDDEN_VO_MODELS = frozenset({"eleven_multilingual_v2", "eleven_flash_v2_5", "eleven_turbo_v2_5"})
LOCKED_VO_SETTINGS: dict[str, object] = {
    "stability": 0.50,
    "similarity_boost": 0.85,
    "style": 0.20,
    "use_speaker_boost": True,
}

VOICE_POOL: dict[str, dict[str, str]] = {
    "rahul_patil": {
        "name": LOCKED_VO_NAME,
        "voice_id": LOCKED_VO_ID,
        "language_code": LOCKED_VO_LANGUAGE_CODE,
        "model_id": LOCKED_VO_PRIMARY_MODEL,
        "style": "male, authentic native Marathi voice clone (approved @culturegatha channel master)",
        "best_for": "all @culturegatha Marathi heritage Reels, forts, temples, festivals, and saint stories",
    },
    "patil": {
        "name": "Patil",
        "voice_id": "a5gXotWlqK9kvnjESTr2",
        "language_code": LOCKED_VO_LANGUAGE_CODE,
        "model_id": LOCKED_VO_PRIMARY_MODEL,
        "style": "male, young, mr-standard native Marathi voice clone (owner's alternate approved clone)",
        "best_for": "alternate @culturegatha Marathi Reels and dialogue/storytelling variety",
    },
}


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    v = value.lstrip("#")
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def get_series_for_date(target_date: dt.date) -> SeriesStyle:
    return SERIES_BY_WEEKDAY[target_date.weekday()]


def get_daily_matrix_for_date(target_date: dt.date) -> tuple[SlotBlueprint, ...]:
    """Return the 5 dynamic IST slot blueprints for target_date (zero category repeats on same day)."""
    return DAILY_SLOT_MATRIX[target_date.weekday()]


def get_slot_blueprint(target_date: dt.date, slot_id: str) -> SlotBlueprint:
    """Return a specific SlotBlueprint ('p1', 'p2', 'story_mid', 'reel', 'story') for target_date."""
    for bp in DAILY_SLOT_MATRIX[target_date.weekday()]:
        if bp.id == slot_id:
            return bp
    raise KeyError(f"Unknown slot_id '{slot_id}' for {target_date.isoformat()}")


def get_slot_palette_for_date(target_date: dt.date, slot_id: str) -> SeriesStyle:
    """Return a visually varied brand palette for a given slot so midday/afternoon cards contrast with 09:00."""
    wd = target_date.weekday()
    primary = SERIES_BY_WEEKDAY[wd]
    if slot_id in ("p1", "reel", "story"):
        return primary
    offset = 2 if slot_id == "p2" else 4
    for step in range(offset, offset + 7):
        cand = SERIES_BY_WEEKDAY[(wd + step) % 7]
        if cand.panel_hex != primary.panel_hex:
            return cand
    return primary


def get_voice_style_info(voice_style: str) -> dict[str, str]:
    """Return label + editorial guidance for a caption voice/hook style key."""
    return CAPTION_VOICE_STYLES.get(voice_style, CAPTION_VOICE_STYLES["direct_storytelling"])


def raw_github_url(rel_path: str) -> str:
    rel_clean = rel_path.lstrip("/")
    return f"https://raw.githubusercontent.com/{REPO_SLUG}/{REPO_BRANCH}/{rel_clean}"


def blob_github_url(rel_path: str) -> str:
    rel_clean = rel_path.lstrip("/")
    return f"https://github.com/{REPO_SLUG}/blob/{REPO_BRANCH}/{rel_clean}"


def logo_path(variant: str = "light") -> Path:
    """Return the locked official Culture Gatha brand logo path from assets/culturegatha/."""
    primary_logo = LOGOS_DIR / "culturegatha_logo.png"
    badge = LOGOS_DIR / "culturegatha_badge.png"
    if (variant or "").strip().lower() == "badge" and badge.is_file():
        return badge
    return primary_logo


def load_brand_config(brand_name: str = "culturegatha") -> dict[str, Any]:
    """Load brands/culturegatha.json (hard-locked to @culturegatha only)."""
    clean_name = re.sub(r"[^A-Za-z0-9_-]", "", (brand_name or "culturegatha").strip().lower())
    if not clean_name:
        clean_name = "culturegatha"
    assert_culturegatha_target(brand_name=clean_name)
    cfg_path = BRANDS_DIR / "culturegatha.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Brand config not found: {cfg_path}")
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def clean_caption(caption: str) -> str:
    """Strip Source/Sources/Representative photo/footage lines per owner rule (23 Dec 2026)."""
    cleaned: list[str] = []
    for line in caption.splitlines():
        low = line.strip().lower()
        if (
            low.startswith("source:")
            or low.startswith("sources:")
            or low.startswith("source & photo:")
            or low.startswith("photo:")
            or low.startswith("photo credit:")
            or low.startswith("video credit:")
            or low.startswith("credit:")
            or low.startswith("representative photo")
            or low.startswith("representative footage")
            or low.startswith("representative visual")
            or low.startswith("representative image")
        ):
            continue
        cleaned.append(line)
    text = "\n".join(cleaned)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def load_recent_history(target_date: dt.date) -> dict[str, Any]:
    """Scan posts/*/batch.json for topic dedup (60d), media dedup (30d), and music dedup (7d)."""
    recent_topics: list[str] = []
    recent_media_ids: set[str] = set()
    recent_music_beds: list[str] = []

    if not POSTS_DIR.exists():
        return {"topics": [], "media_ids": set(), "music_beds": []}

    for batch_file in sorted(glob.glob(str(POSTS_DIR / "20*" / "batch.json"))):
        folder = Path(batch_file).parent.name
        try:
            d = dt.date.fromisoformat(folder)
        except ValueError:
            continue
        age_days = (target_date - d).days
        if age_days < 0 or age_days > 60:
            continue

        try:
            data = json.loads(Path(batch_file).read_text(encoding="utf-8"))
        except Exception:
            continue

        for post in data.get("posts", []):
            if not isinstance(post, dict):
                continue
            summary_bits = [
                str(post.get("headline", "")),
                str(post.get("person", "")),
                str(post.get("place", "")),
                str(post.get("programme", "")),
            ]
            label = " | ".join(b for b in summary_bits if b).strip()
            if label:
                recent_topics.append(f"{folder}: {label}")
            if age_days <= 30:
                for ph in post.get("photos", []):
                    for m in re.findall(r"\b(\d{5,9})\b", json.dumps(ph)):
                        recent_media_ids.add(m)

        reel = data.get("reel_today")
        if isinstance(reel, dict):
            if reel.get("topic"):
                recent_topics.append(f"{folder} (Reel): {reel['topic']}")
            if age_days <= 30:
                for item in reel.get("footage", []):
                    for m in re.findall(r"\b(\d{5,9})\b", str(item)):
                        recent_media_ids.add(m)
            if age_days <= 7:
                bed_name = str(reel.get("music_bed_id") or reel.get("music") or "").lower()
                if bed_name:
                    recent_music_beds.append(bed_name)
        elif isinstance(reel, str) and reel.strip():
            recent_topics.append(f"{folder} (Reel): {reel.strip()}")

    return {
        "topics": recent_topics,
        "media_ids": recent_media_ids,
        "music_beds": recent_music_beds,
    }
