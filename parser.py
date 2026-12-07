"""
parser.py — turns a cause-list PDF into structured rows (one per listed case).

Cause lists from different courts look different, so this parser does not rely on
exact positions. It reads the text line by line and keeps track of:
  - the list date        "DAILY CAUSE LIST FOR DATED : 12-08-2026", "17.10.2026 ADVANCE CAUSE LIST"
  - the court room       "COURT NO. : 11", "CHIEF JUSTICE'S COURT", "R - 8, NEW COURTS BLOCK ..."
  - the bench            "HON'BLE ..." lines, or "BEFORE SH. X, JOINT REGISTRAR (JUDICIAL)"
  - the VC link          "Click TO Join The VC https://..."
  - the section          "REGULAR HEARING", "FOR EVIDENCE", "ADMISSION DENIAL" ...
  - each item            a line starting with an item number followed by a case type/number

Case numbers may be on one line ("C.A. No. 329-330/2004", Supreme Court style) or split
across two ("CS(OS)-" then "386/2019" on the next line, Delhi High Court style). Every
case number in an item (main case, I.A.s, "In CS(OS) ...") is collected, so a search by
any of them finds the item.

Whatever cannot be split cleanly is still kept in raw_text, so nothing is lost and the
AI can read it.
"""
import re
from datetime import date

import pdfplumber

from db import normalize_case_no

DATE_PATTERNS = [
    re.compile(r"DATED\s*:?\s*(\d{1,2})[-./](\d{1,2})[-./](\d{4})", re.I),
    re.compile(r"\bFOR\s+(?:DATED?\s*)?(\d{1,2})[-./](\d{1,2})[-./](\d{4})", re.I),
    re.compile(r"\b(\d{2})[./-](\d{2})[./-](20\d{2})\b"),
]

COURT_ROOM_RE = re.compile(
    r"^\s*(?:CHIEF\s+JUSTICE'?S\s+COURT"
    r"|COURT\s*(?:ROOM\s*)?NO\.?\s*:?\s*(?P<num>[0-9]+[A-Z]?)"
    r"|(?:ROOM\s*NO\.?\s*:?\s*)?R\s*-\s*(?P<rnum>[0-9]+[A-Z]?)\s*,"
    r"|REGISTRAR\s+COURT|JOINT\s+REGISTRAR\s+COURT)",
    re.I,
)
BENCH_RE = re.compile(r"^\s*(?:BEFORE\s*:?\s+)?(?P<who>HON'?BLE\b.*)$|^\s*BEFORE\s*:?\s+(?P<other>.+)$", re.I)
TIME_RE = re.compile(r"\(?\s*TIME\s*:\s*([0-9.:]+\s*[AP]\.?M\.?)", re.I)
VC_RE = re.compile(r"(https?://\S+)")
END_OF_COURT_RE = re.compile(r"^\*{3,}$")

# Section headings: the line must START with one of these (avoids catching party names).
SECTION_STARTS = (
    "REGULAR HEARING", "MISCELLANEOUS HEARING", "SUPPLEMENTARY LIST", "ADVANCE LIST",
    "FRESH MATTERS", "FRESH CASES", "AFTER NOTICE", "FINAL MATTERS", "REGULAR MATTERS",
    "PRONOUNCEMENT OF JUDG", "BAIL MATTERS", "LEFT OVER MATTERS", "SHORT MATTERS",
    "CASE MANAGEMENT", "ADMISSION DENIAL", "FINAL HEARING", "MEDIATION",
    "FOR EVIDENCE", "FOR ARGUMENTS", "FOR FINAL", "FOR ORDERS", "FOR HEARING",
    "FOR ADMISSION", "FOR DIRECTIONS", "FOR DISPOSAL", "FOR COMPLIANCE", "FOR SETTLEMENT",
    "FOR FRAMING", "FOR CROSS", "FOR PRONOUNCEMENT", "FOR ADDITIONAL",
)

# Case type, e.g. CS(OS)  W.P.(C)  CRL.M.C.  I.A.  ARB.P.  O.M.P.(COMM)  SLP(C)  BAIL APPLN.
TYPE = (r"[A-Z][A-Za-z.&]*(?:\([A-Za-z.&\s]{1,12}\))?(?:[A-Za-z.]*(?:\([A-Za-z.&\s]{1,12}\))?)?"
        r"(?:\s(?:APPLN|APPL|APP|CAS|PET|REF|REV)\.?(?:\([A-Za-z.]+\))?)?")
