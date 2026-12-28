"""Database lifecycle & honest health reporting (no fake CONNECTED states)."""

from __future__ import annotations

import time
from typing import Any

from sqlalchemy import Engine, text

from shield_rca.v3.database.config import V3DatabaseConfig, redact_database_url


def check_sqlalchemy_health(engine: Engine | None, config: V3DatabaseConfig) -> dict[str, Any]:
    if not config.database_url and engine is None:
        return {
            "provider": config.backend,
            "status": "UNCONFIGURED",
            "connected": False,
            "latency_ms": None,
            "url_redacted": None,
            "detail": "TRINETRA_V3_DATABASE_URL is not configured; PostgreSQL server not detected locally.",
        }
    if engine is None:
        return {
            "provider": config.backend,
            "status": "UNAVAILABLE",
            "connected": False,
            "latency_ms": None,
            "url_redacted": redact_database_url(config.database_url),
            "detail": "Database engine has not been initialized.",
        }
    t0 = time.perf_counter_ns()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        lat_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "provider": engine.dialect.name,
            "status": "HEALTHY",
            "connected": True,
            "latency_ms": round(lat_ms, 3),
            "url_redacted": redact_database_url(str(engine.url)),
            "detail": "SELECT 1 succeeded.",
        }
    except Exception as exc:
        return {
            "provider": config.backend,
            "status": "UNAVAILABLE",
            "connected": False,
            "latency_ms": None,
            "url_redacted": redact_database_url(config.database_url),
            "detail": f"Connection failed: {type(exc).__name__}",
        }
