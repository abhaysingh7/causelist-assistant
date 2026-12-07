"""
db.py — stores cause lists in a small SQLite database (a single file: data/causelists.db).

Two tables:
  lists    one row per PDF (which court, which date, where it came from)
  entries  one row per listed case (item number, case number, parties, court room, bench)
"""
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from config import DB_PATH, PDF_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS lists (
    id          INTEGER PRIMARY KEY,
    court_id    TEXT NOT NULL,
    list_date   TEXT,               -- YYYY-MM-DD
    title       TEXT,
    source_url  TEXT UNIQUE,
    local_path  TEXT,
    fetched_at  TEXT,
    n_entries   INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS entries (
    id            INTEGER PRIMARY KEY,
    list_id       INTEGER REFERENCES lists(id) ON DELETE CASCADE,
    court_id      TEXT,
    list_date     TEXT,
    court_room    TEXT,             -- e.g. "COURT NO. 11", "CHIEF JUSTICE'S COURT"
    bench         TEXT,             -- judges' names
    sitting_time  TEXT,
    section       TEXT,             -- e.g. "REGULAR HEARING", "SUPPLEMENTARY LIST"
    item_no       TEXT,
    case_no       TEXT,             -- as printed, e.g. "W.P.(C) 1234/2025"
    case_no_norm  TEXT,             -- normalised for matching, e.g. "WPC1234/2025"
    parties       TEXT,
    advocates     TEXT,
    raw_text      TEXT,
    page_no       INTEGER,
    vc_link       TEXT              -- video-conference link printed for that court, if any
);
CREATE INDEX IF NOT EXISTS ix_entries_case ON entries(case_no_norm);
CREATE INDEX IF NOT EXISTS ix_entries_date ON entries(court_id, list_date);
CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5(
    raw_text, parties, advocates, bench, content='entries', content_rowid='id'
);
CREATE TRIGGER IF NOT EXISTS entries_ai AFTER INSERT ON entries BEGIN
  INSERT INTO entries_fts(rowid, raw_text, parties, advocates, bench)
  VALUES (new.id, new.raw_text, new.parties, new.advocates, new.bench);
END;
CREATE TRIGGER IF NOT EXISTS entries_ad AFTER DELETE ON entries BEGIN
  INSERT INTO entries_fts(entries_fts, rowid, raw_text, parties, advocates, bench)
  VALUES ('delete', old.id, old.raw_text, old.parties, old.advocates, old.bench);
END;
"""


@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def wipe_all():
    """Delete the database and any leftover PDFs. Called when the app starts and stops."""
    for p in (DB_PATH, DB_PATH.with_name(DB_PATH.name + "-wal"), DB_PATH.with_name(DB_PATH.name + "-shm"),
              DB_PATH.with_name(DB_PATH.name + "-journal")):
        try:
            p.unlink()
        except FileNotFoundError:
            pass
    for f in PDF_DIR.glob("*"):
        try:
            f.unlink()
        except OSError:
            pass


def init_db():
    with connect() as c:
        c.executescript(SCHEMA)
        # Databases created by an earlier version lack newer columns; add them.
        cols = {r["name"] for r in c.execute("PRAGMA table_info(entries)")}
        if "vc_link" not in cols:
            c.execute("ALTER TABLE entries ADD COLUMN vc_link TEXT")


def normalize_case_no(text: str) -> str:
    """'W.P.(C) No. 1234 of 2025' -> 'WPC1234/2025'. Makes different spellings comparable."""
    if not text:
        return ""
    t = text.upper()
    t = re.sub(r"\bNO\.?\s*", "", t)
    t = re.sub(r"\s+OF\s+", "/", t)
    t = re.sub(r"[^A-Z0-9/\-]", "", t)  # drop dots, brackets, spaces
    return t


def list_exists(source_url: str) -> bool:
    with connect() as c:
        return c.execute("SELECT 1 FROM lists WHERE source_url=?", (source_url,)).fetchone() is not None


def save_list(court_id, list_date, title, source_url, local_path, entries):
    """Insert (or replace) one PDF's worth of entries."""
    with connect() as c:
        c.execute("DELETE FROM lists WHERE source_url=?", (source_url,))
        cur = c.execute(
            "INSERT INTO lists(court_id, list_date, title, source_url, local_path, fetched_at, n_entries)"
            " VALUES (?,?,?,?,?,?,?)",
            (court_id, list_date, title, source_url, str(local_path),
             datetime.now().isoformat(timespec="seconds"), len(entries)),
        )
        list_id = cur.lastrowid
        for e in entries:
            c.execute(
                "INSERT INTO entries(list_id, court_id, list_date, court_room, bench, sitting_time,"
                " section, item_no, case_no, case_no_norm, parties, advocates, raw_text, page_no,"
                " vc_link) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (list_id, court_id, e.get("list_date") or list_date, e.get("court_room"),
                 e.get("bench"), e.get("sitting_time"), e.get("section"), e.get("item_no"),
                 e.get("case_no"),
                 # the parser supplies every case number in the item (main case + I.A.s)
                 e.get("case_no_norm") or normalize_case_no(e.get("case_no", "")),
                 e.get("parties"), e.get("advocates"), e.get("raw_text"), e.get("page_no"),
                 e.get("vc_link")),
            )
        return list_id