NUM = r"(?P<num>\d{1,7}(?:\s*-\s*\d{1,7})?)"
YEAR = r"(?P<yr>(?:19|20)\d{2})"
FULL_REF_RE = re.compile(rf"^(?P<in>In\s+)?(?P<type>{TYPE})\s*-?\s*(?:No\.?\s*)?{NUM}\s*(?:/|\bof\b)\s*{YEAR}", re.I)
NUM_ONLY_RE = re.compile(rf"^{NUM}\s*/\s*{YEAR}\b")
TYPE_ONLY_RE = re.compile(rf"^(?P<in>In\s+)?(?P<type>{TYPE})\s*(?P<dash>-)?(?=\s|$)")
# Words that look like a case type but are names or abbreviations in party columns.
NOT_A_TYPE = {"SH.", "SHRI", "MR.", "MS.", "MRS.", "DR.", "SMT.", "KM.", "M/S", "MOHD.", "ORS.",
              "ANR.", "LTD.", "PVT.", "CO.", "INC.", "JR.", "SR.", "ST.", "V/S", "VS.", "AND", "THE"}
KNOWN_TYPES_NO_DOT = {"LPA", "RFA", "FAO", "RSA", "CS", "CM", "EFA", "ITA", "OMP", "CRP", "CCP",
                      "SLP", "WP", "CA", "TP", "MA", "RP", "OA", "EP", "EX", "CEAC", "ARB"}

ITEM_START_RE = re.compile(r"^\s*(\d{1,4}(?:\.\d{1,3})?)[.)]?\s+(.*)$")

# Header/footer lines repeated on every page; never part of a case entry.
NOISE_RE = re.compile(
    r"(DAILY CAUSE LIST FOR DATED|SUPREME COURT OF INDIA|HIGH COURT OF DELHI|"
    r"IT WILL BE APPRECIATED|ON RECORD DO NOT SEEK|LISTED BEFORE ALL THE COURTS|"
    r"^SNo\.|Petitioner\s*/\s*Respondent|^Advocate$|^Page\s+\d+|ADDITIONAL REGISTRAR|"
    r"^NEW DELHI$|^\d{2}-\d{2}-\d{4} \d{2}:\d{2}:\d{2}$|"
    r"^\d{2}[./-]\d{2}[./-]\d{4}\s+.*(CAUSE LIST|LIST OF BUSINESS)|"
    r"^\(?NOTE\b|^READER TO\b|^WITH THEM ITEM|^Concluded$|^BY ORDER$|^REGISTRAR\s+\w+$)",
    re.I,
)
HEADER_WORDS = r"(?:ITEM|CASE|PARTY|NUMBER|ADVOCATE|NAME|OTHER|INFORMATION|S\.?\s?NO\.?|SR\.?\s?NO\.?)"
COLUMN_HEADER_RE = re.compile(rf"^{HEADER_WORDS}(?:\s+{HEADER_WORDS})*$", re.I)


def find_list_date(text: str):
    for pat in DATE_PATTERNS:
        m = pat.search(text)
        if m:
            d, mth, y = (int(x) for x in m.groups())
            try:
                return date(y, mth, d).isoformat()
            except ValueError:
                continue
    return None


def _clean_court_room(line: str) -> str:
    m = COURT_ROOM_RE.match(line)
    s = re.sub(r"\s+", " ", line.strip().upper())
    if m and m.group("num"):
        return f"COURT NO. {m.group('num').upper()}"
    if m and m.group("rnum"):
        rest = s.split(",", 1)[1].strip() if "," in s else ""
        return f"COURT ROOM R-{m.group('rnum').upper()}" + (f", {rest}" if rest else "")
    return s


def _looks_like_type(t: str, dash: bool) -> bool:
    t = t.strip()
    up = t.upper()
    if up in NOT_A_TYPE or len(t) > 22:
        return False
    return dash or "(" in t or "." in t or up in KNOWN_TYPES_NO_DOT


def _fmt_ref(type_, num, yr):
    # (built in steps: Python 3.10 doesn't allow backslashes inside f-string braces)
    t = re.sub(r"\s+", " ", type_).strip(" -")
    n = num.replace(" ", "")
    return f"{t} {n}/{yr}"


def _extract_refs(lines):
    """
    Pull case numbers off the start of each line of an item.
    Returns (refs, cleaned_lines). refs: list of (text, is_in) where is_in marks "In CS(OS) ..."
    """
    refs, cleaned, pending = [], [], None
    for line in lines:
        s = line.strip()
        m = FULL_REF_RE.match(s)
        if m and _looks_like_type(m.group("type"), True):
            refs.append((_fmt_ref(m.group("type"), m.group("num"), m.group("yr")), bool(m.group("in"))))
            cleaned.append(s[m.end():].strip()); pending = None
            continue
        m = NUM_ONLY_RE.match(s)
        if m and pending:
            refs.append((_fmt_ref(pending[0], m.group("num"), m.group("yr")), pending[1]))
            cleaned.append(s[m.end():].strip()); pending = None
            continue
        m = TYPE_ONLY_RE.match(s)
        if m and _looks_like_type(m.group("type"), bool(m.group("dash"))):
            pending = (m.group("type"), bool(m.group("in")))  # number expected on next line
            cleaned.append(s[m.end():].strip())
            continue
        pending = None
        cleaned.append(s)
    return refs, cleaned


