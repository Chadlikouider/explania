"""Explania backend package.

The FastAPI application is assembled in :mod:`app.main`. Everything else is
split by responsibility:

- ``config``   – environment-driven settings and filesystem paths
- ``database`` – SQLAlchemy engine/session wiring
- ``models``   – ORM tables
- ``schemas``  – request/response models (Pydantic)
- ``services`` – integrations with external systems (arXiv, PDFs, the LLM)
- ``routers``  – HTTP endpoints, grouped by feature
"""
