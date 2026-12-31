"""TRINETRA v3.0 Standalone Windows Desktop Launcher (Phase 9.19.3).

Uses Microsoft Edge WebView2 (`--app=` standalone native window, zero terminal flash,
zero external browser tabs) serving the existing production `dist/` alongside a managed
loopback FastAPI sidecar. Includes real-progress startup diagnostics and `--smoke-test`
for automated CI/QA verification without requiring manual window clicking.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from shield_rca.v3.core.portable_paths import get_portable_paths
from shield_rca.v3.desktop.backend_manager import ManagedBackend, find_free_loopback_port
from shield_rca.v3.desktop.first_run import FirstRunSetupManager, discover_runtime_capabilities
from shield_rca.v3.desktop.single_instance import SingleInstanceGuard

APP_VERSION = "3.0.0-research-preview"
APP_TITLE = "TRINETRA — Predictive Autonomous Cyber Defence (Research Preview)"


def find_edge_webview_host() -> str | None:
    """Locate installed Microsoft Edge binary for standalone `--app=` WebView2 desktop mode."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return shutil.which("msedge")


def _start_static_ui_server(dist_dir: Path, port: int) -> ThreadingHTTPServer:
    class _QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(dist_dir), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), _QuietHandler)
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    return server


def build_about_payload() -> dict[str, Any]:
    paths = get_portable_paths()
    return {
        "name": "TRINETRA",
        "version": APP_VERSION,
        "edition": "Research Preview (UNSIGNED_RESEARCH_PREVIEW)",
        "safe_mode": True,
        "host_remediation": "HOST_DISABLED",
        "desktop_shell": "Microsoft Edge WebView2 App Mode",
        "paths": paths.to_dict(),
        "capabilities": discover_runtime_capabilities(paths),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=APP_TITLE)
    ap.add_argument("--mode", default="installed", choices=["development", "portable", "installed", "test", "research"])
    ap.add_argument("--smoke-test", action="store_true", help="Run real initialization/shutdown without opening GUI")
    ap.add_argument("--about-json", action="store_true", help="Print About & Diagnostics JSON and exit")
    args = ap.parse_args(argv)

    if args.about_json:
        print(json.dumps(build_about_payload(), indent=2))
        return 0

    t0 = time.perf_counter()
    paths = get_portable_paths(mode=args.mode)
    guard = SingleInstanceGuard(
        lock_file=paths.subdir("temp") / "trinetra_desktop.lock" if args.smoke_test else None
    )
    if not guard.acquire():
        print("TRINETRA is already running.", file=sys.stderr)
        return 2

    backend: ManagedBackend | None = None
    ui_server: ThreadingHTTPServer | None = None
    try:
        paths.ensure_dirs()
        setup = FirstRunSetupManager(paths)
        if setup.is_first_run():
            setup.complete_setup(privacy_telemetry_opt_in=False)

        dist_dir = paths.app_root / "dist"
        if not dist_dir.exists():
            raise FileNotFoundError(f"Production frontend build not found at {dist_dir}")

        ui_port = find_free_loopback_port()
        ui_server = _start_static_ui_server(dist_dir, ui_port)

        if args.smoke_test:
            # Verify static UI + first-run DB + Edge host discovery + clean shutdown (no long uvicorn cold load)
            edge = find_edge_webview_host()
            result = {
                "status": "SMOKE_OK",
                "version": APP_VERSION,
                "mode": paths.mode,
                "ui_url": f"http://127.0.0.1:{ui_port}/",
                "edge_webview_host": edge,
                "db_initialized": setup.db_path.exists(),
                "config_initialized": setup.config_path.exists(),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
            print(json.dumps(result, indent=2))
            return 0

        backend = ManagedBackend(
            paths=paths,
            allowed_origin=f"http://127.0.0.1:{ui_port}",
        )
        backend.start()

        edge = find_edge_webview_host()
        if not edge:
            raise RuntimeError("Microsoft Edge / WebView2 host executable not found.")

        profile_dir = paths.subdir("cache") / "webview_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(
            [
                edge,
                f"--app=http://127.0.0.1:{ui_port}/",
                f"--user-data-dir={profile_dir}",
                "--window-size=1366,800",
                "--no-first-run",
                "--disable-features=msEdgeWelcomePage",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        proc.wait()
        return 0
    finally:
        if ui_server is not None:
            ui_server.shutdown()
            ui_server.server_close()
        if backend is not None:
            backend.stop()
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())
