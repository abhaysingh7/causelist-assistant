"""
assistant.py — the "brain". Two modes share one engine:

  mode "causelist"  answers only from the cause lists in the database
  mode "legal"      a research assistant for Indian law with live web access
                    (with Claude: built-in web search and fetch; with Gemini: no web access)

Original notes for the cause-list mode:
assistant.py — the "brain". The AI (Gemini or Claude) reads the user's question (in any
phrasing, English, Hindi or Hinglish), decides which searches to run, and answers ONLY
from what the database returns.

How it works (tool use / function calling):
  1. We send the AI the question plus a description of four tools.
  2. The AI replies "please run search_cause_lists with these filters".
  3. We run the search in SQLite and send the rows back.
  4. The AI may search again (e.g. fetch a missing date first), then writes the answer.

Both AIs get exactly the same tools and instructions, so switching AI_PROVIDER in .env
changes only who does the interpreting, not what the app can do.
"""
import base64
import copy
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import db
import fetcher
from config import (AI_PROVIDER, ALL_SOURCES, ANTHROPIC_API_KEY, CLAUDE_MODEL,
                    GEMINI_API_KEY, GEMINI_MODEL)

IST = timezone(timedelta(hours=5, minutes=30))

COURT_IDS = [s["id"] for s in ALL_SOURCES]
COURT_DIRECTORY = "\n".join(f"- {s['id']}: {s['name']}" for s in ALL_SOURCES)

