# Prophet News Lite

A **Python-first MVP** news aggregator with heuristic bias scoring, RSS-only ingestion, and a clean newspaper-style UI.

**No paid APIs. No Docker. No Node.js build step. No model downloads required.**

---

## Features

- 📡 **RSS ingestion** from 10 curated news sources (BBC, Reuters, NPR, Guardian, Fox News, AP, Al Jazeera, The Hill, Politico, TechCrunch)
- ⚖️ **Bias scoring** — heuristic lexicon-based, works out of the box
- 📰 **Clean UI** — Jinja2 templates + Tailwind CDN + HTMX live search/filter
- 🔍 **Search** — title, excerpt, summary (HTMX, no page reload)
- 🧠 **Pluggable AI** — heuristic (default) or local Ollama (optional, free)
- 🛢️ **SQLite backend** — zero infrastructure required

---

## Quick Start (< 10 minutes)

### 1. Clone & create virtual environment

```bash
git clone https://github.com/yourusername/prophet-news-lite.git
cd prophet-news-lite

# Create venv
python -m venv .venv

# Activate — Windows
.venv\Scripts\activate

# Activate — Linux/macOS
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env if you want to change ADMIN_TOKEN or AI_PROVIDER
```

### 4. Initialise database & seed sources

```bash
python -m app.cli init-db
python -m app.cli seed-sources
```

Or with make:
```bash
make init
```

### 5. Ingest RSS feeds

```bash
python -m app.cli ingest
```

Or:
```bash
make ingest
```

### 6. Analyze articles

```bash
python -m app.cli analyze-latest --n 20
```

Or:
```bash
make analyze
```

### 7. Start the server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or:
```bash
make dev
```

Open **http://localhost:8000** in your browser.

---

## One-liner Setup

```bash
make setup   # installs deps, inits DB, ingests, analyzes
make dev     # starts server
```

---

## Pages

| Route | Description |
|---|---|
| `/` | Home feed with search/filter |
| `/article/{id}` | Article detail with bias score + perspectives |
| `/sources` | List of configured RSS sources |
| `/about` | Methodology + disclaimers |
| `/docs` | Interactive API docs (Swagger UI) |

---

## CLI Commands

```bash
python -m app.cli init-db               # Create database tables
python -m app.cli seed-sources          # Load RSS sources from seed_sources.json
python -m app.cli ingest                # Fetch all RSS feeds
python -m app.cli analyze-latest --n 20 # Analyze 20 latest articles
python -m app.cli analyze-latest --n 50 --force  # Re-analyze (overwrite)
```

---

## REST API

All endpoints documented at `/docs`.

### Public

```
GET /api/articles?q=search&source_id=1&limit=30&offset=0
GET /api/articles/{id}
```

### Admin (requires `X-Admin-Token` header)

```
POST /api/admin/ingest
POST /api/admin/analyze-latest?n=20
POST /api/admin/analyze/{article_id}?force=true
```

Example:
```bash
curl -X POST http://localhost:8000/api/admin/ingest \
  -H "X-Admin-Token: changeme"
```

---

## Optional: Ollama (Local LLM, Free)

For richer AI-generated perspectives, install Ollama and pull a model:

```bash
# 1. Install Ollama — https://ollama.com
#    Windows/Mac: download installer; Linux: curl -fsSL https://ollama.com/install.sh | sh

# 2. Pull a model (one-time download, ~4GB for llama3)
ollama pull llama3

# 3. Update .env
AI_PROVIDER=ollama
OLLAMA_MODEL=llama3

# 4. Restart the server
make dev
```

If Ollama is unreachable, the app **automatically falls back** to the heuristic analyzer — zero downtime.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `ADMIN_TOKEN` | `changeme` | Token for admin endpoints |
| `AI_PROVIDER` | `heuristic` | `heuristic` or `ollama` |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3` | Ollama model name |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLAlchemy DB URL |

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature-name`
3. Make your changes and commit: `git commit -am 'Add feature'`
4. Push to the branch: `git push origin feature-name`
5. Submit a pull request

---

## License

MIT License - see LICENSE file for details.

```
prophet-news-lite/
  app/
    main.py            # FastAPI app factory
    settings.py        # Env config
    db.py              # SQLite engine + init
    models.py          # SQLModel: Source, Article, Analysis
    crud.py            # DB helpers
    rss.py             # RSS fetching + ingestion
    security.py        # Admin token dependency
    cli.py             # Typer CLI
    seed_sources.json  # 10 default RSS feeds
    analysis/
      base.py          # Abstract BaseAnalyzer
      heuristic.py     # Lexicon-based analyzer (default)
      ollama.py        # Local Ollama provider
      service.py       # Provider factory
      schemas.py       # Pydantic AnalysisResult
    web/
      routes.py        # Page + HTMX routes
      templates/       # Jinja2 HTML templates
      static/          # styles.css
    api/
      routes.py        # JSON REST API
  data/                # SQLite DB lives here (auto-created)
  requirements.txt
  .env.example
  Makefile
```

---

## Bias Score Methodology

The heuristic analyzer uses two lexicons:
- **LEFT_TERMS** (~40 progressive/liberal keywords)
- **RIGHT_TERMS** (~40 conservative/right-wing keywords)

```
score = (right_count - left_count) / max(1, right_count + left_count)
```

- Score **−1** = far-left language
- Score **0** = neutral/mixed
- Score **+1** = far-right language

Confidence = `min(95, 40 + 10 × total_matched_terms)`

> ⚠️ Scores are algorithmic estimates, not editorial judgements. Always read the original source.

---

## License

MIT
