"""FastAPI application entry point for Prophet News Lite."""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.db import init_db
from app.web.routes import router as web_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Prophet News Lite",
    description=(
        "Bias-aware news aggregator. "
        "Aggregates RSS feeds, stores excerpts, and generates heuristic bias scores + perspectives."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Static files
_static_dir = Path(__file__).parent / "web" / "static"
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

# Routers
app.include_router(api_router)
app.include_router(web_router)


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------


@app.on_event("startup")
def on_startup():
    logger.info("Starting up Prophet News Lite…")
    init_db()
    logger.info("Database initialised.")
