"""arXiv search endpoint.

Returns structured JSON that the frontend renders directly into cards. (The old
streaming ``/chat/completions`` text-then-regex approach has been removed in
favour of this simpler, more reliable contract.)
"""
from typing import Dict, List
import logging

from fastapi import APIRouter, HTTPException, Query

from app.schemas import SearchMode
from app.services import arxiv

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/arxiv", tags=["search"])


@router.get("/search")
def search_arxiv(
    query: str = Query(min_length=1, max_length=500),
    mode: SearchMode = SearchMode.keyword,
    max_results: int = Query(default=10, ge=1, le=50),
) -> List[Dict]:
    try:
        results = arxiv.search(query, mode=mode, max_results=max_results)
        logger.info("Collected %d results for %r (mode=%s)", len(results), query, mode.value)
        return results
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("arXiv search failed: %s", exc)
        raise HTTPException(status_code=500, detail="Error talking to arXiv")
