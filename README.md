# Scraper Pipeline (`scraper_pipeline`)

A Python data collection, cleaning, persistence, and API foundation built as **Project 4: Web Scraping & Data Pipeline** on the path toward AI engineering systems (RAG assistants and AI workflow automation).

## Current Project Status

**Milestone 1 (Project Foundation — Configuration, Logging, Packaging & Documentation)** is complete. Scraping, transformation, database persistence, scheduling, and FastAPI endpoints are staged for subsequent milestones.

## Technology Stack

- **Language & Core Validation:** Python 3.11+, `pydantic`, `pydantic-settings`
- **HTTP & HTML Parsing:** `httpx`, `beautifulsoup4`
- **Data Cleaning & Transformation:** `pandas`
- **Database & Migrations:** PostgreSQL, `sqlalchemy`, `psycopg2-binary`, `alembic`
- **API & Scheduling:** `fastapi`, `uvicorn`, `apscheduler`
- **Testing:** `pytest`, `pytest-mock`

## Project Objectives

1. Establish a clean, reproducible `src/`-layout Python package with strict environment validation and rotating logs.
2. Collect structured data reliably from target web sources with retry/backoff and rate-limit awareness.
3. Clean, normalize, and deduplicate records with Pandas before storing them idempotently in PostgreSQL via SQLAlchemy 2.0.
4. Expose processed data through a FastAPI service and run recurring collection jobs on a schedule.
5. Create a dependable data layer that feeds downstream RAG pipelines (Project 5) and AI agents/automation (Project 6).

## Architecture Overview

The system follows a modular ETL + API architecture separating configuration, observability, domain errors, and future pipeline stages:

- **Configuration (`config.py`):** Validates environment variables and `.env` values via Pydantic `BaseSettings` and caches the singleton instance with `get_settings()`.
- **Logging (`logging_setup.py`):** Configures idempotent console (`StreamHandler`) and rotating file (`RotatingFileHandler`, 5 MB max, 3 backups, UTF-8) logging for the `scraper_pipeline` logger.
- **Exceptions (`exceptions.py`):** Defines domain-specific error types (`PipelineError`, `FetchError`, `ParseError`, `TransformError`, `StorageError`).
- **Planned Layers:** `fetcher.py` (HTTPX), `parser.py` (BeautifulSoup), `transformer.py` (Pandas), `models.py` / `db.py` (SQLAlchemy + PostgreSQL), `pipeline.py` / `scheduler.py` (orchestration + APScheduler), and `api/` (FastAPI).

## Project Directory Structure

```text
Web-Scraping-Data-Pipeline/
├── src/
│   └── scraper_pipeline/
│       ├── __init__.py
│       ├── api/
│       │   └── __init__.py
│       ├── config.py
│       ├── exceptions.py
│       └── logging_setup.py
├── tests/
│   ├── __init__.py
│   ├── fixtures/
│   │   └── .gitkeep
│   ├── test_config.py
│   └── test_logging_setup.py
├── logs/
│   └── .gitkeep
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── LICENSE