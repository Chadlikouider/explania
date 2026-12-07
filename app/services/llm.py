"""Small, defensive wrapper around OpenRouter's chat-completions API."""
from typing import Dict, List
import logging

import httpx
from fastapi import HTTPException

from app import config

logger = logging.getLogger(__name__)


def _upstream_message(response: httpx.Response) -> str:
    """Extract a short OpenRouter error without leaking response internals."""
    try:
        body = response.json()
        error = body.get("error", {}) if isinstance(body, dict) else {}
        message = error.get("message") if isinstance(error, dict) else None
        if isinstance(message, str) and message.strip():
            return message.strip()[:300]
    except ValueError:
        pass
    return ""


def _raise_for_upstream_error(response: httpx.Response, model: str) -> None:
    if response.is_success:
        return

    status = response.status_code
    message = _upstream_message(response)
    logger.warning("OpenRouter returned HTTP %s for model %s: %s", status, model, message)

    if status in (401, 403):
        detail = (
            "OpenRouter rejected OPENROUTER_API_KEY. Add a valid key to .env "
            "and restart Explania."
        )
        raise HTTPException(status_code=503, detail=detail)
    if status == 402:
        raise HTTPException(
            status_code=402,
            detail="OpenRouter has insufficient credits for this request or model.",
        )
    if status == 429:
        raise HTTPException(
            status_code=429,
            detail="OpenRouter is rate limiting requests. Please wait and try again.",
        )
    if status in (400, 404):
        suffix = f" {message}" if message else ""
        raise HTTPException(
            status_code=400,
            detail=f"OpenRouter could not use model '{model}'.{suffix}".strip(),
        )

    raise HTTPException(status_code=502, detail="OpenRouter is temporarily unavailable.")


def call_openrouter(
    messages: List[Dict],
    model: str | None = None,
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """Send ``messages`` to OpenRouter and return the assistant's reply text.

    Raises ``HTTPException`` on missing key or upstream failure so routers can
    surface a clean error to the frontend.
    """
    if not config.OPENROUTER_API_KEY or not config.OPENROUTER_API_KEY.strip():
        raise HTTPException(
            status_code=503,
            detail="Chat is not configured. Add OPENROUTER_API_KEY to .env and restart Explania.",
        )

    model = model or config.DEFAULT_MODEL
    allowed_models = {item["id"] for item in config.AVAILABLE_MODELS}
    if model not in allowed_models:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown model '{model}'. Refresh the page and choose an available model.",
        )

    headers = {
        "Authorization": f"Bearer {config.OPENROUTER_API_KEY.strip()}",
        "Content-Type": "application/json",
        "HTTP-Referer": config.OPENROUTER_REFERRER,
        "X-Title": "Explania",
    }
    payload = {"model": model, "messages": messages, "stream": False}
    if temperature is not None:
        payload["temperature"] = temperature
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens

    try:
        with httpx.Client(timeout=config.OPENROUTER_TIMEOUT) as client:
            resp = client.post(
                f"{config.OPENROUTER_API_BASE}/chat/completions",
                headers=headers,
                json=payload,
            )
        _raise_for_upstream_error(resp, model)
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise (KeyError("empty assistant content"))
        return content.strip()
    except HTTPException:
        raise
    except httpx.TimeoutException:
        logger.warning("OpenRouter timed out for model %s", model)
        raise HTTPException(status_code=504, detail="OpenRouter timed out. Please try again.")
    except httpx.RequestError as exc:
        logger.warning("Could not connect to OpenRouter: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Could not connect to OpenRouter. Check the server's internet connection.",
        )
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        logger.error("Malformed OpenRouter response: %s", exc)
        raise HTTPException(status_code=502, detail="OpenRouter returned an invalid response.")
    except Exception as exc:
        logger.error("OpenRouter call failed: %s", exc)
        raise HTTPException(status_code=502, detail="OpenRouter request failed.")
