"""Managed Loopback FastAPI Backend Lifecycle Manager (Phase 9.19.3).

Security & Reliability guarantees:
- Binds exclusively to `127.0.0.1` on a dynamically selected ephemeral free port (no fixed-port collision).
- Generates a per-launch CSPRNG session token passed via private environment variable ONLY
  (never CLI arguments, URLs, logs, or localStorage).
- Tracks ONLY application-owned child PID(s); never terminates unrelated Python/Node/browser processes.
- Supports bounded readiness timeout, crash detection, controlled restart attempts, and graceful shutdown.
"""

from __future__ import annotations

import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from shield_rca.v3.core.portable_paths import PortablePaths, get_portable_paths


def find_free_loopback_port(preferred: int | None = None) -> int:
    """Select `preferred` if unused on 127.0.0.1, otherwise allocate an ephemeral OS port."""
    if preferred is not None and preferred > 0:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", preferred))
                return preferred
            except OSError:
                pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def is_loopback_port_listening(port: int, timeout: float = 0.4) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex(("127.0.0.1", port)) == 0


def redact_secret_text(text: str, secret: str) -> str:
    """Ensure session tokens never leak into diagnostic strings or logs."""
    if not secret:
        return text
    return text.replace(secret, "[REDACTED_SESSION_TOKEN]")


