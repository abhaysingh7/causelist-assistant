"""
config.py — every setting and every court source lives here.

If a court changes its website address, you only edit this file.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # reads your .env file (where the API key lives)

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
PDF_DIR = DATA_DIR / "pdfs"
DB_PATH = DATA_DIR / "causelists.db"
DATA_DIR.mkdir(exist_ok=True)
PDF_DIR.mkdir(exist_ok=True)

# ---- Which AI to use ----
# "gemini" (free tier) or "claude" (paid). Change AI_PROVIDER in your .env file to switch.
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").strip().lower()

# Gemini (Google) — free tier, key from aistudio.google.com
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# If you hit the free daily limit often, try GEMINI_MODEL=gemini-3.5-flash-lite in .env.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Claude (Anthropic) — paid, key from console.anthropic.com
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
# Sonnet is the default: best balance of understanding and cost.
# For a cheaper option, put CLAUDE_MODEL=claude-haiku-5-5 in your .env file.
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")


# Legal Assistant mode: with Gemini it uses the Gemini API only (its own knowledge and any
# documents you attach, no web access). With Claude it also searches and reads the web
# using Claude's built-in tools.

# Privacy: the database of fetched cause lists is wiped every time the app starts or stops,
# downloaded PDFs are deleted as soon as they are read, and chats are never saved.
APP_NAME = "Nyaya Desk"


def active_api_key():
    """The key for whichever AI is selected (empty string if missing)."""
    return GEMINI_API_KEY if AI_PROVIDER == "gemini" else ANTHROPIC_API_KEY

# ---- Polite scraping settings ----
# Identify yourself honestly and wait between requests so you don't burden court servers.
USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "DelhiCauseListAssistant/1.0 (NLU Delhi LL.M. academic project)",
)
REQUEST_DELAY_SECONDS = 2
REQUEST_TIMEOUT = 60

# ---- Court sources ----
# kind:
#   "sci"        -> Supreme Court PDF files at predictable addresses
#   "link_page"  -> a web page that lists cause-list PDFs as links (Delhi HC, district sites)
#   "manual"     -> page protected by a CAPTCHA; we never bypass CAPTCHAs, so the user
#                   downloads the PDF themselves and uploads it in the app.

SUPREME_COURT = {
    "id": "SC",
    "name": "Supreme Court of India",
    "kind": "sci",
    # Daily cause lists are published as PDFs, e.g.
    # https://api.sci.gov.in/jonew/cl/2026-08-12/F_J_1.pdf
    # M = miscellaneous days, F = regular/final hearing days; the number is the list number
    # (1 = main list, 2+ = supplementary lists).
    "url_template": "https://api.sci.gov.in/jonew/cl/{date}/{prefix}_J_{n}.pdf",
    "prefixes": ["M", "F"],
    "max_list_number": 4,
    "official_page": "https://www.sci.gov.in/cause-list/",
}

DELHI_HIGH_COURT = {
    "id": "DHC",
    "name": "High Court of Delhi",
    "kind": "link_page",
    "pages": ["https://delhihighcourt.nic.in/web/cause-lists/cause-list"],
    "link_keywords": ["cause list", "supplementary", "pronouncement", "advance", "regular matters",
                      "final matters", "sitting of benches", "corrigendum", "deletion"],
    "official_page": "https://delhihighcourt.nic.in/web/cause-lists/cause-list",
}

# The 11 Delhi district courts. Each has an eCourts website.
# Case-wise daily cause lists sit behind the eCourts CAPTCHA (so: "manual" upload),
# but each site also posts PDFs (bail matters lists, duty rosters, MM lists) on its
# documents page, which we can read automatically.
# VERIFY each address in your browser once (Step 4 of the guide) — fix here if one differs.
_DISTRICTS = {
    "CENTRAL": ("Central District (Tis Hazari)", "centraldelhi"),
    "WEST": ("West District (Tis Hazari)", "westdelhi"),
    "NORTH": ("North District (Rohini)", "northdelhi"),
    "NORTHWEST": ("North West District (Rohini)", "northwestdelhi"),
    "NORTHEAST": ("North East District (Karkardooma)", "northeastdelhi"),
    "EAST": ("East District (Karkardooma)", "eastdelhi"),
    "SHAHDARA": ("Shahdara District (Karkardooma)", "shahdara"),
    "NEWDELHI": ("New Delhi District (Patiala House / Rouse Avenue)", "newdelhi"),
    "SOUTH": ("South District (Saket)", "southdelhi"),
    "SOUTHEAST": ("South East District (Saket)", "southeastdelhi"),
    "SOUTHWEST": ("South West District (Dwarka)", "southwestdelhi"),
}

DISTRICT_COURTS = [
    {
        "id": f"DIST-{code}",
        "name": f"{label}, Delhi",
        "kind": "link_page",
        "pages": [f"https://{sub}.dcourts.gov.in/documents/"],
        "link_keywords": ["cause list", "causelist", "casue list", "bail matter"],
        "official_page": f"https://{sub}.dcourts.gov.in/cause-list/",
        "manual_note": (
            "Case-wise daily cause lists for this district are on the eCourts page, which "
            "needs a CAPTCHA. Open the official page, download/print the list as PDF, and "
            "upload it in the app's sidebar."
        ),
    }
    for code, (label, sub) in _DISTRICTS.items()
]

# Optional: Delhi tribunals. Add more the same way once you verify their cause-list page.
TRIBUNALS = [
    # {
    #     "id": "NCLT-DEL", "name": "NCLT New Delhi Bench", "kind": "link_page",
    #     "pages": ["<cause list page URL>"], "link_keywords": ["cause list"],
    #     "official_page": "<same URL>",
    # },
]

ALL_SOURCES = [SUPREME_COURT, DELHI_HIGH_COURT, *DISTRICT_COURTS, *TRIBUNALS]
SOURCES_BY_ID = {s["id"]: s for s in ALL_SOURCES}
