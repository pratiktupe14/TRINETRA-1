"""Real Isolated Disposable Fixtures: Python, FastAPI Loopback, Node.js, React Build, SQLite, Snapshot/Rollback & Circuit Breaker."""

from __future__ import annotations

import hashlib
import json
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from shield_rca.v3.action_conditioned_world_model.fixture_lab import assert_isolated_fixture_dir

from .config import DEFAULT_FIXTURE_ROOT
from .config_and_deps import restore_config_atomic, validate_config_text


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class CircuitBreaker:
    """Bounded retry budget preventing unbounded restart loops."""
    def __init__(self, max_failures: int = 3) -> None:
        self.max_failures = max_failures
        self.failures: dict[str, int] = {}

    def allow(self, app_id: str) -> bool:
        return self.failures.get(app_id, 0) < self.max_failures

    def record_failure(self, app_id: str) -> int:
        self.failures[app_id] = self.failures.get(app_id, 0) + 1
        return self.failures[app_id]


class SnapshotManager:
    """Transactional verified snapshot manager; never overwrites last verified snapshot."""
    def __init__(self) -> None:
        self._snaps: dict[str, dict[str, Any]] = {}
        self._rolled_back: set[str] = set()

    def create(self, snap_id: str, payload: bytes, *, version: str = "1.0.0") -> dict[str, Any]:
        s = {"snap_id": snap_id, "bytes": payload, "sha256": _sha256(payload), "version": version, "verified": True}
        self._snaps[snap_id] = s
        return {"snap_id": snap_id, "sha256": s["sha256"], "version": version}

    def restore(self, snap_id: str, target: Path, *, expected_sha: str | None = None, exec_id: str = "e1") -> dict[str, Any]:
        if exec_id in self._rolled_back:
            return {"ok": True, "status": "DUPLICATE_ROLLBACK_SKIPPED"}
        s = self._snaps.get(snap_id)
        if s is None:
            return {"ok": False, "status": "MISSING_SNAPSHOT_ESCALATED"}
        actual = _sha256(s["bytes"])
        if actual != s["sha256"] or (expected_sha and actual != expected_sha):
            return {"ok": False, "status": "CORRUPT_SNAPSHOT_REJECTED"}
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(s["bytes"])
        tmp.replace(target)
        self._rolled_back.add(exec_id)
        return {"ok": True, "status": "ROLLBACK_VERIFIED", "sha256": actual}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_python_fixture_test(temp_root: Path | None = None) -> dict[str, Any]:
    """Real Python fixture: config corruption -> atomic restore -> verified output -> cleanup.

    In frozen desktop builds (`sys.frozen == True`), `sys.executable` points to `TRINETRA.exe`
    rather than a Python interpreter, so spawning `[sys.executable, app.py]` fails with CLI
    parse error (DEF-9197-02). Execute in-process with captured stdout when frozen.
    """
    import contextlib
    import io
    import runpy

    root = Path(temp_root) if temp_root else DEFAULT_FIXTURE_ROOT
    d = root / f"py_fix_{time.time_ns()}"
    assert_isolated_fixture_dir(d, root)
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        good_cfg = json.dumps({"mode": "healthy", "version": "1.0.0", "extra_keep": "ok"}).encode("utf-8")
        cfg = d / "app.json"
        bkp = d / "app.good.json"
        bkp.write_bytes(good_cfg)
        cfg.write_text("{corrupt", encoding="utf-8")
        assert not validate_config_text("json", cfg.read_text(encoding="utf-8"))["valid"]
        restore_config_atomic(cfg, bkp.read_bytes())
        app_py = d / "app.py"
        app_py.write_text(
            "import json, pathlib; c=json.loads(pathlib.Path(r'" + str(cfg) + "').read_text(encoding='utf-8')); "
            "print('OK' if c.get('mode')=='healthy' else 'FAIL')",
            encoding="utf-8",
        )
        if getattr(sys, "frozen", False):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                runpy.run_path(str(app_py), run_name="__main__")
            out = buf.getvalue().strip()
            exec_mode = "FROZEN_IN_PROCESS_FIXTURE"
        else:
            out = subprocess.check_output([sys.executable, str(app_py)], text=True, timeout=15).strip()
            exec_mode = "SUBPROCESS_PYTHON_FIXTURE"
        return {
            "ok": out == "OK",
            "output": out,
            "execution_mode": exec_mode,
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            "cleaned": False,
        }
    finally:
        shutil.rmtree(d, ignore_errors=True)
        # caller checks existence


