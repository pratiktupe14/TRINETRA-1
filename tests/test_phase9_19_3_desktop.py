"""Phase 9.19.3 Desktop Runtime, Portability, Migration & Packaging Tests (DESK01-DESK45)."""

from __future__ import annotations

import hashlib
import json
import socket
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

from shield_rca.v3.core.exceptions import V3PathSecurityError
from shield_rca.v3.core.portable_paths import (
    USER_DATA_SUBDIRS,
    execute_migration,
    get_portable_paths,
    preview_migration,
    rollback_migration,
)
from shield_rca.v3.desktop.backend_manager import (
    ManagedBackend,
    find_free_loopback_port,
    is_loopback_port_listening,
    redact_secret_text,
)
from shield_rca.v3.desktop.desktop_app import build_about_payload, find_edge_webview_host
from shield_rca.v3.desktop.first_run import FirstRunSetupManager, discover_runtime_capabilities
from shield_rca.v3.desktop.single_instance import SingleInstanceGuard
from shield_rca.v3.desktop.universal_viewer_bridge import DesktopViewerBridge

ROOT = Path(__file__).resolve().parents[1]


def test_desk_portable_paths_modes_unicode_spaces_and_traversal(tmp_path: Path) -> None:
    """DESK19/20/21/22: Support Unicode (Hindi/Marathi), spaces, no D: drive, and block traversal."""
    unicode_root = tmp_path / "TRINETRA सुरक्षा जांच test"
    paths = get_portable_paths(mode="installed", app_root=ROOT, data_root=unicode_root)
    assert paths.to_dict()["has_d_drive_dependency"] is False
    created = paths.ensure_dirs()
    assert set(USER_DATA_SUBDIRS).issubset(set(created))
    assert (unicode_root / "databases").exists()

    safe_p = paths.resolve_safe("exports", "रिपोर्ट 2026.csv", for_write=True)
    assert "exports" in str(safe_p)

    with pytest.raises(V3PathSecurityError):
        paths.resolve_safe("exports", "../secret.txt", for_write=True)
    with pytest.raises(V3PathSecurityError):
        paths.resolve_safe("exports", str(tmp_path / "abs.txt"), for_write=True)


def test_desk_migration_preview_backup_checksum_and_rollback(tmp_path: Path) -> None:
    """Optional migration assistant: preview, require confirm, backup, SHA-256 verify, rollback."""
    src = tmp_path / "src_data"
    dst = tmp_path / "dst_data"
    bkp = tmp_path / "backups"
    src.mkdir(); dst.mkdir()
    (src / "new_file.txt").write_text("hello सुरक्षा", encoding="utf-8")
    (src / "shared.txt").write_text("new_version", encoding="utf-8")
    (dst / "shared.txt").write_text("old_version", encoding="utf-8")

    prev = preview_migration(src, dst)
    assert prev["status"] == "PREVIEW_READY"
    assert prev["file_count"] == 2
    assert prev["conflicts"] == 1

    with pytest.raises(PermissionError):
        execute_migration(src, dst, bkp, confirmed=False)

    mig = execute_migration(src, dst, bkp, confirmed=True)
    assert mig["status"] == "MIGRATED_VERIFIED"
    assert mig["source_preserved"] is True
    assert (dst / "shared.txt").read_text(encoding="utf-8") == "new_version"
    assert (src / "shared.txt").read_text(encoding="utf-8") == "new_version"

    rb = rollback_migration(Path(mig["manifest_path"]), dst)
    assert rb["status"] == "ROLLED_BACK"
    assert rb["restored"] == 1 and rb["removed"] == 1
    assert (dst / "shared.txt").read_text(encoding="utf-8") == "old_version"
    assert not (dst / "new_file.txt").exists()


def test_desk_single_instance_lock_and_release(tmp_path: Path) -> None:
    """DESK03: Reject duplicate instance lock until primary releases."""
    lock = tmp_path / "inst.lock"
    g1 = SingleInstanceGuard(lock_file=lock)
    g2 = SingleInstanceGuard(lock_file=lock)
    assert g1.acquire() is True
    assert g2.acquire() is False
    g1.release()
    assert g2.acquire() is True
    g2.release()


