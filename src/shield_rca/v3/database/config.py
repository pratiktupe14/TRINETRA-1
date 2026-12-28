"""Typed, validated database configuration for TRINETRA v3.0 (Phase 9.0C).

Never logs or exposes plaintext credentials or complete credential-bearing URLs.
Importing this module opens NO connections and creates NO directories.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

from shield_rca.v3.core.exceptions import V3ConfigError

VALID_DB_BACKENDS = frozenset({"postgresql", "sqlite", "disabled"})


def _parse_bool(raw: Any, default: bool) -> bool:
    if raw is None or raw == "":
        return default
    if isinstance(raw, bool):
        return raw
    s = str(raw).strip().lower()
    if s in {"1", "true", "yes", "on"}:
        return True
    if s in {"0", "false", "no", "off"}:
        return False
    raise V3ConfigError(f"Invalid boolean database setting: {raw!r}")


def _parse_int(raw: Any, name: str, default: int, lo: int, hi: int) -> int:
    if raw is None or raw == "":
        return default
    try:
        v = int(raw)
    except (TypeError, ValueError) as exc:
        raise V3ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if v < lo or v > hi:
        raise V3ConfigError(f"{name} must be between {lo} and {hi}, got {v}")
    return v


def redact_database_url(url: str | None) -> str:
    """Redact username/password from any SQLAlchemy/PostgreSQL URL."""
    if not url:
        return ""
    try:
        parsed = urlparse(url)
        if parsed.password is not None or parsed.username is not None:
            host = parsed.hostname or ""
            port = f":{parsed.port}" if parsed.port else ""
            return f"{parsed.scheme}://[REDACTED]@{host}{port}{parsed.path}"
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    except Exception:
        return re.sub(r"://[^/@]+@", "://[REDACTED]@", url)


@dataclass(frozen=True)
class V3DatabaseConfig:
    db_enabled: bool = False
    backend: str = "postgresql"
    database_url: str | None = None
    pool_size: int = 3
    max_overflow: int = 2
    connection_timeout_s: int = 5
    statement_timeout_ms: int = 10000
    sqlite_offline_path: Path | None = None
    duckdb_path: Path | None = None
    duckdb_memory_limit: str = "256MB"
    duckdb_threads: int = 2
    duckdb_temp_dir: Path | None = None
    backup_root: Path | None = None
    legacy_sqlite_path: Path | None = None

    def to_sanitized_dict(self) -> dict[str, Any]:
        return {
            "db_enabled": self.db_enabled,
            "backend": self.backend,
            "database_url_configured": bool(self.database_url),
            "database_url_redacted": redact_database_url(self.database_url) if self.database_url else None,
            "pool_size": self.pool_size,
            "max_overflow": self.max_overflow,
            "connection_timeout_s": self.connection_timeout_s,
            "statement_timeout_ms": self.statement_timeout_ms,
            "sqlite_offline_configured": self.sqlite_offline_path is not None,
            "duckdb_configured": self.duckdb_path is not None,
            "duckdb_memory_limit": self.duckdb_memory_limit,
            "duckdb_threads": self.duckdb_threads,
            "backup_root_configured": self.backup_root is not None,
            "legacy_sqlite_configured": self.legacy_sqlite_path is not None,
        }


def load_v3_database_config(
    *,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> V3DatabaseConfig:
    env = dict(os.environ if environ is None else environ)
    ovr = dict(overrides or {})

    def _get(k: str, default: Any = None) -> Any:
        return ovr[k] if k in ovr else env.get(k, default)

    backend = str(_get("TRINETRA_V3_DATABASE_BACKEND", "postgresql")).strip().lower()
    if backend not in VALID_DB_BACKENDS:
        raise V3ConfigError(f"Invalid TRINETRA_V3_DATABASE_BACKEND: {backend!r}")

    db_url_raw = _get("TRINETRA_V3_DATABASE_URL")
    db_url = str(db_url_raw).strip() if db_url_raw else None
    db_enabled = _parse_bool(_get("TRINETRA_V3_DB_ENABLED"), False)

    def _opt(k: str) -> Path | None:
        raw = _get(k)
        return Path(str(raw).strip()) if raw and str(raw).strip() else None

    v3_data = _opt("TRINETRA_V3_DATA_ROOT")
    sqlite_path = _opt("TRINETRA_V3_SQLITE_PATH") or (v3_data / "sqlite" / "trinetra_offline.db" if v3_data else None)
    duck_path = _opt("TRINETRA_V3_DUCKDB_PATH") or (v3_data / "duckdb" / "trinetra_analytics.duckdb" if v3_data else None)
    duck_tmp = _opt("TRINETRA_V3_DUCKDB_TMP_DIR") or (v3_data / "tmp" if v3_data else None)
    legacy_path = _opt("TRINETRA_LEGACY_DB_PATH") or Path("artifacts/incidents/cyberheal.db")

    return V3DatabaseConfig(
        db_enabled=db_enabled,
        backend=backend,
        database_url=db_url,
        pool_size=_parse_int(_get("TRINETRA_V3_DB_POOL_SIZE"), "TRINETRA_V3_DB_POOL_SIZE", 3, 1, 20),
        max_overflow=_parse_int(_get("TRINETRA_V3_DB_MAX_OVERFLOW"), "TRINETRA_V3_DB_MAX_OVERFLOW", 2, 0, 10),
        connection_timeout_s=_parse_int(_get("TRINETRA_V3_DB_CONNECTION_TIMEOUT"), "TRINETRA_V3_DB_CONNECTION_TIMEOUT", 5, 1, 60),
        statement_timeout_ms=_parse_int(_get("TRINETRA_V3_DB_STATEMENT_TIMEOUT_MS"), "TRINETRA_V3_DB_STATEMENT_TIMEOUT_MS", 10000, 500, 120000),
        sqlite_offline_path=sqlite_path,
        duckdb_path=duck_path,
        duckdb_memory_limit=str(_get("TRINETRA_V3_DUCKDB_MEMORY_LIMIT", "256MB")).strip(),
        duckdb_threads=_parse_int(_get("TRINETRA_V3_DUCKDB_THREADS"), "TRINETRA_V3_DUCKDB_THREADS", 2, 1, 8),
        duckdb_temp_dir=duck_tmp,
        backup_root=_opt("TRINETRA_BACKUP_ROOT"),
        legacy_sqlite_path=legacy_path,
    )
