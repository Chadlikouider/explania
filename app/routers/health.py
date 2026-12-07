"""Health check and app metadata."""
from fastapi import APIRouter

from app import config

router = APIRouter()


@router.get("/health")
def health_check():
    return {"status": "running", "db": str(config.BASE_DIR / "papers.db")}


@router.get("/api/models")
def list_models():
    """Models offered in the UI picker (see ``config.AVAILABLE_MODELS``)."""
    return {
        "default": config.DEFAULT_MODEL,
        "models": config.AVAILABLE_MODELS,
        "provider": "OpenRouter",
        "configured": bool(config.OPENROUTER_API_KEY and config.OPENROUTER_API_KEY.strip()),
    }
