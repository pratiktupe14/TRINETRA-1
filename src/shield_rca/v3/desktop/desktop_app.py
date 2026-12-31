"""TRINETRA v3.0 Standalone Windows Desktop Launcher (Phase 9.19.3.1).

Architecture classification (honest):
- Active runtime: `EDGE_APP_MODE` (`msedge.exe --app=` standalone desktop window, zero normal browser tab,
  zero manually operated terminal).
- Alternative scaffolds: `EMBEDDED_WEBVIEW2` (requires `pywebview` / native host) and
  `TAURI_NATIVE_SHELL` (`packaging/tauri/tauri.conf.json`, requires Rust/Cargo/MSVC).

Frozen-mode safety (`sys.frozen` / `sys._MEIPASS`):
- Calls `multiprocessing.freeze_support()` on entry.
- Supports explicit `--run-backend --port <P>` worker mode so the frozen `TRINETRA.exe`
  runs Uvicorn/FastAPI directly without recursively launching another GUI window or
  requiring any external system Python interpreter.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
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
DESKTOP_ARCH = "EDGE_APP_MODE"


def get_bundle_root() -> Path:
    """Resolve immutable bundled resource directory in both frozen PyInstaller and source modes."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[4]


def find_edge_webview_host() -> str | None:
    """Locate installed Microsoft Edge binary for standalone `--app=` desktop mode."""
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return shutil.which("msedge")


def _start_static_ui_server(
    dist_dir: Path,
    port: int,
    *,
    desktop_config: dict[str, Any] | None = None,
) -> ThreadingHTTPServer:
    cfg_bytes = json.dumps(desktop_config or {}).encode("utf-8")

    class _SpaHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(dist_dir), **kwargs)

        def do_GET(self):
            clean = self.path.split("?", 1)[0]
            if clean == "/__desktop_config.json":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(cfg_bytes)))
                self.end_headers()
                self.wfile.write(cfg_bytes)
                return
            rel = clean.lstrip("/")
            if rel and not (dist_dir / rel).exists() and "." not in Path(rel).name:
                self.path = "/index.html"
            return super().do_GET()

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), _SpaHandler)
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    return server


def build_about_payload() -> dict[str, Any]:
    bundle_root = get_bundle_root()
    paths = get_portable_paths(app_root=bundle_root)
    return {
        "name": "TRINETRA",
        "version": APP_VERSION,
        "edition": "Research Preview (UNSIGNED_RESEARCH_PREVIEW)",
        "frozen": bool(getattr(sys, "frozen", False)),
        "bundle_root": str(bundle_root),
        "safe_mode": True,
        "host_remediation": "HOST_DISABLED",
        "desktop_architecture": DESKTOP_ARCH,
        "desktop_shell": "Microsoft Edge App Mode (msedge.exe --app=)",
        "embedded_webview2_active": False,
        "tauri_native_shell_status": "SCAFFOLD_ONLY_RUST_MISSING",
        "paths": paths.to_dict(),
        "capabilities": discover_runtime_capabilities(paths),
    }


