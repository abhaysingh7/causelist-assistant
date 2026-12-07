"""
Checks how completely the reader handles real Supreme Court cause lists.

    python tests/check_sc.py 2026-10-16

For each SC list that day it prints how many cases were read, and shows lines that look
like case entries (item number + text) which the reader did NOT pick up. Nothing is saved.
"""
import io
import re
import sys
from pathlib import Path

import pdfplumber
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from parser import (FULL_REF_RE, ITEM_START_RE, TYPE_ONLY_RE,  # noqa: E402
                    _looks_like_type, parse_text_pages)

day = sys.argv[1] if len(sys.argv) > 1 else "2026-10-16"
total = 0
for prefix in ("M", "F"):
    for n in range(1, 5):
        url = f"https://api.sci.gov.in/jonew/cl/{day}/{prefix}_J_{n}.pdf"
        r = requests.get(url, timeout=60)
        if r.status_code != 200 or not r.content.startswith(b"%PDF"):
            break
        with pdfplumber.open(io.BytesIO(r.content)) as pdf:
            pages = [p.extract_text() or "" for p in pdf.pages]
        _, entries = parse_text_pages(pages)
        total += len(entries)

        not_read = []
        for page in pages:
            for line in page.splitlines():
                m = ITEM_START_RE.match(line.strip())
                if not m or not re.search(r"\d{1,7}\s*/\s*(19|20)\d{2}", line):
                    continue  # only lines that start with a number AND contain a case-like number/year
                rest = m.group(2)
                f, t = FULL_REF_RE.match(rest), TYPE_ONLY_RE.match(rest)
                ok = (f and _looks_like_type(f.group("type"), True)) or \
                     (t and _looks_like_type(t.group("type"), bool(t.group("dash"))))
                if not ok:
                    not_read.append(line.strip())

        print(f"\n{url}\n  pages: {len(pages)}   cases read: {len(entries)}   "
              f"case-like lines NOT read: {len(not_read)}")
        for line in not_read[:20]:
            print("    ", line[:110])
        rooms = sorted({e['court_room'] for e in entries if e['court_room']})
        print(f"  court rooms found: {len(rooms)}  e.g. {rooms[:6]}")
        if entries:
            e = entries[0]
            print(f"  first case: item {e['item_no']} | {e['case_no']} | {e['court_room']} | {e['bench']}")
print(f"\nTotal cases read for {day}: {total}")
