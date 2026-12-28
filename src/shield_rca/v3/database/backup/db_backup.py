"""Controlled SQLite / DuckDB backup & isolated restore verification (Phase 9.0C).

Never overwrites existing operational databases. Clearly classifies local
same-drive backups as NOT off-device disaster recovery.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_sqlite_database(src_path: Path, backup_dir: Path, *, label: str = "sqlite") -> dict[str, Any]:
    t0 = time.perf_counter_ns()
    src = Path(src_path)
    bdir = Path(backup_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    dst = bdir / f"{label}_{ts}.db"

    con_src = sqlite3.connect(f"file:{src.resolve().as_posix()}?mode=ro", uri=True)
    con_dst = sqlite3.connect(str(dst))
    try:
        con_src.backup(con_dst)
    finally:
        con_dst.close()
        con_src.close()

    digest = _sha256(dst)
    dur_ms = (time.perf_counter_ns() - t0) / 1e6

    # Isolated temp restore verification
    t_res0 = time.perf_counter_ns()
    with tempfile.TemporaryDirectory(prefix="trinetra_db_restore_") as td:
        tmp_restore = Path(td) / "restored.db"
        shutil.copy2(dst, tmp_restore)
        c = sqlite3.connect(f"file:{tmp_restore.as_posix()}?mode=ro", uri=True)
        try:
            integrity = c.execute("PRAGMA integrity_check").fetchone()[0]
            fk_cnt = len(c.execute("PRAGMA foreign_key_check").fetchall())
        finally:
            c.close()
    restore_ms = (time.perf_counter_ns() - t_res0) / 1e6

    meta = {
        "backup_file": dst.name,
        "provider": "sqlite_backup_api",
        "classification": "LOCAL_SAME_DRIVE_BACKUP_NOT_OFF_DEVICE_DR",
        "size_bytes": dst.stat().st_size,
        "sha256": digest,
        "verified": (integrity == "ok" and fk_cnt == 0),
        "integrity_check": integrity,
        "fk_violations": fk_cnt,
        "backup_duration_ms": round(dur_ms, 3),
        "restore_verify_duration_ms": round(restore_ms, 3),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    (bdir / f"{label}_{ts}_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
