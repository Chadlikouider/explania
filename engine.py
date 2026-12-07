"""Entrypoint. Run with `python engine.py` or `uvicorn app.main:app --reload`.

The application itself now lives in the ``app`` package; this file only starts
the server so existing run commands keep working.
"""
from app.main import app  # noqa: F401  (re-exported for `uvicorn engine:app`)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
