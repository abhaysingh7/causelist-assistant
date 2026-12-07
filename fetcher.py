"""
fetcher.py — downloads cause-list PDFs from the official court websites and stores them.

Rules this code follows (important for a legal-tech project):
  * Only public pages are read. CAPTCHAs are never solved or bypassed; those lists are
    added by the user through "Upload a PDF" in the app instead.
  * Requests are spaced out (REQUEST_DELAY_SECONDS) and identify the app honestly.
  * Every stored row keeps the official source URL, so every answer can be verified.

Run it on its own to fetch today's and tomorrow's lists:
    python fetcher.py
"""
import hashlib
import re
import sys
import time
from pathlib import Path
from datetime import date, timedelta
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

import db
from config import (ALL_SOURCES, PDF_DIR, REQUEST_DELAY_SECONDS, REQUEST_TIMEOUT,
                    SOURCES_BY_ID, USER_AGENT)
from parser import find_list_date, parse_pdf

session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})


def _download(url: str):
    """Download a URL to data/pdfs/. Returns the local path, or None if it isn't a PDF."""
    time.sleep(REQUEST_DELAY_SECONDS)
    r = session.get(url, timeout=REQUEST_TIMEOUT)
    if r.status_code != 200 or not r.content.startswith(b"%PDF"):
        return None
    name = hashlib.md5(url.encode()).hexdigest()[:12] + ".pdf"
    path = PDF_DIR / name
    path.write_bytes(r.content)
    return path


def ingest_pdf(court_id, path, source_url, title="", fallback_date=None, keep_file=False):
    """
    Parse a PDF on disk and save its entries. Used by fetchers and by manual upload.
    The PDF is deleted once read (only the cases are kept, in the database, and the
    official link is stored so answers can still point to the source).
    """
    try:
        list_date, entries = parse_pdf(path)
    finally:
        if not keep_file:
            try:
                Path(path).unlink()
            except OSError:
                pass
    list_date = list_date or fallback_date
    db.save_list(court_id, list_date, title, source_url, "", entries)
    return {"court_id": court_id, "date": list_date, "title": title,
            "entries": len(entries), "url": source_url}


# ---------- Supreme Court ----------
def fetch_supreme_court(day: date, force=False):
    src = SOURCES_BY_ID["SC"]
    results = []
    for prefix in src["prefixes"]:
        for n in range(1, src["max_list_number"] + 1):
            url = src["url_template"].format(date=day.isoformat(), prefix=prefix, n=n)
            if not force and db.list_exists(url):
                continue
            try:
                path = _download(url)
            except requests.RequestException as e:
                results.append({"url": url, "error": str(e)})
                break
            if path is None:
                break  # no list with this number -> no higher numbers either
            label = "Miscellaneous" if prefix == "M" else "Regular hearing"
            title = f"SC daily cause list ({label}) list {n} for {day.isoformat()}"
            results.append(ingest_pdf("SC", path, url, title, day.isoformat()))
    return results


# ---------- Pages that list PDFs as links (Delhi HC, district courts, tribunals) ----------
def fetch_link_page(source_id: str, day: date | None = None, force=False, max_pdfs=25):
    src = SOURCES_BY_ID[source_id]
    results = []
    for page_url in src["pages"]:
        try:
            time.sleep(REQUEST_DELAY_SECONDS)
            html = session.get(page_url, timeout=REQUEST_TIMEOUT).text
        except requests.RequestException as e:
            results.append({"url": page_url, "error": str(e)})
            continue
        soup = BeautifulSoup(html, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(page_url, a["href"])
            # The link text, plus the table row it sits in (titles are often in the row).
            row = a.find_parent("tr")
            label = " ".join((row or a).get_text(" ", strip=True).split())
            if not href.lower().split("?")[0].endswith(".pdf") and "pdf" not in label.lower():
                continue
            if not any(k in label.lower() for k in src["link_keywords"]):
                continue
            link_date = find_list_date(label)
            if day and link_date and link_date != day.isoformat():
                continue
            if not force and db.list_exists(href):
                continue
            try:
                path = _download(href)
            except requests.RequestException as e:
                results.append({"url": href, "error": str(e)})
                continue
            if path:
                results.append(ingest_pdf(source_id, path, href, label[:200], link_date))
            if len(results) >= max_pdfs:
                return results
    return results


def refresh(source_id: str, day: date | None = None, force=False):
    """Fetch one court (or a group like 'DIST-*') for one day."""
    day = day or date.today()
    if source_id.endswith("*"):
        out = []
        for s in ALL_SOURCES:
            if s["id"].startswith(source_id[:-1]):
                out += refresh(s["id"], day, force)
        return out
    src = SOURCES_BY_ID.get(source_id)
    if not src:
        return [{"error": f"Unknown court id {source_id}"}]
    try:
        if src["kind"] == "sci":
            return fetch_supreme_court(day, force)
        if src["kind"] == "link_page":
            return fetch_link_page(source_id, day, force)
    except Exception as e:  # keep the app running even if one site is down or changed
        return [{"court_id": source_id, "error": f"{type(e).__name__}: {e}"}]
    return [{"court_id": source_id, "note": "manual upload only"}]


def refresh_all(days=(0, 1)):
    db.init_db()
    for offset in days:
        d = date.today() + timedelta(days=offset)
        for s in ALL_SOURCES:
            for r in refresh(s["id"], d):
                print(d, s["id"], r)


if __name__ == "__main__":
    refresh_all()
    sys.exit(0)