def _fts_query(words: str) -> str:
    """Turn free text into a safe FTS5 query: every word must appear (prefix match)."""
    tokens = re.findall(r"[A-Za-z0-9]+", words or "")
    return " ".join(f'"{t}"*' for t in tokens)


def search_entries(court_ids=None, date_from=None, date_to=None, case_number=None,
                   party=None, advocate=None, judge=None, court_room=None,
                   free_text=None, limit=30):
    sql = ["SELECT e.*, l.source_url, l.title AS list_title FROM entries e"
           " JOIN lists l ON l.id = e.list_id WHERE 1=1"]
    args = []
    if court_ids:
        ids = court_ids if isinstance(court_ids, list) else [court_ids]
        clauses = []
        for cid in ids:
            if cid.endswith("*"):  # e.g. "DIST-*" means all district courts
                clauses.append("e.court_id LIKE ?")
                args.append(cid[:-1] + "%")
            else:
                clauses.append("e.court_id = ?")
                args.append(cid)
        sql.append("AND (" + " OR ".join(clauses) + ")")
    if date_from:
        sql.append("AND e.list_date >= ?"); args.append(date_from)
    if date_to:
        sql.append("AND e.list_date <= ?"); args.append(date_to)
    if case_number:
        norm = normalize_case_no(case_number)
        # Match on number/year even if the case-type prefix is written differently.
        m = re.search(r"(\d+)(?:-\d+)?/(\d{4})", norm)
        # The case type (W.P.(C), CRL.M.C. ...) is printed in many styles, so we match on
        # number + year here and let Claude confirm the type from the returned case_no.
        if m:
            num, year = m.group(1), m.group(2)
            # matches "...1234/2025" and the start of a range "...1234-1240/2025"
            sql.append("AND ((' ' || e.case_no_norm) GLOB ? OR (' ' || e.case_no_norm) GLOB ?)")
            args += [f"*[^0-9]{num}/{year}*", f"*[^0-9]{num}-[0-9]*/{year}*"]
        else:
            sql.append("AND e.case_no_norm LIKE ?"); args.append(f"%{norm}%")
    if court_room:
        num = re.sub(r"\D", "", court_room)
        if num:
            # "5" matches "COURT NO. 5" and "COURT ROOM R-5, ..." but not "COURT NO. 15"
            sql.append("AND (' ' || e.court_room || ' ') GLOB ?")
            args.append(f"*[^0-9]{num}[^0-9]*")
        else:
            sql.append("AND e.court_room LIKE ?"); args.append(f"%{court_room.upper()}%")
    # Cause-list PDFs print party and advocate names in side-by-side columns that merge
    # when the text is extracted, so party/advocate names are searched across the whole
    # entry (high recall); Claude then reads the returned text to confirm the role.
    for val in (party, advocate):
        q = _fts_query(val)
        if q:
            sql.append("AND e.id IN (SELECT rowid FROM entries_fts WHERE entries_fts MATCH ?)")
            args.append(q)
    if judge:
        q = _fts_query(judge)
        if q:
            sql.append("AND e.id IN (SELECT rowid FROM entries_fts WHERE bench MATCH ?)")
            args.append(q)
    if free_text:
        q = _fts_query(free_text)
        if q:
            sql.append("AND e.id IN (SELECT rowid FROM entries_fts WHERE entries_fts MATCH ?)")
            args.append(q)
    sql.append("ORDER BY e.list_date DESC, e.court_id, e.court_room, CAST(e.item_no AS INTEGER) LIMIT ?")
    args.append(limit)
    with connect() as c:
        return [dict(r) for r in c.execute(" ".join(sql), args).fetchall()]


def lists_available(court_id=None, date=None):
    sql = "SELECT court_id, list_date, title, source_url, n_entries, fetched_at FROM lists WHERE 1=1"
    args = []
    if court_id:
        sql += " AND court_id LIKE ?"; args.append(court_id.replace("*", "%"))
    if date:
        sql += " AND list_date = ?"; args.append(date)
    sql += " ORDER BY list_date DESC, court_id LIMIT 100"
    with connect() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def benches_on(court_id, date):
    """Which court rooms/benches sit on a date (useful for 'who is sitting in Court 5?')."""
    with connect() as c:
        rows = c.execute(
            "SELECT court_room, bench, sitting_time, MAX(vc_link) AS vc_link, COUNT(*) AS n_items FROM entries"
            " WHERE court_id LIKE ? AND list_date = ? GROUP BY court_room, bench ORDER BY court_room",
            (court_id.replace("*", "%"), date),
        ).fetchall()
        return [dict(r) for r in rows]
