# Nyaya Desk — Delhi cause lists and legal research

An AI app for Delhi advocates with two modes:

- **Cause lists:** collects cause lists from the **Supreme Court of India**, the **High Court of Delhi** and the **11 Delhi district courts**, and answers questions asked in any phrasing — English, Hindi or Hinglish, with abbreviations and relative dates ("kal", "next Monday"). Answers come only from the official lists, with the PDF link, page and VC link.
- **Legal assistant:** research and drafting help. It explains the law, drafts notices and applications, and reviews documents you attach (PDF, image or text). On Gemini it works from the AI's own knowledge; switch to Claude and it also searches the web and lists the links it used.

It runs on Gemini (free) or Claude (paid); one line in `.env` switches between them. There is a light and a dark theme (toggle at the top of the sidebar).

Full step-by-step setup guide, written for beginners. Follow the steps in order; each one ends with a check so you know it worked.

---

## How the app works

```
 Official court websites ──► fetcher.py ──► parser.py ──► db.py (SQLite file)
   (PDF cause lists)        downloads PDFs   reads each      stores one row
                                             case entry      per listed case
                                                                  │
 User types a question ──► app.py (web chat) ──► assistant.py ◄───┘
                                                 the AI decides which searches to run,
                                                 reads the results, answers with the
                                                 official PDF link and page number
```

The key design choice: **The AI never answers from memory.** It can only search the database you built from official PDFs, and it must cite the PDF. That is what makes the answers accurate and checkable.

| File | What it does |
|---|---|
| `config.py` | Every setting and court web address. Edit here if a court changes its website. |
| `fetcher.py` | Downloads cause-list PDFs from court websites, politely. |
| `parser.py` | Reads a PDF and splits it into cases: court room, bench, item no., case no., parties. |
| `db.py` | Stores and searches the cases (SQLite with full-text search). |
| `assistant.py` | Connects the AI (Gemini or Claude) to the database through four "tools". |
| `app.py` | The web app: both modes, sidebar, chat. |
| `theme.py` | The look: light and dark themes. |
| `tests/make_sample_pdf.py` | Makes a fake cause list so you can test without internet. |

### What each court allows

| Court | How lists are obtained | Automatic? |
|---|---|---|
| Supreme Court | Daily PDFs at predictable addresses (`api.sci.gov.in/jonew/cl/<date>/F_J_1.pdf`) | Yes |
| Delhi High Court | Cause-list page links to PDFs (main, supplementary, advance, pronouncements) | Yes |
| District courts — bail lists, MM lists, notices | Posted as PDFs on each district's documents page | Yes |
| District courts — case-wise daily lists | eCourts cause-list page with a **CAPTCHA** | **No — upload** |

The app never bypasses CAPTCHAs. Courts put them there deliberately, and getting around them could breach the site's terms of use and the IT Act, which is not something a law student's project should do. For those lists the user downloads the PDF from the official page and uploads it in the sidebar; the app then reads it like any other list. Step 11 lists lawful ways to get fuller district coverage.

---

## Step 1 — Install Python and VS Code (20 min)

1. Go to **python.org/downloads** and install Python 3.10 or newer.
   - **Windows:** on the first installer screen, tick **"Add python.exe to PATH"**. This matters.
2. Install **Visual Studio Code** from code.visualstudio.com (a free editor to open the files).
3. Open a terminal:
   - Windows: press Start, type **PowerShell**, open it.
   - Mac: press Cmd+Space, type **Terminal**, open it.

✅ **Check:** type `python --version` (Mac: `python3 --version`) and press Enter. You should see `Python 3.10.x` or higher.

> On Mac, use `python3` and `pip3` wherever this guide says `python` and `pip`.

---

## Step 2 — Set up the project folder (10 min)

1. Unzip `causelist-assistant.zip` somewhere easy, e.g. `Documents\causelist-assistant`.
2. In the terminal, go into the folder:
   ```
   cd Documents\causelist-assistant
   ```
   (Mac: `cd ~/Documents/causelist-assistant`)
3. Create a **virtual environment** — a private box for this project's packages, so they don't clash with anything else on your laptop:
   ```
   python -m venv .venv
   ```
4. Switch it on (do this every time you open a new terminal for the project):
   - Windows: `.venv\Scripts\activate`
     (If you get a red "running scripts is disabled" error, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, type `Y`, then try again.)
   - Mac: `source .venv/bin/activate`