def _split_parties(text: str):
    """Return (parties, advocates). Advocates are taken from '[P-1]'/'[R-2]' tagged names."""
    adv = re.findall(
        r"(?<![A-Z.])((?:[A-Z]\.\s?){1,3}[A-Z][A-Z']+|[A-Z][A-Z']+(?:\s[A-Z][A-Z']+)?)\s*\[[PR]-[\d, ]+\]",
        text)
    advocates = ", ".join(a.strip(" ,") for a in adv) or None
    parties = re.sub(r"\s+", " ", text).strip()
    parties = re.sub(r"\bVERSUS\b|\bVS\.?(?=\s)|\bV\s*/\s*S\b", " VERSUS ", parties, flags=re.I)
    return re.sub(r"\s+", " ", parties).strip(), advocates


def parse_text_pages(pages):
    """pages: list of page-text strings. Returns (list_date, entries)."""
    full = "\n".join(p or "" for p in pages)
    list_date = find_list_date(full[:3000]) or find_list_date(full)

    entries = []
    court_room = sitting_time = section = vc_link = None
    bench = []
    last_was_bench = last_was_section = False
    current = None

    def close():
        nonlocal current
        if current:
            lines = current.pop("_lines")
            refs, cleaned = _extract_refs(lines)
            if refs:
                main = [r for r, is_in in refs if not is_in]
                parent = [r for r, is_in in refs if is_in]
                current["case_no"] = (", ".join(main) + (" in " + ", ".join(parent) if parent else "")).strip()
                current["case_no_norm"] = " ".join(normalize_case_no(r) for r, _ in refs)
                body = "\n".join(c for c in cleaned if c)
                current["parties"], current["advocates"] = _split_parties(body)
                current["raw_text"] = (current["case_no"] + "\n" + body).strip()
                entries.append(current)
            current = None

    for page_no, page in enumerate(pages, start=1):
        for line in (page or "").splitlines():
            s = line.strip()
            if not s:
                continue

            if END_OF_COURT_RE.match(s):
                close()
                continue

            vc = VC_RE.search(s)
            if vc and current is None:
                vc_link = vc.group(1).rstrip(").,")
                continue

            if COURT_ROOM_RE.match(s) and len(s) < 100:
                new_room = _clean_court_room(s)
                if new_room != court_room:
                    close()
                    court_room, bench, sitting_time, section, vc_link = new_room, [], None, None, None
                last_was_bench = last_was_section = False
                continue

            b = BENCH_RE.match(s)
            if b and len(s) < 120:
                close()
                if not last_was_bench:
                    bench = []
                bench.append(re.sub(r"\s+", " ", (b.group("who") or b.group("other")).upper()).strip())
                last_was_bench, last_was_section = True, False
                continue
            last_was_bench = False

            t = TIME_RE.search(s)
            if t:
                sitting_time = t.group(1).upper()
                continue

            if NOISE_RE.search(s) or COLUMN_HEADER_RE.match(s):
                continue

            up = s.upper()
            if len(s) < 90 and not re.search(r"\d", s) and up.startswith(SECTION_STARTS):
                close()
                section = up
                last_was_section = True
                continue
            # A section heading that wraps onto a second line ("CONFERENCES/FRAMING OF ISSUES")
            if last_was_section and current is None and s.isupper() and not re.search(r"\d", s):
                section = f"{section} {up}"
                continue
            last_was_section = False

            m = ITEM_START_RE.match(s)
            if m:
                rest = m.group(2)
                f = FULL_REF_RE.match(rest)
                ty = TYPE_ONLY_RE.match(rest)
                if (f and _looks_like_type(f.group("type"), True)) or \
                        (ty and _looks_like_type(ty.group("type"), bool(ty.group("dash")))):
                    close()
                    current = {
                        "list_date": list_date, "court_room": court_room,
                        "bench": "; ".join(bench) or None, "sitting_time": sitting_time,
                        "section": section, "vc_link": vc_link, "item_no": m.group(1),
                        "page_no": page_no, "_lines": [rest],
                    }
                    continue

            if current is not None:
                current["_lines"].append(s)
    close()
    return list_date, entries


def parse_pdf(path):
    """Read a PDF from disk and parse it. Scanned (image-only) PDFs return no text."""
    with pdfplumber.open(path) as pdf:
        pages = [p.extract_text() or "" for p in pdf.pages]
    return parse_text_pages(pages)
