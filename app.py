"""
app.py — the web app (Streamlit). Two modes:
  Cause lists       find listings in SC, Delhi HC and Delhi district court cause lists
  Legal assistant   research and drafting help with live web access and document reading

Start it with:
    streamlit run app.py
Then open http://localhost:8501 in your browser.
"""
import atexit
import html
import re
from datetime import date
from pathlib import Path

import streamlit as st

import db
import fetcher
from assistant import STATUS_LABELS, CauseListAssistant
from config import (AI_PROVIDER, ALL_SOURCES, APP_NAME, CLAUDE_MODEL, GEMINI_MODEL, PDF_DIR,
                    SOURCES_BY_ID, active_api_key)
from theme import css

st.set_page_config(page_title=APP_NAME, page_icon="⚖️", layout="wide",
                   initial_sidebar_state="expanded")


@st.cache_resource  # runs once each time the app (server) starts, not on every click
def fresh_start():
    """Privacy: start with an empty database and wipe it again when the app stops."""
    db.wipe_all()
    db.init_db()
    atexit.register(db.wipe_all)
    return True


fresh_start()
db.init_db()

MODES = {"Cause lists": "causelist", "Legal assistant": "legal"}  # label -> internal key
MAX_FILE_MB = 20
MIME_BY_EXT = {"pdf": "application/pdf", "txt": "text/plain", "md": "text/plain",
               "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}

EXAMPLES = {
    "causelist": [
        "Is W.P.(C) 1234/2025 listed in the Delhi High Court tomorrow?",
        "What is listed before JR court 8 today, and what's the VC link?",
        "Kal Supreme Court mein court no. 5 mein kaun baithega?",
        "Show all matters of Union of India before the CJI's court today",
    ],
    "legal": [
        "Recent Supreme Court rulings on anticipatory bail under Section 482 BNSS",
        "Draft a legal notice for cheque dishonour under Section 138 NI Act",
        "Limitation for a commercial recovery suit in Delhi, and is pre-institution mediation mandatory?",
        "What changed in the DPDP Rules, and when do the obligations take effect?",
    ],
}
INTROS = {
    "causelist": "Ask about any listing in the Supreme Court, the Delhi High Court or the Delhi "
                 "district courts: by case number, party, advocate, judge, court room or date. "
                 "Answers come only from the official cause lists, with the PDF and page.",
    "legal": ("Ask a legal question, get a draft, or attach a judgment, order or contract to "
              "review. The assistant checks current sources on the web and lists the links it used."
              if AI_PROVIDER == "claude" else
              "Ask a legal question, get a draft, or attach a judgment, order or contract to "
              "review. On Gemini it answers from its own knowledge, so verify anything time-sensitive."),
}

# ---------------- state ----------------
ss = st.session_state
ss.setdefault("dark", False)
ss.setdefault("chats", {"causelist": [], "legal": []})
ss.setdefault("assistants", {})

ss.setdefault("mode", "causelist")

# ---------------- appearance switch (top-right of the page), applied before anything else ----------------
with st.container(key="appearance"):
    st.toggle("Dark", key="dark")
st.markdown(css(ss.dark), unsafe_allow_html=True)

# Brand in the sidebar's top row, beside the close button (Streamlit's built-in logo slot).
# When the sidebar is closed, the small icon shows at the top-left instead.
ASSETS = Path(__file__).parent / "assets"
st.logo(str(ASSETS / ("logo_dark.svg" if ss.dark else "logo_light.svg")),
        icon_image=str(ASSETS / "logo_icon.svg"), size="large")


def pretty_model(name: str) -> str:
    """'gemini-3.8-flash' -> 'Gemini 3.8 Flash', 'claude-sonnet-5-5' -> 'Claude Sonnet 5.5'."""
    name = re.sub(r"(\d)-(\d)", r"\1.\2", name)
    return " ".join(w if w[:1].isdigit() else w.capitalize() for w in name.split("-"))


# ---------------- header ----------------
model_name = GEMINI_MODEL if AI_PROVIDER == "gemini" else CLAUDE_MODEL
web_on = AI_PROVIDER == "claude"
st.markdown(f"""
<div class="nd-hero">
  <div class="nd-icon" aria-hidden="true">⚖</div>
  <p class="nd-title">{APP_NAME}</p>
  <p class="nd-sub">Delhi cause lists and legal research.</p>
  <div class="nd-chips">
    <span class="nd-chip"><i class="nd-dot on"></i>{html.escape(pretty_model(model_name))}</span>
    <span class="nd-chip"><i class="nd-dot {'on' if web_on else 'off'}"></i>{'Web search on' if web_on else 'No web search'}</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ---------------- mode switch: an Apple-style segmented control ----------------
with st.container(key="mode_switch"):
    cols = st.columns(len(MODES), gap="small")
    for col, (label, key) in zip(cols, MODES.items()):
        if col.button(label, key=f"mode_{key}", use_container_width=True,
                      type="primary" if ss.mode == key else "secondary"):
            if ss.mode != key:
                ss.mode = key
                st.rerun()
mode = ss.mode


def group_label(text):
    st.markdown(f"<p class='nd-group-label'>{text}</p>", unsafe_allow_html=True)


# ---------------- sidebar: mode-specific tools, grouped like Settings ----------------
with st.sidebar:
    if mode == "causelist":
        group_label("Fetch cause lists")
        with st.container(border=True, key="grp_fetch"):
            court_options = {"Supreme Court": "SC", "Delhi High Court": "DHC",
                             "All Delhi district courts": "DIST-*"}
            court_options.update({s["name"]: s["id"] for s in ALL_SOURCES if s["id"].startswith("DIST-")})
            pick = st.selectbox("Court", list(court_options))
            day = st.date_input("Date", value=date.today(), format="DD/MM/YYYY")
            force = st.checkbox("Download again", value=False,
                                help="Picks up supplementary lists published later in the day.")
            fetch = st.button("Fetch", type="primary", use_container_width=True, key="fetch_btn")
        if fetch:
            with st.spinner("Downloading and reading the lists…"):
                results = fetcher.refresh(court_options[pick], day, force=force)
            ok = [r for r in results if "entries" in r]
            errs = [r for r in results if "error" in r]
            if ok:
                st.success(f"Loaded {len(ok)} list(s) with {sum(r['entries'] for r in ok)} cases.")
            else:
                st.info("No new lists for that date. Courts don't sit on Sundays and holidays, "
                        "and lists usually appear the evening before.")
            if errs:
                st.warning("Some downloads failed: " + "; ".join(e["error"][:80] for e in errs[:3]))
            if not ok and court_options[pick].startswith("DIST"):
                st.caption(SOURCES_BY_ID.get(court_options[pick], ALL_SOURCES[2]).get("manual_note", ""))

        group_label("Add a cause-list PDF")
        with st.container(border=True, key="grp_upload"):
            up_court = st.selectbox("From", [s["name"] for s in ALL_SOURCES],
                                    help="For district lists behind a CAPTCHA, or any list you have.")
            uploaded = st.file_uploader("Cause-list PDF", type=["pdf"], label_visibility="collapsed")
            add = st.button("Add", use_container_width=True, key="add_btn", disabled=uploaded is None)
        if uploaded and add:
            path = PDF_DIR / f"upload_{uploaded.name}"
            path.write_bytes(uploaded.getvalue())
            court_id = next(s["id"] for s in ALL_SOURCES if s["name"] == up_court)
            info = fetcher.ingest_pdf(court_id, path, f"upload://{uploaded.name}", f"Uploaded: {uploaded.name}")
            if info["entries"]:
                st.success(f"Added {info['entries']} cases (list date {info['date'] or 'not found'}).")
            else:
                st.error("No cases could be read from this PDF. If it is a scanned copy, it needs OCR first.")

        group_label("Loaded this session")
        with st.container(border=True, key="grp_lists"):
            lists = db.lists_available()
            if lists:
                rows = "".join(
                    f"<tr><td>{html.escape(l['court_id'])}</td><td>{html.escape(l['list_date'] or '—')}</td>"
                    f"<td class='n'>{l['n_entries']} cases</td></tr>" for l in lists[:25])
                st.markdown(f"<table class='nd-lists'>{rows}</table>", unsafe_allow_html=True)
            else:
                st.caption("Nothing yet. Fetch a list, or just ask and the assistant fetches it.")
    else:
        # Layout like Claude / ChatGPT. Saving chats isn't switched on yet (nothing is stored),
        # so the list shows only the conversation open right now.
        if st.button("＋  New conversation", use_container_width=True, key="new_chat"):
            ss.chats["legal"] = []
            st.rerun()
        group_label("Chats")
        legal_chat = ss.chats["legal"]
        if legal_chat:
            first = next((m["content"] for m in legal_chat if m["role"] == "user"), "New conversation")
            title = (first[:38] + "…") if len(first) > 38 else first
            st.markdown(f"<div class='nd-history'><div class='nd-hist-item active'>{html.escape(title)}</div></div>",
                        unsafe_allow_html=True)
        st.markdown("<p class='nd-hist-note'>Saved chats will appear here.</p>", unsafe_allow_html=True)

# ---------------- chat ----------------
if AI_PROVIDER not in ("gemini", "claude"):
    st.error("AI_PROVIDER in your .env file must be gemini or claude.")
    st.stop()
if not active_api_key():
    key_name = "GEMINI_API_KEY" if AI_PROVIDER == "gemini" else "ANTHROPIC_API_KEY"
    st.error(f"No API key found. Add {key_name} to your .env file, then restart the app.")
    st.stop()

if mode not in ss.assistants:
    ss.assistants[mode] = CauseListAssistant(mode=mode)
assistant = ss.assistants[mode]
chat = ss.chats[mode]


def render_sources(sources):
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        links = "".join(
            f"<a href='{html.escape(s['url'])}' target='_blank' rel='noopener'>"
            f"{html.escape(s['title'] or s['url'])}</a>"
            for s in sources)
        st.markdown(f"<div class='nd-sources'>{links}</div>", unsafe_allow_html=True)


if not chat and mode == "legal":
    st.markdown("<p class='nd-greeting'>How may I assist you, Counsel?</p>", unsafe_allow_html=True)
elif not chat:
    st.markdown(f"<p class='nd-intro'>{INTROS[mode]}</p>", unsafe_allow_html=True)
    with st.container(key="examples"):
        cols = st.columns(2)
        for i, ex in enumerate(EXAMPLES[mode]):
            if cols[i % 2].button(ex, key=f"ex_{mode}_{i}", use_container_width=True):
                ss.pending = ex
                st.rerun()

for m in chat:
    with st.chat_message(m["role"], avatar="⚖️" if m["role"] == "assistant" else None):
        st.markdown(m["content"])
        for f in m.get("files") or []:
            st.markdown(f"<span class='nd-file'>Attached: {html.escape(f['name'])}</span>", unsafe_allow_html=True)
        render_sources(m.get("sources"))

# Input: plain text for cause lists; text plus attachments for the legal assistant.
if mode == "legal":
    value = st.chat_input("Ask a legal question, or attach a document…",
                          accept_file="multiple", file_type=list(MIME_BY_EXT))
    text = value.text if value else None
    files = list(value.files) if value else []
else:
    text = st.chat_input("Ask about any cause list in Delhi…")
    files = []
text = text or ss.pop("pending", None)

if text or files:
    attached = []
    for f in files:
        data = f.getvalue()
        if len(data) > MAX_FILE_MB * 1024 * 1024:
            st.warning(f"{f.name} is larger than {MAX_FILE_MB} MB and was skipped.")
            continue
        ext = f.name.rsplit(".", 1)[-1].lower()
        attached.append({"name": f.name, "mime": MIME_BY_EXT.get(ext, f.type or "text/plain"), "data": data})

    user_msg = {"role": "user", "content": text or "Please review the attached document.", "files": attached}
    chat.append(user_msg)
    with st.chat_message("user"):
        st.markdown(user_msg["content"])
        for f in attached:
            st.markdown(f"<span class='nd-file'>Attached: {html.escape(f['name'])}</span>", unsafe_allow_html=True)

    with st.chat_message("assistant", avatar="⚖️"):
        status = st.status("Thinking…", expanded=False)

        def show_tool(name, args):
            label = STATUS_LABELS.get(name, name.replace("_", " ").capitalize())
            detail = args.get("query") or args.get("url") or args.get("case_number") or args.get("party") or ""
            status.update(label=f"{label}…")
            status.write(f"{label}: {detail}" if detail else label)

        try:
            result = assistant.ask(chat, on_tool=show_tool)
        except Exception as e:
            result = {"text": f"Something went wrong: {e}", "sources": []}
        status.update(label="Done", state="complete")
        st.markdown(result["text"])
        render_sources(result.get("sources"))
    chat.append({"role": "assistant", "content": result["text"], "sources": result.get("sources", [])})


# ---------------- footer: pinned under the chat bar ----------------
FOOTER = """
<div class="nd-footer">
  <p>© 2026 [Unknown]. All Rights Reserved by <strong>RIMARK</strong></p>
  <p>Designed and Developed by <strong>GOD's WILL</strong>.</p>
  <p class="fine">All rights to the application’s original code, design, and content belong to their
  respective owners. Unauthorized copying, reproduction, or redistribution is prohibited.</p>
</div>
"""
# Streamlit's bottom area, where the chat bar lives: official name `st.bottom` in newer
# versions, `st._bottom` in older ones. Check the new name first so no warning appears.
if hasattr(st, "bottom"):
    bottom = st.bottom
elif "_bottom" in dir(st):
    bottom = st._bottom
else:  # neither exists: show the footer at the end of the page
    bottom = st.container()
with bottom:
    st.markdown(FOOTER, unsafe_allow_html=True)