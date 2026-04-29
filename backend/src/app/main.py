"""Main FastAPI application."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import router


def _cors_origins() -> list[str]:
    """Parse `LEARNIFY_CORS_ORIGINS` (comma-separated) for CORS origins.

    Falls back to ``["*"]`` for local/self-hosted dev (audit L8). Production
    deployments should set the env var to a specific origin list — and at
    that point can also turn ``allow_credentials`` back on if cookies are
    needed.
    """
    raw = os.getenv("LEARNIFY_CORS_ORIGINS", "").strip()
    if not raw:
        return ["*"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="Learnify",
    description="AI-powered toolkit that transforms documents into learning materials",
    version="1.0.0",
)

_origins = _cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    # allow_credentials must be False when allow_origins=["*"] — browsers reject
    # the combination otherwise. Auto-enables when the user supplies an explicit
    # origin list via LEARNIFY_CORS_ORIGINS.
    allow_credentials=_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