def _run_backend_worker(port: int) -> int:
    """Explicit backend worker entrypoint (runs inside frozen TRINETRA.exe without recursive GUI!)."""
    t_worker = time.perf_counter()
    prof_path = os.environ.get("TRINETRA_STARTUP_PROFILE_PATH", "").strip()
    stages: dict[str, Any] = {"frozen": bool(getattr(sys, "frozen", False)), "port": int(port)}
    bundle_root = get_bundle_root()
    if not getattr(sys, "frozen", False):
        for sub in ("src", "configs"):
            p = str(bundle_root / sub)
            if p not in sys.path:
                sys.path.insert(0, p)
    t0 = time.perf_counter()
    import uvicorn
    stages["import_uvicorn_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    t0 = time.perf_counter()
    from api.main import app as fastapi_app
    stages["import_api_main_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    stages["heavy_modules_loaded_at_boot"] = {
        m: (m in sys.modules) for m in ("torch", "sklearn", "pandas", "duckdb", "polars", "pyarrow", "scipy")
    }
    stages["route_count"] = len(getattr(fastapi_app, "routes", []))
    stages["worker_pre_serve_ms"] = round((time.perf_counter() - t_worker) * 1000, 1)
    if prof_path:
        try:
            Path(prof_path).parent.mkdir(parents=True, exist_ok=True)
            Path(prof_path).write_text(json.dumps(stages, indent=2), encoding="utf-8")
        except Exception:
            pass

    uvicorn.run(fastapi_app, host="127.0.0.1", port=int(port), log_level="warning")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=APP_TITLE)
    ap.add_argument("--mode", default="installed", choices=["development", "portable", "installed", "test", "research"])
    ap.add_argument("--smoke-test", action="store_true", help="Run initialization/shutdown check without opening GUI")
    ap.add_argument("--smoke-with-backend", action="store_true", help="Also boot managed backend sidecar, check /health, stop cleanly")
    ap.add_argument("--profile-startup", action="store_true", help="Include detailed backend startup timing breakdown in smoke output")
    ap.add_argument("--about-json", action="store_true", help="Print About & Diagnostics JSON and exit")
    ap.add_argument("--version-json", action="store_true", help="Print version/architecture JSON and exit")
    ap.add_argument("--run-backend", action="store_true", help="Internal worker: run loopback FastAPI server")
    ap.add_argument("--port", type=int, default=0, help="Port for --run-backend mode")
    args = ap.parse_args(argv)

    if args.run_backend:
        if args.port <= 0:
            print("--port must be > 0 in --run-backend mode", file=sys.stderr)
            return 2
        return _run_backend_worker(args.port)

    if args.version_json:
        print(json.dumps({
            "name": "TRINETRA",
            "version": APP_VERSION,
            "frozen": bool(getattr(sys, "frozen", False)),
            "desktop_architecture": DESKTOP_ARCH,
            "signing_status": "UNSIGNED_RESEARCH_PREVIEW",
        }, indent=2))
        return 0

    if args.about_json:
        print(json.dumps(build_about_payload(), indent=2))
        return 0

    t0 = time.perf_counter()
    bundle_root = get_bundle_root()
    paths = get_portable_paths(mode=args.mode, app_root=bundle_root)
    is_smoke = bool(args.smoke_test or args.smoke_with_backend)
    guard = SingleInstanceGuard(
        lock_file=(paths.subdir("temp") / "trinetra_desktop.lock") if is_smoke else None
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

        dist_dir = bundle_root / "dist"
        if not dist_dir.exists():
            raise FileNotFoundError(f"Production frontend build not found at {dist_dir}")

        ui_port = find_free_loopback_port()
        desktop_cfg: dict[str, Any] = {
            "version": APP_VERSION,
            "desktop_architecture": DESKTOP_ARCH,
            "safe_mode": True,
            "mode": paths.mode,
            "api_base": None,
            "ws_base": None,
        }

        if args.smoke_test and not args.smoke_with_backend:
            ui_server = _start_static_ui_server(dist_dir, ui_port, desktop_config=desktop_cfg)
            edge = find_edge_webview_host()
            result = {
                "status": "SMOKE_OK",
                "version": APP_VERSION,
                "frozen": bool(getattr(sys, "frozen", False)),
                "desktop_architecture": DESKTOP_ARCH,
                "mode": paths.mode,
                "bundle_root": str(bundle_root),
                "data_root": str(paths.data_root),
                "ui_url": f"http://127.0.0.1:{ui_port}/",
                "edge_webview_host": edge,
                "db_initialized": setup.db_path.exists(),
                "config_initialized": setup.config_path.exists(),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
            print(json.dumps(result, indent=2))
            return 0

        prof_file = paths.subdir("temp") / "startup_profile.json"
        if args.profile_startup:
            os.environ["TRINETRA_STARTUP_PROFILE_PATH"] = str(prof_file)
            if prof_file.exists():
                prof_file.unlink()
        backend = ManagedBackend(
            paths=paths,
            allowed_origin=f"http://127.0.0.1:{ui_port}",
            startup_timeout_s=180.0,
        )
        t_be = time.perf_counter()
        be_diag = backend.start()
        be_ms = round((time.perf_counter() - t_be) * 1000, 1)

        desktop_cfg["api_base"] = backend.base_url
        desktop_cfg["ws_base"] = backend.base_url.replace("http://", "ws://")
        ui_server = _start_static_ui_server(dist_dir, ui_port, desktop_config=desktop_cfg)

        if args.smoke_with_backend:
            import urllib.request
            with urllib.request.urlopen(f"{backend.base_url}/health", timeout=5) as resp:
                health_ok = (resp.status == 200)
                health_body = json.loads(resp.read().decode("utf-8"))
            with urllib.request.urlopen(f"http://127.0.0.1:{ui_port}/", timeout=5) as resp:
                ui_ok = (resp.status == 200 and b"<div id=\"root\"" in resp.read())
            with urllib.request.urlopen(f"http://127.0.0.1:{ui_port}/__desktop_config.json", timeout=5) as resp:
                cfg_ok = (resp.status == 200)
            result = {
                "status": "SMOKE_WITH_BACKEND_OK" if (health_ok and ui_ok and cfg_ok) else "SMOKE_FAIL",
                "version": APP_VERSION,
                "frozen": bool(getattr(sys, "frozen", False)),
                "desktop_architecture": DESKTOP_ARCH,
                "backend_startup_ms": be_ms,
                "backend_port": backend.port,
                "health_ok": health_ok,
                "health_status": health_body.get("status"),
                "ui_ok": ui_ok,
                "desktop_config_ok": cfg_ok,
                "token_exposed_in_diagnostics": be_diag["token_exposed_in_diagnostics"],
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
            if args.profile_startup and prof_file.exists():
                try:
                    result["startup_profile"] = json.loads(prof_file.read_text(encoding="utf-8"))
                except Exception:
                    pass
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "SMOKE_WITH_BACKEND_OK" else 1

        edge = find_edge_webview_host()
        if not edge:
            raise RuntimeError("Microsoft Edge host executable not found for EDGE_APP_MODE.")

        profile_dir = paths.subdir("cache") / "edge_app_profile"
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
    multiprocessing.freeze_support()
    raise SystemExit(main())