class ManagedBackend:
    """Owns the lifecycle of a single TRINETRA FastAPI sidecar process."""

    def __init__(
        self,
        *,
        paths: PortablePaths | None = None,
        python_executable: str | None = None,
        preferred_port: int | None = None,
        startup_timeout_s: float = 90.0,
        max_restarts: int = 2,
        command_override: list[str] | None = None,
        health_path: str = "/health",
        allowed_origin: str | None = None,
    ) -> None:
        self.paths = paths or get_portable_paths(mode="installed")
        self.python_executable = python_executable or sys.executable
        self.preferred_port = preferred_port
        self.startup_timeout_s = max(1.0, float(startup_timeout_s))
        self.max_restarts = max(0, int(max_restarts))
        self.command_override = command_override
        self.health_path = health_path
        self.allowed_origin = allowed_origin

        self._session_token: str = secrets.token_hex(24)
        self.port: int | None = None
        self._proc = None
        self._stderr_fh = None
        self.restart_count: int = 0
        self.started_at: float | None = None
        self.last_error: str | None = None

    @property
    def base_url(self) -> str:
        if self.port is None:
            raise RuntimeError("Backend port has not been assigned yet.")
        return f"http://127.0.0.1:{self.port}"

    @property
    def pid(self) -> int | None:
        return self._proc.pid if self._proc is not None else None

    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def get_session_token_header(self) -> dict[str, str]:
        """Return token header for in-process IPC (never log or pass on CLI)."""
        return {"X-TRINETRA-Token": self._session_token}

    def _build_env(self) -> dict[str, str]:
        env = os.environ.copy()
        if not getattr(sys, "frozen", False):
            src_dir = str(self.paths.app_root / "src")
            cfg_dir = str(self.paths.app_root / "configs")
            env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{cfg_dir}"
        env["TRINETRA_SAFE_MODE"] = "true"
        env["TRINETRA_MODE"] = self.paths.mode
        env["TRINETRA_HOME"] = str(self.paths.app_root)
        env["TRINETRA_DATA_ROOT"] = str(self.paths.data_root)
        env["TRINETRA_LOCAL_AUTH_TOKEN"] = self._session_token
        # Isolate ALL backend SQLite / JSON / state / token paths inside writable per-user data_root
        # (never inside PyInstaller _internal/ or installation directory!).
        db_dir = self.paths.subdir("databases")
        cfg_dir_user = self.paths.subdir("config")
        tmp_dir = self.paths.subdir("temp")
        env["TRINETRA_DB_PATH"] = str(db_dir / "cyberheal_desktop.db")
        env["TRINETRA_LEGACY_DB_PATH"] = str(db_dir / "cyberheal_desktop.db")
        env["TRINETRA_INCIDENT_STORE_JSON"] = str(db_dir / "incident_store.json")
        env["TRINETRA_SHADOW_DB_PATH"] = str(db_dir / "shadow_telemetry.db")
        env["TRINETRA_RLM_PATH"] = str(db_dir / "learning_records.jsonl")
        env["TRINETRA_PIPELINE_STATE_PATH"] = str(tmp_dir / "pipeline_state.json")
        env["TRINETRA_OPERATOR_TOKEN_PATH"] = str(cfg_dir_user / ".trinetra_operator_token")
        env["TRINETRA_IOC_STORE_PATH"] = str(cfg_dir_user / "local_ioc_feed.json")
        env["TRINETRA_ASSET_STORE_PATH"] = str(cfg_dir_user / "asset_registry.json")
        # Isolate all 9 v2 SQLite stores (DEF-9196-03) strictly inside writable data_root/databases/
        env["TRINETRA_ENDPOINT_DB_PATH"] = str(db_dir / "endpoint_telemetry.db")
        env["TRINETRA_MALWARE_DB_PATH"] = str(db_dir / "malware_telemetry.db")
        env["TRINETRA_FIREWALL_DB_PATH"] = str(db_dir / "firewall_telemetry.db")
        env["TRINETRA_CODESEC_DB_PATH"] = str(db_dir / "code_security.db")
        env["TRINETRA_RECOVERY_DB_PATH"] = str(db_dir / "system_recovery.db")
        env["TRINETRA_AWM_DB_PATH"] = str(db_dir / "action_world_model.db")
        env["TRINETRA_BACKUP_DB_PATH"] = str(db_dir / "backup_recovery.db")
        env["TRINETRA_CONTAINMENT_DB_PATH"] = str(db_dir / "containment.db")
        env["TRINETRA_CYBERHEAL_V2_DB_PATH"] = str(db_dir / "cyberheal_v2.db")
        env["TRINETRA_AR_DB_PATH"] = str(db_dir / "application_recovery.db")
        env["TRINETRA_EXPORT_ROOT"] = str(self.paths.subdir("exports"))
        env["TRINETRA_TEMP_ROOT"] = str(tmp_dir)
        if self.paths.dataset_root:
            env["TRINETRA_DATASET_ROOT"] = str(self.paths.dataset_root)
        if self.paths.model_root:
            env["TRINETRA_MODEL_ROOT"] = str(self.paths.model_root)
        origins = ["http://127.0.0.1", "https://tauri.localhost", "http://tauri.localhost"]
        if self.allowed_origin:
            origins.append(self.allowed_origin)
        env["TRINETRA_CORS_ORIGINS"] = ",".join(origins)
        return env

    def _build_command(self) -> list[str]:
        assert self.port is not None
        if self.command_override is not None:
            return [tok.replace("{PORT}", str(self.port)) for tok in self.command_override]
        # Frozen PyInstaller mode: invoke explicit --run-backend mode (prevents recursive GUI launch
        # and eliminates any dependency on a developer/system Python interpreter!)
        if getattr(sys, "frozen", False):
            return [sys.executable, "--run-backend", "--port", str(self.port)]
        return [
            self.python_executable,
            "-m",
            "uvicorn",
            "api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "--log-level",
            "warning",
        ]

    def wait_until_ready(self, timeout_s: float | None = None) -> bool:
        limit = self.startup_timeout_s if timeout_s is None else float(timeout_s)
        t0 = time.monotonic()
        url = f"{self.base_url}{self.health_path}"
        while time.monotonic() - t0 < limit:
            if self._proc is not None and self._proc.poll() is not None:
                self.last_error = f"Backend exited prematurely with code {self._proc.returncode}"
                return False
            try:
                with urllib.request.urlopen(url, timeout=2.0) as resp:
                    if 200 <= resp.status < 300:
                        return True
            except Exception:
                time.sleep(0.1 if (time.monotonic() - t0) < 5.0 else 0.25)
        self.last_error = f"Backend readiness timed out after {limit:.1f}s"
        return False

    def start(self) -> dict[str, Any]:
        if self.is_running():
            return self.diagnostics()
        self.paths.ensure_dirs()
        self.port = find_free_loopback_port(self.preferred_port)
        cmd = self._build_command()
        env = self._build_env()
        creationflags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW (zero console flash!)
        self.started_at = time.time()
        self.last_error = None
        log_dir = self.paths.subdir("logs")
        log_dir.mkdir(parents=True, exist_ok=True)
        err_log_path = log_dir / "backend_worker.log"
        # Cap log size at 2 MB to avoid unbounded disk growth
        if err_log_path.exists() and err_log_path.stat().st_size > 2 * 1024 * 1024:
            err_log_path.write_text("", encoding="utf-8")
        self._stderr_fh = open(err_log_path, "ab")
        self._proc = subprocess.Popen(
            cmd,
            cwd=str(self.paths.app_root),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=self._stderr_fh,
            creationflags=creationflags,
        )
        if not self.wait_until_ready():
            err = self.last_error or "Unknown startup failure"
            tail = ""
            try:
                if self._stderr_fh:
                    self._stderr_fh.flush()
                if err_log_path.exists():
                    tail = err_log_path.read_text(encoding="utf-8", errors="ignore")[-400:].strip()
            except Exception:
                pass
            self.stop()
            msg = f"{err} | log_tail={tail}" if tail else err
            raise RuntimeError(redact_secret_text(msg, self._session_token))
        return self.diagnostics()

    def restart_if_crashed(self) -> bool:
        """Controlled bounded restart ONLY if the TRINETRA-owned backend crashed unexpectedly."""
        if self.is_running():
            return False
        if self.restart_count >= self.max_restarts:
            self.last_error = f"Max restart limit reached ({self.max_restarts})"
            return False
        self.restart_count += 1
        self.start()
        return True

    def stop(self, timeout_s: float = 5.0) -> bool:
        """Terminate ONLY the application-owned child PID tree and verify port release."""
        proc = self._proc
        port = self.port
        self._proc = None
        if getattr(self, "_stderr_fh", None) is not None:
            try:
                self._stderr_fh.close()
            except Exception:
                pass
            self._stderr_fh = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=timeout_s)
            except Exception:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True,
                        timeout=10,
                    )
                else:
                    proc.kill()
        if port is None:
            return True
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if not is_loopback_port_listening(port, timeout=0.2):
                return True
            time.sleep(0.1)
        return not is_loopback_port_listening(port, timeout=0.2)

    def diagnostics(self) -> dict[str, Any]:
        return {
            "running": self.is_running(),
            "pid": self.pid,
            "host": "127.0.0.1",
            "port": self.port,
            "base_url": self.base_url if self.port else None,
            "restart_count": self.restart_count,
            "max_restarts": self.max_restarts,
            "safe_mode": True,
            "session_auth_configured": True,
            "token_exposed_in_diagnostics": False,
            "last_error": redact_secret_text(self.last_error or "", self._session_token) or None,
        }
