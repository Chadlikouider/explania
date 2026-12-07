"""PDF handling: download, cover-image generation, and text extraction."""
from pathlib import Path
import logging
import os
import tempfile

import requests
from pdf2image import convert_from_path  # requires the poppler system package
from pypdf import PdfReader

logger = logging.getLogger(__name__)
_DOWNLOAD_HEADERS = {"User-Agent": "Explania-app/0.1 (local research library)"}


def download_to_disk(url: str, dest_path: Path) -> bool:
    """Stream a PDF from ``url`` to ``dest_path``. Returns success."""
    try:
        with requests.get(url, headers=_DOWNLOAD_HEADERS, stream=True, timeout=30) as r:
            r.raise_for_status()
            with open(dest_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        with open(dest_path, "rb") as downloaded:
            if downloaded.read(5) != b"%PDF-":
                raise ValueError("download was not a PDF")
        return True
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        logger.warning("Failed to download PDF from %s -> %s: %s", url, dest_path, exc)
        return False


def generate_cover(pdf_path: Path, cover_path: Path, dpi: int = 110) -> bool:
    """Render the first page of ``pdf_path`` to a PNG at ``cover_path``."""
    try:
        pages = convert_from_path(pdf_path, dpi=dpi, first_page=1, last_page=1)
        if not pages:
            return False
        pages[0].save(cover_path, "PNG")
        return True
    except Exception as exc:
        logger.warning("Failed to generate cover for %s: %s", pdf_path, exc)
        return False


def extract_text(pdf_path: Path, max_chars: int = 20000) -> str:
    """Extract up to ``max_chars`` characters of text from a PDF."""
    try:
        reader = PdfReader(str(pdf_path))
        chunks, total = [], 0
        for page in reader.pages:
            txt = page.extract_text() or ""
            if not txt:
                continue
            if total + len(txt) > max_chars:
                txt = txt[: max_chars - total]
            chunks.append(txt)
            total += len(txt)
            if total >= max_chars:
                break
        return "\n\n".join(chunks).strip()
    except Exception as exc:
        logger.warning("PDF text extraction failed for %s: %s", pdf_path, exc)
        return ""


def get_or_extract_text(
    pdf_path: Path,
    cache_path: Path | None = None,
    *,
    force: bool = False,
    max_chars: int = 20000,
) -> str:
    """Read cached PDF text or extract and cache it for subsequent questions."""
    if cache_path and cache_path.exists() and not force:
        try:
            return cache_path.read_text(encoding="utf-8")[:max_chars]
        except OSError as exc:
            logger.warning("Could not read text cache %s: %s", cache_path, exc)

    text = extract_text(pdf_path, max_chars=max_chars)
    if text and cache_path:
        try:
            cache_path.write_text(text, encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not write text cache %s: %s", cache_path, exc)
    return text


def ensure_local_pdf(pdf_path: str | None, link: str | None) -> Path | None:
    """Return a local PDF path, downloading to a temp file if needed.

    Callers should check whether the returned path differs from ``pdf_path`` to
    know if they own a temp file that needs cleaning up.
    """
    if pdf_path and os.path.exists(pdf_path):
        return Path(pdf_path)
    if link:
        try:
            tmp_fd, tmp_name = tempfile.mkstemp(suffix=".pdf")
            os.close(tmp_fd)
            tmp = Path(tmp_name)
            if download_to_disk(link, tmp):
                return tmp
            tmp.unlink(missing_ok=True)
        except Exception as exc:
            logger.warning("Temp download failed for %s: %s", link, exc)
    return None
