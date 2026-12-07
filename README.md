# Nyaya Desk: Delhi cause lists and legal research

A Streamlit app for Delhi advocates, built as an academic project at NLU Delhi. It has two modes:

- **Cause lists.** Collects cause lists from the Supreme Court of India, the Delhi High Court and the Delhi district courts, then answers questions about them in English, Hindi or Hinglish ("Is CS(OS) 154/2024 listed tomorrow?", "Kal court no. 5 mein kaun baithega?"). Answers come only from the official lists and cite the PDF link and page.
- **Legal assistant.** Research and drafting help, and review of documents you attach (PDF, image or text). With Claude it can also search the web and lists the sources it used.

## Stack

- Python 3.10+, Streamlit for the web app
- `requests` + BeautifulSoup to fetch cause-list PDFs, `pdfplumber` to read them
- SQLite with FTS5 full-text search to store and search the cases
- Gemini (free tier) or Claude as the AI, chosen with one line in `.env`

| File | Role |
|---|---|
| `fetcher.py` | Downloads cause-list PDFs from the court websites |
| `parser.py` | Splits a PDF into cases: court room, bench, item no., case no., parties |
| `db.py` | Stores and searches the cases (SQLite + FTS5) |
| `assistant.py` | Connects the AI to the database through search tools |
| `app.py`, `theme.py` | The web app and its light and dark themes |
| `config.py` | Settings and every court web address |

## Run it

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then paste your Gemini or Claude key into .env
python tests/make_sample_pdf.py  # optional: a fake cause list for offline testing
streamlit run app.py
```

The app opens at http://localhost:8501. Fetch lists from the sidebar, or upload a PDF. The full beginner guide, with troubleshooting, is in [docs/SETUP.md](docs/SETUP.md).

Privacy: the database is wiped every time the app starts and stops, downloaded PDFs are deleted once read, and chats are never saved.

## In progress

- **Better retrieval.** Fixing problems in the current keyword and structured search (SQLite FTS5).
- **Case status and orders search.** Adding search over case status and orders, not only cause lists.
- **Accuracy check.** Planned: comparing the parser's output with real court PDFs. No accuracy has been measured yet.
- **District court lists.** Supreme Court and Delhi High Court lists are fetched automatically. District court case lists sit behind a CAPTCHA, which the app never bypasses, so they are uploaded by hand.

## Responsible use

Answers are only as current as the last fetch, and cause lists change through the day. Always confirm a listing on the court's official website before relying on it. The fetcher identifies itself, waits between requests and reads only public pages.
