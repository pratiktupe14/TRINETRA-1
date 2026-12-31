"""First-Run Setup Wizard Backend & Empty Per-User Database Initializer (Phase 9.19.3).

Strictly avoids copying the developer's operational `cyberheal.db` or populating fake
incidents/alerts. Optional datasets and AI models may be skipped cleanly.
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.core.portable_paths import PortablePaths, get_portable_paths

CONFIG_FILENAME = "desktop_setup.json"
APP_DB_FILENAME = "trinetra_desktop_state.sqlite"
SCHEMA_VERSION = 1

DESKTOP_INIT_SQL = """
CREATE TABLE IF NOT EXISTS desktop_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS desktop_audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at_utc TEXT NOT NULL
);
"""


def discover_runtime_capabilities(paths: PortablePaths) -> dict[str, Any]:
    """Honestly discover installed Python capabilities & optional dataset/model availability."""
    mods = {}
    for name in ("duckdb", "polars", "pyarrow", "openpyxl", "reportlab", "yaml", "sigma", "yara", "torch", "sklearn"):
        mods[name] = "AVAILABLE" if importlib.util.find_spec(name) else "DEPENDENCY_MISSING"

    ds_status = "UNCONFIGURED"
    if paths.dataset_root is not None:
        ds_status = "AVAILABLE" if paths.dataset_root.exists() else "DATASET_MISSING"

    mdl_status = "MODEL_UNAVAILABLE"
    if paths.model_root is not None:
        if paths.model_root.exists():
            pts = list(paths.model_root.glob("*.pt"))
            mdl_status = "AVAILABLE" if pts else "MODEL_UNAVAILABLE"
    else:
        default_wm = paths.app_root / "artifacts" / "world_model" / "best_model.pt"
        if default_wm.exists():
            mdl_status = "AVAILABLE_LOCAL_DEV"

    ai_pack_status = "MODEL_PACK_UNAVAILABLE"
    try:
        from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager
        ai_pack_status = OfflineAIPackManager(paths).get_status().get("status", "MODEL_PACK_UNAVAILABLE")
    except Exception:
        ai_pack_status = "MODEL_PACK_UNAVAILABLE"

    return {
        "edition": "RESEARCH_PREVIEW",
        "safe_mode": True,
        "host_remediation": "HOST_DISABLED",
        "gpu_status": "OPTIONAL_DISABLED_CPU_MODE",
        "dataset_status": ds_status,
        "model_status": mdl_status,
        "ai_pack_status": ai_pack_status,
        "modules": mods,
        "data_root_free_mb": paths.disk_free_mb("data_root"),
    }


class FirstRunSetupManager:
    """Manages idempotent first-run initialization and empty database creation."""

    def __init__(self, paths: PortablePaths | None = None) -> None:
        self.paths = paths or get_portable_paths(mode="installed")

    @property
    def config_path(self) -> Path:
        return self.paths.subdir("config") / CONFIG_FILENAME

    @property
    def db_path(self) -> Path:
        return self.paths.subdir("databases") / APP_DB_FILENAME

    def is_first_run(self) -> bool:
        return not self.config_path.exists()

    def initialize_empty_db(self) -> dict[str, Any]:
        """Initialize an empty per-user SQLite WAL database (zero fake incidents!)."""
        self.paths.ensure_dirs()
        now_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        con = sqlite3.connect(str(self.db_path), timeout=5)
        try:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(DESKTOP_INIT_SQL)
            con.execute(
                "INSERT OR REPLACE INTO desktop_meta(key, value, updated_at_utc) VALUES(?, ?, ?)",
                ("schema_version", str(SCHEMA_VERSION), now_utc),
            )
            con.execute(
                "INSERT OR REPLACE INTO desktop_meta(key, value, updated_at_utc) VALUES(?, ?, ?)",
                ("edition", "TRINETRA 3.0.0 Research Preview", now_utc),
            )
            con.execute(
                "INSERT INTO desktop_audit_events(event_type, detail, created_at_utc) VALUES(?, ?, ?)",
                ("DESKTOP_DB_INIT", "Empty per-user desktop DB initialized (zero synthetic records).", now_utc),
            )
            con.commit()
            ic = con.execute("PRAGMA integrity_check").fetchone()[0]
            jmode = con.execute("PRAGMA journal_mode").fetchone()[0]
            rows = con.execute("SELECT COUNT(*) FROM desktop_audit_events").fetchone()[0]
        finally:
            con.close()
        return {"db_path": str(self.db_path), "schema_version": SCHEMA_VERSION, "journal_mode": jmode, "integrity": ic, "audit_rows": rows}

    def complete_setup(
        self,
        *,
        privacy_telemetry_opt_in: bool = False,
        dataset_root: str | None = None,
        model_root: str | None = None,
    ) -> dict[str, Any]:
        """Persist user setup choices and initialize empty local storage cleanly."""
        self.paths.ensure_dirs()
        db_info = self.initialize_empty_db()
        caps = discover_runtime_capabilities(self.paths)
        cfg = {
            "schema_version": SCHEMA_VERSION,
            "completed_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "mode": self.paths.mode,
            "edition": "TRINETRA 3.0.0 Research Preview",
            "research_only": True,
            "safe_mode": True,
            "offline_only": True,
            "privacy_telemetry_opt_in": bool(privacy_telemetry_opt_in),
            "optional_dataset_root": dataset_root or None,
            "optional_model_root": model_root or None,
            "data_root": str(self.paths.data_root),
            "capabilities": caps,
            "db": db_info,
        }
        tmp = self.config_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        tmp.replace(self.config_path)
        return cfg

    def load_setup(self) -> dict[str, Any] | None:
        if not self.config_path.exists():
            return None
        return json.loads(self.config_path.read_text(encoding="utf-8"))
