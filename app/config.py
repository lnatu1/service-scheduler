"""Application configuration.

All values can be overridden through environment variables so the same code
runs unchanged in local development, CI, and production.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # SQLite by default (zero-dependency, persistent on disk). Point this at a
    # PostgreSQL DSN in production, e.g. postgresql+psycopg://user:pass@host/db
    database_url: str = os.getenv(
        "SCHEDULER_DATABASE_URL", "sqlite:///./scheduler.db"
    )
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    service_name: str = "service-scheduler"
    api_version: str = "v1"


settings = Settings()