5. Install the packages:
   ```
   pip install -r requirements.txt
   ```

✅ **Check:** your terminal line now starts with `(.venv)`, and the install ends without red errors.

---

## Step 3 — Get an AI key: Gemini now (free), Claude later (10 min)

The app works with either AI. One line in `.env` picks which: `AI_PROVIDER=gemini` or `AI_PROVIDER=claude`. Both get the same tools and instructions; only the interpreting changes.

**Gemini (free, use this first)**
1. Go to **aistudio.google.com** and sign in with a Google account.
2. Click **Get API key → Create API key**, and copy it.
3. In the project folder, copy the template to a new file named exactly `.env`:
   - Mac: `cp .env.example .env`
   - Windows: `copy .env.example .env`
4. Open `.env` in VS Code. Keep `AI_PROVIDER=gemini` and paste your key after `GEMINI_API_KEY=` (no quotes, no spaces). Save.

About the free tier: it has per-minute and daily limits. If the app says the limit was reached, wait a minute, or switch to the lighter model by removing the `#` before `GEMINI_MODEL=gemini-3.5-flash-lite`. On the free tier Google may use your prompts to improve its products. Cause lists are public, but don't type private client details into the chat.

**What the Legal assistant can do on each AI**
On Gemini it uses the Gemini API only: it answers from the AI's own knowledge and the documents you attach, with no web access. That knowledge has a cut-off date, so check anything time-sensitive (recent amendments, notifications, fresh judgments). On Claude it also searches and reads the web, and lists the links it used (Anthropic charges per search on top of normal usage).

**Claude (paid, switch when ready)**
1. Go to **console.anthropic.com**, add a little credit under **Billing**, and set a **monthly spend limit**.
2. Optional but tidy: create a separate **Workspace** for this project and make the key inside it, so the key can only spend from that workspace's budget.
3. **API Keys → Create Key**, copy it (starts with `sk-ant-`).
4. In `.env`, paste it after `ANTHROPIC_API_KEY=` and change the first line to `AI_PROVIDER=claude`. Save, then stop the app (Ctrl+C) and start it again.

⚠️ **Never share `.env` or upload it to GitHub.** It's listed in `.gitignore`, so Git skips it.

✅ **Check:** `.env` exists, and the key for your chosen AI is filled in. The app's subtitle shows which AI is active.

---

## Using the two modes

Switch modes with the tabs under the title.

**Cause lists.** The sidebar fetches lists from court websites or takes a PDF you upload. Ask things like "Is CS(OS) 154/2024 listed on 17 October?", "What is before JR court 8 today and what's the VC link?", or "Kal court no. 5 mein kaun baithega?".

**Legal assistant.** Ask research questions ("Recent Supreme Court rulings on anticipatory bail under Section 482 BNSS"), ask for drafts ("Draft a legal notice under Section 138 NI Act"), or click the paperclip in the chat box to attach a judgment, order or contract and ask about it. On Claude, open **Sources** under each answer to see the links it relied on.

Good practice with the Legal assistant:
- **Verify every citation** before using it. The assistant is told never to invent cases and to label anything it couldn't verify, but AI can still make mistakes.
- **Confidential documents:** on Gemini's free tier, Google may use what you send to improve its products. Don't attach client documents there. Claude's API does not train on your data by default.
- Each mode keeps its own conversation. **Start a new conversation** in the sidebar clears the current one.

---

## What the app keeps (and doesn't)

- **Cause lists:** fetched or uploaded lists are kept only while the app is running. The database is wiped every time the app starts and again when you stop it (Ctrl+C). Each downloaded PDF is deleted as soon as it has been read; only the cases and the official link are kept, for that session.
- **Chats:** never saved. They disappear when you refresh the page or restart the app. Attached documents are held in memory for the conversation only and never written to disk.
- **The AI provider** (Google or Anthropic) receives what you type and attach in order to answer. Their own data policies apply to that; on Gemini's free tier, Google may use it to improve its products.

Because data is cleared on every restart, scheduled evening fetching (Step 9) has no lasting effect; fetch from the sidebar, or just ask and the assistant fetches what it needs.

---

## Step 4 — Verify the court web addresses (15 min)

Court websites change. Before relying on the fetcher, open each address from `config.py` in your browser once:

