<div align="center" style="text-align: center;">
  <img src="assets/logo.png" alt="Explania" width="420" style="display: inline-block; position: relative; left: 28px;">
</div>

# Explania

A local library for arXiv papers. Search, save, read, and ask an LLM about a paper. One FastAPI process serves the API and the UI at [http://localhost:8000](http://localhost:8000).

## Run

```bash
python -m venv .venv
.venv/bin/pip install fastapi uvicorn sqlalchemy python-dotenv httpx feedparser requests pypdf pdf2image
.venv/bin/python engine.py
```

Cover images need the Poppler system package. For auto-reload:

```bash
.venv/bin/python -m uvicorn app.main:app --reload
```

Saved PDFs, covers, extracted text, and `papers.db` stay on disk and are gitignored.

## Configure

Settings live in `.env`. Keyword search works without a key. Chat and semantic search need one. See `app/config.py` for every option.

```
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_DEFAULT_MODEL=openrouter/auto
OPENROUTER_MODELS=openrouter/auto,openai/gpt-4o,google/gemini-2.5-flash
FETCH_CITATIONS=0
```

`OPENROUTER_MODELS` replaces the built-in model list served by `GET /api/models`. Set `FETCH_CITATIONS=1` to attach citation counts; Semantic Scholar rate-limits that path.

## Search

- **Keyword** joins the meaningful terms with `AND` and sorts by relevance.
- **Semantic** asks the model to rewrite the query into arXiv terms, then sorts by relevance. Without a key it falls back to local term extraction.
- **Research** uses the same matching and sorts by most recently updated.

## Test

```bash
.venv/bin/python -m unittest discover -s tests -v
```
