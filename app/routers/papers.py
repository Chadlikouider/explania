"""Saved-paper CRUD, file serving, and the "ask about this paper" endpoint."""
import logging
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
import requests

from app import config
from app.database import get_db
from app.models import Paper
from app.schemas import PaperCreate, PaperQuestion
from app.services import pdf as pdf_service
from app.services.llm import call_openrouter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/papers", tags=["papers"])


def _paper_text(paper: Paper, *, force: bool = False) -> str:
    """Return cached/extracted text for a paper and clean up temp downloads."""
    local_pdf = pdf_service.ensure_local_pdf(paper.pdf_path, paper.link)
    if not local_pdf or not local_pdf.exists():
        raise HTTPException(status_code=404, detail="PDF not available for this paper")

    is_temporary = str(local_pdf) != (paper.pdf_path or "")
    cache_path = config.TEXT_DIR / f"{paper.id}.txt"
    try:
        text = pdf_service.get_or_extract_text(local_pdf, cache_path, force=force)
    finally:
        if is_temporary:
            local_pdf.unlink(missing_ok=True)

    if not text.strip():
        raise HTTPException(
            status_code=422,
            detail="No readable text could be extracted from this PDF.",
        )
    return text


@router.get("")
def list_papers(db=Depends(get_db)):
    return db.query(Paper).order_by(Paper.id.desc()).all()


@router.post("", status_code=201)
def add_paper(payload: PaperCreate, db=Depends(get_db)):
    if db.query(Paper).filter(Paper.link == payload.link).first():
        raise HTTPException(status_code=409, detail="Paper already exists")

    requested_id = payload.paperId or ""
    new_id = requested_id if re.fullmatch(r"[A-Za-z0-9._-]{1,128}", requested_id) else str(uuid.uuid4())
    pdf_path = None
    cover_path = None

    dest_pdf = config.PDF_DIR / f"{new_id}.pdf"
    if pdf_service.download_to_disk(payload.link, dest_pdf):
        pdf_path = str(dest_pdf)
        dest_cover = config.COVER_DIR / f"{new_id}.png"
        if pdf_service.generate_cover(dest_pdf, dest_cover):
            cover_path = str(dest_cover)

    paper = Paper(
        id=new_id,
        title=payload.title,
        author=payload.author,
        link=payload.link,
        citations=payload.citations or 0,
        abstract=payload.abstract,
        category=payload.category,
        paper_id=payload.paperId or new_id,
        pdf_path=pdf_path,
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)

    result = {c.name: getattr(paper, c.name) for c in paper.__table__.columns}
    result["cover_path"] = cover_path
    return result


@router.delete("/{paper_id}")
def delete_paper(paper_id: str, db=Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Not found")

    if paper.pdf_path and os.path.exists(paper.pdf_path):
        try:
            os.remove(paper.pdf_path)
        except OSError as exc:
            logger.warning("Failed to delete PDF %s: %s", paper.pdf_path, exc)

    cover_file = config.COVER_DIR / f"{paper_id}.png"
    if cover_file.exists():
        try:
            os.remove(cover_file)
        except OSError as exc:
            logger.warning("Failed to delete cover %s: %s", cover_file, exc)

    text_file = config.TEXT_DIR / f"{paper_id}.txt"
    if text_file.exists():
        try:
            os.remove(text_file)
        except OSError as exc:
            logger.warning("Failed to delete text cache %s: %s", text_file, exc)

    db.delete(paper)
    db.commit()
    return {"ok": True}


@router.get("/{paper_id}/pdf")
def get_paper_pdf(paper_id: str, db=Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Not found")

    if paper.pdf_path and os.path.exists(paper.pdf_path):
        return FileResponse(
            path=paper.pdf_path,
            media_type="application/pdf",
            filename=f"{paper.title or paper_id}.pdf",
        )
    if paper.link:
        try:
            r = requests.get(paper.link, stream=True, timeout=10)
            r.raise_for_status()
            return StreamingResponse(r.iter_content(chunk_size=8192), media_type="application/pdf")
        except Exception as exc:
            logger.warning("Failed remote PDF fetch for %s: %s", paper_id, exc)
    raise HTTPException(status_code=404, detail="PDF not available")


@router.get("/{paper_id}/cover")
def get_paper_cover(paper_id: str, db=Depends(get_db)):
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Not found")

    cover_file = config.COVER_DIR / f"{paper_id}.png"
    if not cover_file.exists() and paper.pdf_path and os.path.exists(paper.pdf_path):
        pdf_service.generate_cover(Path(paper.pdf_path), cover_file)

    if cover_file.exists():
        return FileResponse(
            path=cover_file,
            media_type="image/png",
            filename=f"{paper.title or paper_id}.png",
        )
    raise HTTPException(status_code=404, detail="Cover not available")


@router.post("/{paper_id}/process")
def process_paper(paper_id: str, db=Depends(get_db)):
    """Extract and cache PDF text so chat requests do not repeat the work."""
    paper = db.query(Paper).filter(Paper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    text = _paper_text(paper, force=True)
    return {"ok": True, "characters": len(text)}


@router.post("/ask")
def ask_paper(payload: PaperQuestion, db=Depends(get_db)):
    """Answer a question about a paper using its extracted PDF text as context."""
    context_text = ""

    if payload.paper_id:
        paper = db.query(Paper).filter(Paper.id == payload.paper_id).first()
        if not paper:
            raise HTTPException(status_code=404, detail="Paper not found")
        context_text = _paper_text(paper)

    parts = [f"Question: {payload.question}"]
    if payload.selected_text:
        parts.append(f"Selected excerpt:\n{payload.selected_text}")
    if context_text:
        parts.append(f"Paper text (truncated):\n{context_text}")

    mode_guidance = {
        "balanced": "Explain clearly and concisely.",
        "creative": "Explore useful interpretations, while separating them from claims in the paper.",
        "precise": "Be terse, technical, and quote equations or section details when available.",
    }
    system_prompt = payload.system_prompt or (
        "You are a research assistant. Ground the answer in the provided paper text and "
        "selected excerpt. If the answer is not supported by that material, say so. "
        + mode_guidance[payload.mode]
    )
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(message.model_dump() for message in payload.history)
    messages.append({"role": "user", "content": "\n\n".join(parts)})

    model = payload.model or config.DEFAULT_MODEL
    temperature = {"balanced": 0.3, "creative": 0.75, "precise": 0.1}[payload.mode]
    answer = call_openrouter(messages, model=model, temperature=temperature)

    return {"answer": answer, "model": model}