1. **Supreme Court:** open `https://www.sci.gov.in/cause-list/`, open any daily list, and look at the PDF's address bar. It should look like `https://api.sci.gov.in/jonew/cl/2026-10-19/M_J_1.pdf`. If the pattern differs, update `url_template` in `config.py`.
2. **Delhi High Court:** open `https://delhihighcourt.nic.in/web/cause-lists/cause-list` and confirm you see a table of PDF links.
3. **District courts:** open each `https://<name>.dcourts.gov.in/documents/` address in the `_DISTRICTS` list (e.g. `southdelhi`, `shahdara`). If one doesn't load, find the correct district site from **ecourts.gov.in → District Courts → Delhi**, and fix the subdomain in `config.py`.

**Your choice here:** if you want tribunals too (NCLT, NCLAT, ITAT, NGT, CAT, DRT — all have Delhi benches), find each one's cause-list page and add it under `TRIBUNALS` in `config.py`, following the commented example. If the page lists PDFs as links, it works with no code changes.

✅ **Check:** every address in `config.py` opens in your browser.

---

## Step 5 — Test offline with the sample list (5 min)

This proves the reading and searching work before you touch the internet.

```
python tests/make_sample_pdf.py
streamlit run app.py
```

Your browser opens `http://localhost:8501`. In the sidebar under **Upload a cause-list PDF**, choose *Supreme Court of India*, upload `tests/sample_sc_causelist.pdf`, and click **Add to database**. Then ask:

- `Is SLP 5678 of 2025 listed on 19 October 2026?`
- `Which matters is advocate Mehta appearing in?`
- `Who is sitting in court 5 on 19.10.2026?`
- `Union of India ke kitne matters hain?`

