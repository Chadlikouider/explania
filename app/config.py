"""Central configuration.

Every tunable value lives here so the rest of the code never reads
``os.getenv`` directly. Values come from the environment (loaded from ``.env``),
with sensible defaults.
"""
from pathlib import Path
import os

from dotenv import load_dotenv

load_dotenv()

# ---------- Filesystem paths ----------
# Project root is one level above this ``app`` package.
BASE_DIR = Path(__file__).resolve().parent.parent
PDF_DIR = BASE_DIR / "pdfs"
COVER_DIR = BASE_DIR / "covers"
TEXT_DIR = BASE_DIR / "paper_text"
FRONTEND_DIR = BASE_DIR / "frontend"

PDF_DIR.mkdir(exist_ok=True)
COVER_DIR.mkdir(exist_ok=True)
TEXT_DIR.mkdir(exist_ok=True)

DATABASE_URL = f"sqlite:///{BASE_DIR / 'papers.db'}"

# ---------- arXiv ----------
ARXIV_API_URL = "https://export.arxiv.org/api/query"
ARXIV_PAGE_SIZE = int(os.getenv("ARXIV_PAGE_SIZE", "10"))
ARXIV_TIMEOUT = float(os.getenv("ARXIV_TIMEOUT", "30"))
# Semantic Scholar aggressively rate-limits (HTTP 429). Fetching a citation
# count per result serially made searches slow and prone to timing out, so it
# is opt-in. Set FETCH_CITATIONS=1 to re-enable.
FETCH_CITATIONS = os.getenv("FETCH_CITATIONS", "0") == "1"

# ---------- OpenRouter (LLM) ----------
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_API_BASE = os.getenv("OPENROUTER_API_BASE", "https://openrouter.ai/api/v1")
OPENROUTER_REFERRER = os.getenv("OPENROUTER_REFERRER", "http://localhost:8000")
OPENROUTER_TIMEOUT = float(os.getenv("OPENROUTER_TIMEOUT", "45"))

# Models offered in the UI picker. Edit this list to add/remove options; the
# frontend loads it from ``GET /api/models`` so the dropdown stays in sync.
# ``id`` must be a valid OpenRouter model id (https://openrouter.ai/models).
DEFAULT_MODEL = os.getenv("OPENROUTER_DEFAULT_MODEL", "openrouter/auto")

# Keep this short enough to be useful as a picker. The IDs below are checked
# against OpenRouter's public model catalogue; deployments can replace the
# list without changing code by setting OPENROUTER_MODELS to comma-separated
# IDs. The default model is always included.
_FEATURED_MODELS = [
    ("openrouter/auto", "Auto (best available)"),
    ("anthropic/claude-sonnet-4", "Claude Sonnet 4"),
    ("openai/gpt-5", "GPT-5"),
    ("openai/gpt-5-mini", "GPT-5 mini"),
    ("openai/gpt-4o", "GPT-4o"),
    ("google/gemini-2.5-pro", "Gemini 2.5 Pro"),
    ("google/gemini-2.5-flash", "Gemini 2.5 Flash"),
]

_configured_model_ids = [
    value.strip()
    for value in os.getenv("OPENROUTER_MODELS", "").split(",")
    if value.strip()
]
if _configured_model_ids:
    AVAILABLE_MODELS = [{"id": model_id, "label": model_id} for model_id in _configured_model_ids]
else:
    AVAILABLE_MODELS = [{"id": model_id, "label": label} for model_id, label in _FEATURED_MODELS]

if DEFAULT_MODEL not in {model["id"] for model in AVAILABLE_MODELS}:
    AVAILABLE_MODELS.insert(0, {"id": DEFAULT_MODEL, "label": DEFAULT_MODEL})