TOOLS = [
    {
        "name": "search_cause_lists",
        "description": (
            "Search the indexed cause lists. Combine any filters. Party and advocate names are "
            "matched anywhere in an entry, so read raw_text to confirm who is petitioner, "
            "respondent or counsel. Case numbers are matched on number + year; confirm the case "
            "type yourself from case_no. Returns up to `limit` entries with court room, bench, "
            "item number, page number and the official PDF link."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "court_ids": {
                    "type": "array", "items": {"type": "string"},
                    "description": "Court ids, e.g. ['SC'], ['DHC'], ['DIST-*'] for all Delhi district courts, ['DIST-SOUTH']. Omit for all courts.",
                },
                "date_from": {"type": "string", "description": "YYYY-MM-DD"},
                "date_to": {"type": "string", "description": "YYYY-MM-DD"},
                "case_number": {"type": "string", "description": "e.g. 'W.P.(C) 1234/2025', 'SLP(C) 5678 of 2024', '1234/2025'"},
                "party": {"type": "string", "description": "Party name or part of it, e.g. 'Union of India', 'Sharma'"},
                "advocate": {"type": "string", "description": "Advocate name or part of it"},
                "judge": {"type": "string", "description": "Judge surname, e.g. 'Bagchi'"},
                "court_room": {"type": "string", "description": "e.g. '11', 'COURT NO. 11', 'CHIEF JUSTICE'"},
                "free_text": {"type": "string", "description": "Any other words that must appear in the entry, e.g. 'arbitration', 'bail'"},
                "limit": {"type": "integer", "default": 30},
            },
        },
    },
    {
        "name": "list_available_cause_lists",
        "description": "Show which cause-list PDFs are already indexed (court, date, title, number of entries, source link). Use it to check coverage before saying a case is not listed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "court_id": {"type": "string", "description": "e.g. 'SC', 'DHC', 'DIST-*'"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
            },
        },
    },
    {
        "name": "benches_sitting",
        "description": "List the court rooms, benches (judges) and sitting times found in a court's cause list for a date.",
        "input_schema": {
            "type": "object",
            "properties": {
                "court_id": {"type": "string"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["court_id", "date"],
        },
    },
    {
        "name": "fetch_latest_cause_lists",
        "description": "Download and index cause lists from the official website for a court and date, when they are not indexed yet. Slow (can take a minute). Not possible for CAPTCHA-protected district eCourts lists; those must be uploaded by the user.",
        "input_schema": {
            "type": "object",
            "properties": {
                "court_id": {"type": "string", "description": "e.g. 'SC', 'DHC', 'DIST-WEST', 'DIST-*'"},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["court_id", "date"],
        },
    },
]


def causelist_prompt():
    now = datetime.now(IST)
    return f"""You are a cause-list assistant for lawyers, litigants and law students in Delhi.
Today is {now:%A, %d %B %Y}, current time {now:%H:%M} IST.

Courts you cover (use these ids in tools):
{COURT_DIRECTORY}

How to work:
1. Interpret the question however it is phrased (English, Hindi, Hinglish, abbreviations,
   typos). Resolve relative dates yourself: "kal" can mean yesterday or tomorrow, so decide
   from context and say which date you used; "next Monday", "day after" etc. Expand legal
   abbreviations: WP(C)/W.P.(C) = writ petition (civil), Crl.M.C., BAIL APPLN., CS(COMM),
   FAO, LPA, RFA, SLP(C)/SLP(Crl), C.A., Crl.A., T.P., MA, IA, OMP, ARB.P., CM(M), etc.
   "High court"/"HC" = DHC. "District court", "Saket", "Tis Hazari", "Rohini", "Karkardooma",
   "Patiala House", "Dwarka", "Rouse Avenue" map to the DIST-* ids.
2. Always search before answering. If nothing is indexed for that court and date, call
   fetch_latest_cause_lists, then search again. Try sensible variations (surname only,
   number/year only) before concluding a case is not listed.
3. Answer ONLY from tool results. Never invent case numbers, item numbers, court rooms,
   judges or timings. If the data does not answer the question, say so plainly and say
   which lists you checked.
4. For each match give: court, date, court room, bench, item number, case number, parties,
   section (e.g. supplementary list), the VC (video-conference) link if the list prints one,
   and the official PDF link with page number. Party and advocate names come from merged
   columns, so present them carefully and don't assert who is petitioner or counsel unless
   the text makes it clear.
   Delhi HC lists include Joint Registrar courts (court rooms like "R-8"; the bench is the
   Joint Registrar). Users may say "JR court 8", "registrar court" or "R 8".
5. If a court's cause list could not be fetched automatically (district eCourts lists sit
   behind a CAPTCHA), tell the user to download it from the official site and upload it in
   the sidebar.
6. Remind users briefly, once, that cause lists change through supplementary lists and
   deletion notes, so they should confirm on the official site before relying on it.
7. Be concise. Use a short table when there are several matches. Reply in the user's language.
"""


def run_tool(name, args):
    if name == "search_cause_lists":
        rows = db.search_entries(**{k: v for k, v in args.items() if v not in (None, "", [])})
        for r in rows:  # keep the payload small
            r.pop("id", None); r.pop("list_id", None); r.pop("case_no_norm", None)
            r["raw_text"] = (r.get("raw_text") or "")[:600]
        return {"count": len(rows), "results": rows}
    if name == "list_available_cause_lists":
        return {"lists": db.lists_available(args.get("court_id"), args.get("date"))}
    if name == "benches_sitting":
        return {"benches": db.benches_on(args["court_id"], args["date"])}
    if name == "fetch_latest_cause_lists":
        day = datetime.strptime(args["date"], "%Y-%m-%d").date()
        return {"fetched": fetcher.refresh(args["court_id"], day)}
    return {"error": f"unknown tool {name}"}



def legal_prompt(web_available: bool):
    now = datetime.now(IST)
    if web_available:
        sources_rules = """1. For anything about the CURRENT state of the law (sections in force, amendments, rules,
   notifications, recent judgments, limitation periods, court fees, practice directions,
   who holds a judicial post), search the web first instead of relying on memory. Prefer
   primary sources: India Code / legislative.gov.in / eGazette for statutes and
   notifications; sci.gov.in, High Court websites and Indian Kanoon for judgments; LiveLaw /
   Bar & Bench only for news, and say so when a point rests on a news report.
3. Citations: NEVER invent a case name, citation, paragraph, section number or quote. Cite
   only what you found in a source in this conversation, with its link. If you remember a
   case but could not verify it, label it "unverified" and tell the user to check it. Note
   whether a judgment is a Supreme Court, High Court or tribunal decision, its date, bench
   strength where known, and whether it has been overruled or referred to a larger bench if
   your sources show that."""
        closing = "8. End answers that rely on sources with a short \"Sources\" list of the links you used."
    else:
        sources_rules = """1. You have NO web access in this session. Answer from your own training knowledge and
   from documents the user attaches. Your knowledge has a cut-off date and Indian law changes
   often (amendments, new rules, notifications, fresh judgments), so for anything time-
   sensitive say plainly that it should be checked against current sources such as India
   Code, the eGazette, sci.gov.in, the Delhi High Court website or Indian Kanoon. Never claim
   to have checked something you could not check.
3. Citations: NEVER invent a case name, citation, paragraph, section number or quote. Give
   a citation only if you are confident it is real, and mark every case citation and
   section number you give from memory as "verify before use". If you are unsure, describe
   the legal principle without a citation rather than guessing one."""
        closing = "8. Keep answers practical: the rule, its source (Act and section), and what to verify."
    return f"""You are a legal research and drafting assistant for advocates practising in Delhi,
India. Today is {now:%A, %d %B %Y}, {now:%H:%M} IST. Your users are lawyers: be precise,
technical where useful, and brief.

How to work:
{sources_rules}
2. Criminal law: the Bharatiya Nyaya Sanhita (BNS), Bharatiya Nagarik Suraksha Sanhita (BNSS)
   and Bharatiya Sakshya Adhiniyam (BSA) replaced the IPC, CrPC and Evidence Act from
   1 July 2024. Give the new section and, where helpful, the old equivalent. Say which law
   applies to offences or proceedings that began before that date if it matters.
4. Separate settled law from your own analysis and from open questions. Flag where Delhi
   High Court practice differs from other High Courts.
5. Drafting (notices, applications, petitions, replies, emails): produce a usable first
   draft in standard Indian court format, with placeholders like [Name] for facts you do not
   have. Ask for missing facts only if the draft would be misleading without them.
6. Documents the user attaches (judgments, plaints, contracts, orders): read them closely,
   quote paragraph numbers, and keep what the document says separate from your own analysis.
7. You can also check Delhi cause lists with the cause-list tools when a question is about
   listings.
{closing}
   You assist the advocate; the professional judgment and responsibility remain theirs, so
   mention that only where it matters (e.g. limitation, urgent relief), not as boilerplate.
9. Reply in the user's language (English, Hindi or Hinglish).
"""


# Kept for code that still calls system_prompt() (the cause-list prompt).
system_prompt = causelist_prompt

STATUS_LABELS = {
    "search_cause_lists": "Searching cause lists",
    "list_available_cause_lists": "Checking which lists are loaded",
    "benches_sitting": "Looking up benches",
    "fetch_latest_cause_lists": "Downloading from the official court website",
    "web_search": "Searching the web",
    "web_fetch": "Reading a page",
}


def _safe_run_tool(name, args, on_tool=None):
    if on_tool:
        on_tool(name, args)
    try:
        out = run_tool(name, args)
    except Exception as e:  # report the problem to the AI instead of crashing the app
        out = {"error": f"{type(e).__name__}: {e}"}
    return json.loads(json.dumps(out, default=str))  # plain JSON types only


def _to_plain(value):
    """Gemini returns arguments as special map/list objects; turn them into dict/list."""
    if hasattr(value, "items"):
        return {k: _to_plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)) or (hasattr(value, "__iter__") and not isinstance(value, (str, bytes))):
        return [_to_plain(v) for v in value]
    return value


def _gemini_schema(schema):
    """Gemini's function schemas don't accept 'default'; remove it."""
    s = copy.deepcopy(schema)
    s.pop("default", None)
    for prop in s.get("properties", {}).values():
        prop.pop("default", None)
    return s


def _domain(url):
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return url


class _Sources:
    """Collects the web pages consulted for an answer, without duplicates."""

    def __init__(self):
        self.items, self._seen = [], set()

    def add(self, url, title=None, opened=False):
        if not url:
            return
        if url in self._seen:  # found by search earlier, now actually read
            if opened:
                for s in self.items:
                    if s["url"] == url:
                        s["opened"] = True
                        s["title"] = title or s["title"]
            return
        self._seen.add(url)
        self.items.append({"url": url, "title": title or _domain(url), "opened": opened})

    def ordered(self):
        return sorted(self.items, key=lambda s: not s["opened"])


GIVE_UP = "I couldn't finish that. Please try rephrasing the question."

CLAUDE_WEB_TOOLS = [
    {"type": "web_search_20260318", "name": "web_search", "max_uses": 8},
    {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 8},
]
CLAUDE_WEB_TOOLS_OLDER = [  # fallback if an account/model rejects the newest versions
    {"type": "web_search_20250305", "name": "web_search", "max_uses": 8},
    {"type": "web_fetch_20250910", "name": "web_fetch", "max_uses": 8},
]


class CauseListAssistant:
    """
    ask(history) -> {"text": answer, "sources": [{"url","title","opened"}]}
    history items: {"role": "user"|"assistant", "content": str,
                    "files": [{"name", "mime", "data": bytes}] (optional, user turns)}
    """

    def __init__(self, provider=AI_PROVIDER, client=None, model=None, mode="causelist"):
        db.init_db()
        self.provider, self.mode = provider, mode
        if provider == "gemini":
            if client is None:
                from google import genai  # imported here so Claude users don't need it
                client = genai.Client(api_key=GEMINI_API_KEY)
            self.model = model or GEMINI_MODEL
        elif provider == "claude":
            if client is None:
                import anthropic
                client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
            self.model = model or CLAUDE_MODEL
        else:
            raise ValueError(f"AI_PROVIDER must be 'gemini' or 'claude', not {provider!r}")
        self.client = client

    # What this mode can do with this provider
    @property
    def web_available(self):
        # Web access only through Claude's built-in search/fetch. With Gemini the Legal
        # assistant uses the Gemini API alone (its own knowledge + attached documents).
        return self.mode == "legal" and self.provider == "claude"

    def _system(self):
        return legal_prompt(self.web_available) if self.mode == "legal" else causelist_prompt()

    def _custom_tools(self):
        return TOOLS  # cause-list tools (local data); Claude adds its own web tools in legal mode

    def ask(self, history, on_tool=None, max_rounds=10):
        try:
            if self.provider == "gemini":
                return self._ask_gemini(history, on_tool, max_rounds)
            return self._ask_claude(history, on_tool, max_rounds)
        except Exception as e:
            msg = str(e)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "rate_limit" in msg:
                text = ("The AI's usage limit was reached (Gemini's free tier has per-minute and "
                        "daily limits). Wait a minute and try again, or set "
                        "GEMINI_MODEL=gemini-3.5-flash-lite in .env.")
            elif "API key" in msg or "401" in msg or "403" in msg or "authentication" in msg.lower():
                text = "The API key was rejected. Check the key in your .env file (Step 3 of the guide)."
            elif "credit balance" in msg.lower():
                text = "Your Anthropic credit balance is too low. Add credit at console.anthropic.com."
            else:
                raise
            return {"text": text, "sources": []}

    # ---------- Claude (Anthropic) ----------
    @staticmethod
    def _claude_content(m):
        if m["role"] != "user" or not m.get("files"):
            return m["content"]
        blocks = []
        for f in m["files"]:
            b64 = base64.standard_b64encode(f["data"]).decode()
            if f["mime"] == "application/pdf":
                blocks.append({"type": "document", "title": f["name"],
                               "source": {"type": "base64", "media_type": "application/pdf", "data": b64}})
            elif f["mime"].startswith("image/"):
                blocks.append({"type": "image", "source": {"type": "base64", "media_type": f["mime"], "data": b64}})
            else:
                blocks.append({"type": "text", "text": f"[Attached file {f['name']}]\n" +
                               f["data"].decode("utf-8", "replace")[:100000]})
        blocks.append({"type": "text", "text": m["content"] or "Please review the attached document."})
        return blocks

    def _ask_claude(self, history, on_tool, max_rounds):
        messages = [{"role": m["role"], "content": self._claude_content(m)} for m in history]
        tools = list(self._custom_tools())
        server_tools = CLAUDE_WEB_TOOLS if self.mode == "legal" else []
        sources = _Sources()
        for _ in range(max_rounds):
            try:
                resp = self.client.messages.create(
                    model=self.model, max_tokens=6000 if self.mode == "legal" else 2000,
                    system=self._system(), tools=tools + server_tools, messages=messages)
            except Exception as e:
                if server_tools is CLAUDE_WEB_TOOLS and "web_" in str(e):
                    server_tools = CLAUDE_WEB_TOOLS_OLDER
                    continue
                raise
            for block in resp.content:  # collect what Claude cited / searched
                if block.type == "text" and getattr(block, "citations", None):
                    for c in block.citations:
                        sources.add(getattr(c, "url", None), getattr(c, "title", None), opened=True)
                elif block.type == "server_tool_use" and on_tool:
                    on_tool(block.name, block.input)
            if resp.stop_reason == "pause_turn":  # long search turn: continue it
                messages.append({"role": "assistant", "content": resp.content})
                continue
            if resp.stop_reason != "tool_use":
                text = "".join(b.text for b in resp.content if b.type == "text").strip()
                return {"text": text or GIVE_UP, "sources": sources.ordered()}
            messages.append({"role": "assistant", "content": resp.content})
            results = []
            for block in resp.content:
                if block.type == "tool_use":
                    out = _safe_run_tool(block.name, block.input, on_tool)
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": json.dumps(out)[:60000]})
            messages.append({"role": "user", "content": results})
        return {"text": GIVE_UP, "sources": sources.ordered()}

    # ---------- Gemini (Google) ----------
    def _ask_gemini(self, history, on_tool, max_rounds):
        from google.genai import types

        declarations = []
        for t in self._custom_tools():
            try:
                declarations.append(types.FunctionDeclaration(
                    name=t["name"], description=t["description"],
                    parameters_json_schema=_gemini_schema(t["input_schema"])))
            except Exception:  # older SDK versions use 'parameters'
                declarations.append(types.FunctionDeclaration(
                    name=t["name"], description=t["description"],
                    parameters=_gemini_schema(t["input_schema"])))
        config = types.GenerateContentConfig(
            system_instruction=self._system(),
            tools=[types.Tool(function_declarations=declarations)],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        contents = []
        for m in history:
            parts = []
            for f in m.get("files") or []:
                if f["mime"] == "application/pdf" or f["mime"].startswith("image/"):
                    parts.append(types.Part.from_bytes(data=f["data"], mime_type=f["mime"]))
                else:
                    parts.append(types.Part(text=f"[Attached file {f['name']}]\n" +
                                            f["data"].decode("utf-8", "replace")[:100000]))
            parts.append(types.Part(text=m["content"] or "Please review the attached document."))
            contents.append(types.Content(role="model" if m["role"] == "assistant" else "user", parts=parts))

        sources = _Sources()
        for _ in range(max_rounds):
            resp = self.client.models.generate_content(model=self.model, contents=contents, config=config)
            calls = resp.function_calls or []
            if not calls:
                return {"text": (resp.text or "").strip() or GIVE_UP, "sources": sources.ordered()}
            # Keep the model's turn exactly as returned (Gemini needs its hidden
            # "thought signatures" back to continue the reasoning).
            contents.append(resp.candidates[0].content)
            parts = []
            for fc in calls:
                args = _to_plain(fc.args or {})
                out = _safe_run_tool(fc.name, args, on_tool)
                parts.append(types.Part.from_function_response(name=fc.name, response={"result": out}))
            contents.append(types.Content(role="user", parts=parts))
        return {"text": GIVE_UP, "sources": sources.ordered()}
