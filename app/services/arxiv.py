"""arXiv search plus its helpers (id normalisation, citation counts, and the
LLM query expansion used by semantic search)."""
from typing import Dict, List
import logging
import re

import feedparser
import requests
from fastapi import HTTPException
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app import config
from app.schemas import SearchMode
from app.services.llm import call_openrouter

logger = logging.getLogger(__name__)

# arXiv's Atom feed exposes these sort keys.
_SORT_BY = {
    SearchMode.keyword: "relevance",
    SearchMode.semantic: "relevance",
    SearchMode.research: "lastUpdatedDate",
}

_FIELD_QUERY_RE = re.compile(r"(?:^|\s|\()(?:ti|au|abs|co|jr|cat|rn|id|all):", re.IGNORECASE)
_WORD_RE = re.compile(r"[\w.+-]+", re.UNICODE)
_STOP_WORDS = {
    "a", "about", "an", "and", "are", "as", "at", "be", "by", "do", "does",
    "for", "from", "how", "in", "is", "it", "of", "on", "or", "paper", "papers",
    "research", "that", "the", "these", "this", "to", "using", "what", "when",
    "where", "which", "with",
}


def normalize_arxiv_id(raw_id: str) -> str:
    """Strip any path prefix and trailing version, e.g. ``2101.09048v3`` -> ``2101.09048``."""
    base = raw_id.split("/")[-1]
    return re.sub(r"v\d+$", "", base)


def build_search_query(query: str) -> str:
    """Turn plain keywords into an explicit arXiv AND query.

    arXiv interprets ``all:graph neural networks`` as ``graph OR neural OR
    networks``. That subtle API behaviour was the reason broad keyword searches
    returned mostly unrelated results. Advanced queries that already contain
    an arXiv field qualifier are left intact.
    """
    query = " ".join(query.split()).strip()
    if not query:
        raise ValueError("Search query cannot be empty")
    if _FIELD_QUERY_RE.search(query):
        return query

    words = [word for word in _WORD_RE.findall(query) if word.upper() not in {"AND", "OR", "ANDNOT"}]
    meaningful = [word for word in words if word.casefold() not in _STOP_WORDS]
    if meaningful:
        words = meaningful
    # Very long natural-language prompts become over-constrained AND queries.
    # Semantic expansion also targets at most eight terms for the same reason.
    words = words[:8]
    if not words:
        raise ValueError("Search query must contain at least one keyword")
    return " AND ".join(f"all:{word}" for word in words)


def _http_session() -> requests.Session:
    retry = Retry(
        total=2,
        connect=2,
        read=2,
        status=2,
        backoff_factor=0.35,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def get_citations(arxiv_id: str) -> int:
    """Best-effort citation count from Semantic Scholar (0 on any failure)."""
    try:
        normalized_id = normalize_arxiv_id(arxiv_id)
        url = (
            "https://api.semanticscholar.org/graph/v1/paper/"
            f"arXiv:{normalized_id}?fields=citationCount"
        )
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.json().get("citationCount", 0)
        logger.warning("Semantic Scholar returned %s for %s", response.status_code, normalized_id)
        return 0
    except Exception as exc:
        logger.warning("Failed to fetch citations for %s: %s", arxiv_id, exc)
        return 0


def expand_query_semantic(query: str) -> str:
    """Use the LLM to turn a natural-language query into strong arXiv search terms.

    Falls back to the original query if the LLM is unavailable, so semantic
    search degrades gracefully to a plain keyword search.
    """
    try:
        messages = [
            {
                "role": "system",
                "content": (
                    "Extract the 2 to 6 essential technical search terms from a "
                    "user's research interest. Do not add synonyms. Reply with ONLY "
                    "space-separated terms: no labels, "
                    "boolean operators, quotes, punctuation, or explanation."
                ),
            },
            {"role": "user", "content": query},
        ]
        expanded = call_openrouter(messages, temperature=0, max_tokens=80).strip()
        # Guard against the model returning something empty or absurdly long.
        if expanded and len(expanded) <= 300 and _WORD_RE.search(expanded):
            logger.info("Semantic expansion: %r -> %r", query, expanded)
            return expanded
    except Exception as exc:
        logger.warning("Semantic query expansion failed; using local term extraction: %s", exc)
    # This is deliberately local so semantic search remains useful when the LLM
    # provider is offline: build_search_query will remove conversational filler
    # and require all remaining concepts rather than arXiv's surprising OR.
    return query


def search(query: str, mode: SearchMode = SearchMode.keyword, max_results: int = 10) -> List[Dict]:
    """Search arXiv and return a list of normalised paper dicts.

    ``mode`` controls how the query is prepared and how results are sorted; see
    :class:`app.schemas.SearchMode`.
    """
    effective_query = expand_query_semantic(query) if mode == SearchMode.semantic else query
    try:
        arxiv_query = build_search_query(effective_query)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    effective_max = max(1, min(max_results, config.ARXIV_PAGE_SIZE))

    headers = {"User-Agent": "Explania-app/0.1 (mailto:you@example.com)"}
    params = {
        "search_query": arxiv_query,
        "start": 0,
        "max_results": effective_max,
        "sortBy": _SORT_BY.get(mode, "relevance"),
        "sortOrder": "descending",
    }

    try:
        with _http_session() as session:
            resp = session.get(
                config.ARXIV_API_URL,
                headers=headers,
                params=params,
                timeout=config.ARXIV_TIMEOUT,
            )
        if resp.status_code == 429:
            raise HTTPException(
                status_code=503,
                detail="arXiv is rate limiting this server. Please try again later.",
            )
        resp.raise_for_status()
    except HTTPException:
        raise
    except requests.Timeout:
        raise HTTPException(status_code=504, detail="arXiv search timed out. Please try again.")
    except requests.RequestException as exc:
        logger.warning("Could not reach arXiv: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Could not reach arXiv. Check the server's internet connection and try again.",
        )

    feed = feedparser.parse(resp.text)
    if getattr(feed, "bozo", False) and not feed.entries:
        logger.warning("arXiv returned an invalid Atom feed: %s", feed.get("bozo_exception"))
        raise HTTPException(status_code=502, detail="arXiv returned an invalid response.")

    results: List[Dict] = []
    for entry in feed.entries:
        pdf_url = next(
            (link.get("href") for link in entry.get("links", [])
             if link.get("type") == "application/pdf"),
            None,
        )
        categories = [tag["term"] for tag in entry.get("tags", [])] if "tags" in entry else []
        authors = [a["name"] for a in entry.get("authors", [])] if "authors" in entry else []
        raw_id = entry.get("id") or pdf_url or ""
        arxiv_id = normalize_arxiv_id(raw_id)
        if not arxiv_id:
            logger.warning("Skipping arXiv entry without an id: %r", entry.get("title"))
            continue
        pdf_url = pdf_url or f"https://arxiv.org/pdf/{arxiv_id}"

        results.append({
            "title": entry.get("title", "").strip(),
            "authors": authors,
            "abstract": entry.get("summary", "").strip(),
            "url": pdf_url,
            "published": entry.get("published"),
            "arxiv_id": arxiv_id,
            "category": categories[0] if categories else "Unknown",
            "citations": get_citations(arxiv_id) if config.FETCH_CITATIONS else 0,
        })

    return results