def test_desk_managed_backend_lifecycle_port_conflict_timeout_and_crash_restart(tmp_path: Path) -> None:
    """DESK04/05/06/07/08/09/38: Real ephemeral loopback server start, conflict, restart, stop."""
    paths = get_portable_paths(mode="test", app_root=ROOT, data_root=tmp_path / "app_data")

    # 1. Occupy a port to prove port-conflict fallback allocates a free port
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    busy_port = blocker.getsockname()[1]
    try:
        alt_port = find_free_loopback_port(preferred=busy_port)
        assert alt_port != busy_port
    finally:
        blocker.close()

    # 2. Real tiny loopback HTTP sidecar script (instant startup, tests full lifecycle cleanly!)
    srv_script = tmp_path / "mini_health.py"
    srv_script.write_text(
        "import sys\n"
        "from http.server import BaseHTTPRequestHandler, HTTPServer\n"
        "class H(BaseHTTPRequestHandler):\n"
        "    def do_GET(self):\n"
        "        self.send_response(200); self.end_headers(); self.wfile.write(b'{\"status\":\"ok\"}')\n"
        "    def log_message(self, *a): pass\n"
        "HTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()\n",
        encoding="utf-8",
    )
    mb = ManagedBackend(
        paths=paths,
        command_override=[sys.executable, str(srv_script), "{PORT}"],
        startup_timeout_s=10.0,
        max_restarts=1,
    )
    diag = mb.start()
    assert diag["running"] is True
    assert diag["host"] == "127.0.0.1"
    assert diag["token_exposed_in_diagnostics"] is False
    tok = mb.get_session_token_header()["X-TRINETRA-Token"]
    assert tok not in json.dumps(diag)
    assert "[REDACTED_SESSION_TOKEN]" in redact_secret_text(f"err {tok}", tok)
    assert is_loopback_port_listening(mb.port) is True

    # Simulate unexpected crash -> controlled restart succeeds once
    mb._proc.kill()
    mb._proc.wait(timeout=5)
    assert mb.is_running() is False
    assert mb.restart_if_crashed() is True
    assert mb.is_running() is True
    assert mb.restart_count == 1

    # Graceful stop releases port cleanly
    assert mb.stop() is True
    assert is_loopback_port_listening(mb.port) is False

    # 3. Readiness timeout check with non-listening process
    bad_script = tmp_path / "hang.py"
    bad_script.write_text("import time; time.sleep(5)\n", encoding="utf-8")
    mb_bad = ManagedBackend(
        paths=paths,
        command_override=[sys.executable, str(bad_script)],
        startup_timeout_s=1.0,
    )
    with pytest.raises(RuntimeError, match="timed out"):
        mb_bad.start()
    assert mb_bad.is_running() is False


def test_desk_first_run_empty_db_caps_and_viewer_bridge(tmp_path: Path) -> None:
    """DESK01/02/11/12/15/30: First-run empty DB, capabilities, Viewer save & overwrite guard."""
    paths = get_portable_paths(
        mode="test",
        app_root=ROOT,
        data_root=tmp_path / "user_local",
        dataset_root=tmp_path / "missing_ds",
        model_root=tmp_path / "missing_models",
    )
    setup = FirstRunSetupManager(paths)
    assert setup.is_first_run() is True
    cfg = setup.complete_setup(privacy_telemetry_opt_in=False)
    assert setup.is_first_run() is False
    assert cfg["safe_mode"] is True
    assert cfg["db"]["journal_mode"].lower() == "wal"
    assert cfg["db"]["integrity"] == "ok"
    assert cfg["capabilities"]["dataset_status"] == "DATASET_MISSING"
    assert cfg["capabilities"]["model_status"] == "MODEL_UNAVAILABLE"

    # Confirm zero synthetic incidents table/rows populated
    con = sqlite3.connect(str(setup.db_path))
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "incidents" not in tables
    finally:
        con.close()

    # DesktopViewerBridge save, redaction, overwrite guard, SHA-256
    bridge = DesktopViewerBridge(paths)
    rows = [{"id": "001", "lang": "हिंदी मराठी", "secret": "password=LeakCheck99"}]
    exp = bridge.save_export_to_approved_root(rows, fmt="csv", filename="desk_out.csv")
    assert exp["status"] == "OK"
    out_p = Path(exp["path"])
    assert exp["output_sha256"] == hashlib.sha256(out_p.read_bytes()).hexdigest()
    assert "LeakCheck99" not in out_p.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        bridge.save_export_to_approved_root(rows, fmt="csv", filename="desk_out.csv", overwrite_confirmed=False)


def test_desk_packaging_specs_icon_sbom_and_webview2() -> None:
    """Validate branded icon, PyInstaller spec, NSIS script, Tauri config, SBOM & WebView2 host."""
    assert (ROOT / "packaging" / "assets" / "trinetra_icon.ico").stat().st_size > 1024
    spec_txt = (ROOT / "packaging" / "pyinstaller" / "trinetra_core.spec").read_text(encoding="utf-8")
    assert '"scapy"' in spec_txt and '"psycopg"' in spec_txt and "console=False" in spec_txt
    nsi_txt = (ROOT / "packaging" / "installer" / "trinetra_research_preview.nsi").read_text(encoding="utf-8")
    assert "RequestExecutionLevel user" in nsi_txt
    assert "UNSIGNED_RESEARCH_PREVIEW" in nsi_txt
    assert "DO NOT delete $LOCALAPPDATA\\TRINETRA" in nsi_txt
    tauri = json.loads((ROOT / "packaging" / "tauri" / "tauri.conf.json").read_text(encoding="utf-8"))
    assert tauri["bundle"]["windows"]["nsis"]["installMode"] == "currentUser"
    sbom = json.loads((ROOT / "packaging" / "licenses" / "sbom_cyclonedx.json").read_text(encoding="utf-8"))
    assert sbom["bomFormat"] == "CycloneDX" and len(sbom["components"]) >= 100
    about = build_about_payload()
    assert about["safe_mode"] is True and about["host_remediation"] == "HOST_DISABLED"
    assert find_edge_webview_host() is not None
    caps = discover_runtime_capabilities(get_portable_paths(mode="test"))
    assert caps["safe_mode"] is True