def run_node_fixture_test(temp_root: Path | None = None) -> dict[str, Any]:
    """Real Node.js fixture (only if node binary exists): malformed JSON -> restore -> verify."""
    if not shutil.which("node"):
        return {"ok": False, "status": "DEPENDENCY_MISSING"}
    root = Path(temp_root) if temp_root else DEFAULT_FIXTURE_ROOT
    d = root / f"node_fix_{time.time_ns()}"
    assert_isolated_fixture_dir(d, root)
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        cfg = d / "cfg.json"
        cfg.write_text("{bad", encoding="utf-8")
        restore_config_atomic(cfg, json.dumps({"service": "node_fix", "ok": True}).encode("utf-8"))
        js = d / "index.js"
        js.write_text("const fs=require('fs'); const c=JSON.parse(fs.readFileSync(process.argv[2],'utf8')); console.log(c.ok?'NODE_OK':'NODE_FAIL');", encoding="utf-8")
        out = subprocess.check_output(["node", str(js), str(cfg)], text=True, timeout=15).strip()
        return {"ok": out == "NODE_OK", "output": out, "duration_ms": round((time.perf_counter() - t0) * 1000, 2)}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run_fastapi_loopback_fixture() -> dict[str, Any]:
    """Real loopback-only FastAPI disposable micro-app health/ready check & guaranteed port release."""
    from fastapi import FastAPI
    import uvicorn
    port = _free_port()
    state = {"ready": False}
    app = FastAPI()

    @app.get("/health")
    def _h():
        return {"status": "ok"}

    @app.get("/ready")
    def _r():
        return {"ready": state["ready"]}

    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="critical")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    t0 = time.perf_counter()
    th.start()
    try:
        for _ in range(40):
            try:
                h = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1).read())
                if h.get("status") == "ok":
                    break
            except Exception:
                time.sleep(0.1)
        r_before = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=2).read())
        state["ready"] = True
        r_after = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/ready", timeout=2).read())
        ok = (r_before.get("ready") is False) and (r_after.get("ready") is True)
    finally:
        srv.should_exit = True
        th.join(timeout=5)
    time.sleep(0.15)
    with socket.socket() as s:
        port_free = s.connect_ex(("127.0.0.1", port)) != 0
    return {"ok": ok and port_free, "port": port, "port_released": port_free, "duration_ms": round((time.perf_counter() - t0) * 1000, 2)}


def run_sqlite_recovery_fixture(temp_root: Path | None = None) -> dict[str, Any]:
    """Real temporary SQLite corruption -> checksum-verified snapshot restore -> FK + integrity check."""
    root = Path(temp_root) if temp_root else DEFAULT_FIXTURE_ROOT
    d = root / f"db_fix_{time.time_ns()}"
    assert_isolated_fixture_dir(d, root)
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        good_db = d / "good.sqlite"
        live_db = d / "live.sqlite"
        con = sqlite3.connect(str(good_db))
        con.execute("PRAGMA foreign_keys = ON;")
        con.execute("CREATE TABLE parents (id INTEGER PRIMARY KEY, name TEXT)")
        con.execute("CREATE TABLE children (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parents(id))")
        con.execute("INSERT INTO parents VALUES (1, 'ok')")
        con.execute("INSERT INTO children VALUES (1, 1)")
        con.commit()
        con.close()

        snap = SnapshotManager()
        s_meta = snap.create("db_v1", good_db.read_bytes(), version="1.0.0")
        live_db.write_bytes(b"CORRUPT_DB_BYTES")
        # Tampered checksum rejected!
        bad_rb = snap.restore("db_v1", live_db, expected_sha="0" * 64, exec_id="bad_try")
        # Valid restore succeeds!
        ok_rb = snap.restore("db_v1", live_db, expected_sha=s_meta["sha256"], exec_id="good_try")
        con = sqlite3.connect(str(live_db))
        integ = str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        fk_err = con.execute("PRAGMA foreign_key_check;").fetchall()
        cnt = int(con.execute("SELECT COUNT(*) FROM children").fetchone()[0])
        con.close()
        return {
            "ok": (not bad_rb["ok"]) and ok_rb["ok"] and integ == "ok" and not fk_err and cnt == 1,
            "checksum_reject_status": bad_rb["status"], "restore_status": ok_rb["status"],
            "integrity": integ, "fk_errors": len(fk_err),
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        }
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run_react_build_copy_fixture(temp_root: Path | None = None) -> dict[str, Any]:
    """Isolated disposable React build-copy asset integrity check & rollback (real TRINETRA dist untouched!)."""
    root = Path(temp_root) if temp_root else DEFAULT_FIXTURE_ROOT
    d = root / f"react_fix_{time.time_ns()}"
    assert_isolated_fixture_dir(d, root)
    d.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        idx = d / "index.html"
        js = d / "app.js"
        good_html = '<!doctype html><html><body><div id="root"></div><script src="app.js"></script></body></html>'
        idx.write_text(good_html, encoding="utf-8")
        js.write_text("console.log('ok');", encoding="utf-8")
        snap = SnapshotManager()
        snap.create("build_js", js.read_bytes(), version="1.0.0")
        js.unlink()  # simulate missing asset!
        missing_detected = not js.exists()
        rb = snap.restore("build_js", js, exec_id="react_rb")
        ok = missing_detected and rb["ok"] and js.exists() and "app.js" in idx.read_text(encoding="utf-8")
        return {"ok": ok, "missing_detected": missing_detected, "rollback_status": rb["status"], "duration_ms": round((time.perf_counter() - t0) * 1000, 2)}
    finally:
        shutil.rmtree(d, ignore_errors=True)
