"""Typer CLI for Prophet News Lite.

Usage:
  python -m app.cli init-db
  python -m app.cli seed-sources
  python -m app.cli ingest
  python -m app.cli analyze-latest --n 20
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

import typer
from sqlmodel import Session

from app.db import get_engine, init_db

app_cli = typer.Typer(
    name="prophet-news-lite",
    help="Prophet News Lite management CLI.",
    add_completion=False,
)

# Set up console logging (ASCII-safe format for Windows)
logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s -- %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@app_cli.command(name="init-db")
def init_db_cmd():
    """Create all database tables."""
    typer.echo("[DB] Initialising database...")
    init_db()
    typer.echo("[OK] Database ready.")


@app_cli.command()
def seed_sources(
    seed_file: Path = typer.Option(
        Path(__file__).parent / "seed_sources.json",
        "--seed-file",
        help="Path to seed_sources.json",
    ),
):
    """Load default RSS sources from seed file."""
    from app import crud

    typer.echo(f"[SEED] Seeding sources from {seed_file}...")
    with Session(get_engine()) as session:
        added = crud.upsert_sources_from_seed(session, seed_path=seed_file)
    typer.echo(f"[OK] Added {added} new source(s).")


@app_cli.command()
def ingest():
    """Fetch all RSS feeds and store new articles."""
    from app import rss

    typer.echo("[RSS] Ingesting RSS feeds...")
    with Session(get_engine()) as session:
        result = rss.ingest_all(session)
    typer.secho(
        f"[OK] Done. Sources processed: {result['sources_processed']}, "
        f"new articles: {result['articles_added']}, "
        f"failures: {result['failures']}",
        fg=typer.colors.GREEN,
    )


@app_cli.command(name="analyze-latest")
def analyze_latest(
    n: int = typer.Option(20, "--n", "-n", help="Number of articles to analyze."),
    force: bool = typer.Option(False, "--force", help="Re-analyze already analyzed articles."),
):
    """Run bias analysis on the latest N un-analyzed articles."""
    from app import crud
    from app.analysis import service as analysis_service

    typer.echo(f"[ANALYZE] Analyzing up to {n} article(s)...")
    with Session(get_engine()) as session:
        if force:
            articles = crud.get_articles(session, limit=n)
        else:
            articles = crud.get_latest_unanalyzed_articles(session, n=n)

        typer.echo(f"  Found {len(articles)} article(s) to process.")
        analyzed = 0
        errors = 0
        for article in articles:
            try:
                src = crud.get_source(session, article.source_id) if article.source_id else None
                result = analysis_service.analyze_article(article, source=src)
                crud.save_analysis(session, article.id, result.to_dict(), provider=result.provider)
                analyzed += 1
                typer.echo(f"  [OK] [{article.id}] {article.title[:60]}")
            except Exception as e:
                logger.error("  [ERR] [%s] %s -- %s", article.id, article.title[:40], e)
                errors += 1

    typer.secho(
        f"[DONE] Analyzed: {analyzed}, Errors: {errors}",
        fg=typer.colors.GREEN if not errors else typer.colors.YELLOW,
    )


if __name__ == "__main__":
    app_cli()
