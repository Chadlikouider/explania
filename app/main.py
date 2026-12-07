"""FastAPI application assembly: middleware, routers, and the static frontend."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import config
from app.database import init_db
from app.routers import health, papers, search

logging.basicConfig(level=logging.INFO)


def create_app() -> FastAPI:
    init_db()

    app = FastAPI(title="Explania")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # TODO: restrict in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def prevent_stale_frontend_assets(request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path == "/" or path.endswith((".html", ".js", ".css")):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        return response

    # API routes first...
    app.include_router(health.router)
    app.include_router(search.router)
    app.include_router(papers.router)

    # ...then the static frontend mounted at root (catches everything else).
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="static")
    return app


app = create_app()