✅ **Check:** answers give the item number, court room and bench from the sample. (The sample's names are invented.) To stop the app, press **Ctrl+C** in the terminal.

---

## Step 6 — Fetch real cause lists (10 min)

Start the app again (`streamlit run app.py`). In the sidebar choose **Supreme Court**, pick a working day, and click **Fetch now**. Then try **Delhi High Court**.

Or fetch everything for today and tomorrow from the terminal:
```
python fetcher.py
```

Notes:
- Cause lists usually appear the previous evening. Weekends and court holidays have none.
- The Delhi HC "Sitting of Benches" list can be 15–20 MB; reading it takes a minute or two.
- You can also just ask the assistant — if a list isn't loaded, Claude fetches it itself.

✅ **Check:** the **Loaded lists** table in the sidebar shows rows with entry counts above zero.

If a court returns zero entries, see **Troubleshooting** below.

---

## Step 7 — Check the parser against real lists (1–2 hours, the most important step)

The parser was written and tested on a sample built in the Supreme Court's printed layout. Each court's real PDFs have their own quirks, so this step is where you and your teammate make it accurate.

1. Open one real PDF from the court's official website next to the app (the app deletes its own copy right after reading it).
2. Ask the assistant for 10 random cases from that PDF by case number. Compare item number, court room and bench.
3. Where something is wrong, the fix is usually one line in `parser.py`:

| Symptom | Where to fix |
|---|---|
| Entries count is 0 | The PDF may be scanned (image only) — see Troubleshooting. Otherwise `ITEM_START_RE` / `CASE_RE` don't match that court's numbering. |
| Wrong court room | Add that court's heading style to `COURT_ROOM_RE`. |
| Bench missing | Check the judge lines start with `HON'BLE`; adjust `BENCH_RE`. |
| Page headers mixed into parties | Add the repeated header text to `NOISE_RE`. |
| Wrong list date | Add the date phrasing to `DATE_PATTERNS`. |

4. Keep a simple accuracy table (cases checked vs correct, per court). It is useful evidence for your Data Science for Law project report.

✅ **Check:** at least 9 of 10 sampled cases are correct for SC and Delhi HC.

---

## Step 8 — Add district court lists by upload (ongoing)

1. Open the district's official cause-list page (in `config.py` as `official_page`, e.g. `https://southdelhi.dcourts.gov.in/cause-list/`).
2. Enter the CAPTCHA yourself, choose the court, and save or print the list as PDF.
3. Upload it in the app's sidebar, choosing the right district.

✅ **Check:** asking about a case from that list returns it.

---

## Step 9 — Fetch automatically every evening (15 min, optional)

**Your choice here:** pick one.

- **Windows Task Scheduler:** Create Basic Task → Daily → 8:00 PM → Start a program:
  - Program: `C:\...\causelist-assistant\.venv\Scripts\python.exe`
  - Arguments: `fetcher.py`
  - Start in: `C:\...\causelist-assistant`
- **Mac (cron):** run `crontab -e` and add
  `0 20 * * 1-6 cd ~/Documents/causelist-assistant && .venv/bin/python fetcher.py`

The laptop must be on at that time. Fetching on demand from the sidebar (or letting the assistant fetch) also works fine.

---

## Step 10 — Put it online (1 hour, when ready)

**Your choice here:**

**Option A — Streamlit Community Cloud (free, easiest)**
1. Create a GitHub account and a new **private** repository; upload the project files (Git skips `.env` and `data/` automatically).
2. Go to **share.streamlit.io**, sign in with GitHub, click **New app**, select the repo and `app.py`.
3. In **Advanced settings → Secrets**, add your settings in this form:
   ```
   AI_PROVIDER = "gemini"
   GEMINI_API_KEY = "your-key"
   ```
   (or `AI_PROVIDER = "claude"` with `ANTHROPIC_API_KEY = "sk-ant-..."`)
4. Deploy. You get a public link.

Caveat: Streamlit's servers are outside India, and some Indian government websites block or slow down foreign traffic. If fetching fails online but works on your laptop, use Option B, or fetch on your laptop and upload the PDFs through the app.

**Option B — a small cloud server in India (more reliable for fetching)**
Use a free-tier or low-cost VM in the Mumbai or Hyderabad region (AWS, Google Cloud, Azure or Oracle Cloud). Install Python, copy the project, follow Steps 2–3, set the cron job from Step 9, and run `streamlit run app.py --server.port 80`. Ask a classmate comfortable with Linux to help the first time.

Note: on free hosting the database file can reset when the app restarts. That's fine for a demo — lists are re-fetched on demand.

---

## Step 11 — Improve it (optional ideas for the project report)

- **Fuller district coverage, lawfully:** write to the Delhi High Court's Computer Committee or the eCourts project for data access for academic research; check whether any official API or bulk data is offered on ecourts.gov.in / NJDG at the time; or partner with a bar association whose members share their daily lists.
- **Scanned PDFs:** add OCR with `ocrmypdf` (`pip install ocrmypdf`, plus Tesseract) before parsing.
- **Alerts:** let users save case numbers and get an email or Telegram message when they're listed.
- **Judge leave and VC links:** the Delhi HC posts circulars and VC advisories on the same page; add their keywords to `link_keywords` and a tool to search them.
- **Evaluation:** build 50 test questions with known answers and measure accuracy — a strong data-science component.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found | Reinstall Python with "Add to PATH" ticked; on Mac use `python3`. |
| `No module named ...` | Activate the virtual environment first (Step 2.4), then `pip install -r requirements.txt`. |
| "No API key found" | `.env` must be in the project folder, named exactly `.env`, key with no quotes. |
| "The API key was rejected" / `authentication_error` | The key is wrong, revoked, or in the wrong line of `.env`; create a new one. |
| "usage limit was reached" | Gemini free tier limit; wait a minute (per-minute limit) or until tomorrow (daily limit), or use `gemini-3.5-flash-lite`. |
| `credit balance too low` (Claude) | Add credit in the Anthropic console. |
| Fetch says 0 lists | No list that day (holiday/weekend), the site is down, or its address changed (Step 4). |
| PDF loads but 0 entries | Probably a scanned PDF (no selectable text) — try selecting text in it; if you can't, it needs OCR (Step 11). Otherwise tune `parser.py` (Step 7). |
| Connection errors / timeouts | Government sites can be slow; try again later, or increase `REQUEST_TIMEOUT` in `config.py`. |
| App shows old data | Tick **Re-download even if already loaded** and fetch again (supplementary lists change during the day). |

---

## Responsible use

- Answers are only as current as the last fetch. Cause lists change through supplementary lists and deletion notes, so users should confirm on the official website before relying on a listing. The assistant reminds them.
- The fetcher identifies itself, waits between requests, and reads only public pages.
- Uploaded lists may contain names of parties in sensitive matters. Keep the deployed app private (or password-protected) if you load such lists, and don't publish the database.
