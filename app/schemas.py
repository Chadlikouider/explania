"""Request/response shapes exchanged with the frontend."""
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class SearchMode(str, Enum):
    """How a search query is interpreted before hitting arXiv."""

    keyword = "keyword"    # meaningful terms combined with AND, sorted by relevance
    semantic = "semantic"  # LLM rewrites the query into better terms, then relevance
    research = "research"  # keyword matching, sorted by most recently updated


class PaperCreate(BaseModel):
    title: str
    author: str | None = None
    link: str
    citations: int | None = 0
    abstract: str | None = None
    category: str | None = None
    paperId: str | None = None


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class PaperQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    paper_id: str | None = None
    selected_text: str | None = Field(default=None, max_length=12000)
    model: str | None = None
    system_prompt: str | None = Field(default=None, max_length=6000)
    mode: Literal["balanced", "creative", "precise"] = "balanced"
    history: list[ChatMessage] = Field(default_factory=list, max_length=10)
