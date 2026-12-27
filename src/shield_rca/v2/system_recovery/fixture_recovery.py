"""Real Controlled Disposable Application Fixture Recovery & OS Repair Adapter (Phase 7.5).

ONLY operates on TRINETRA-owned disposable test fixtures created inside an isolated temp dir.
Physical-host OS repairs, Windows Registry writes, host restarts, and user-process kills are strictly disabled.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .models import CapabilityState, VerificationStatus


class _OwnedFixtureHandler(BaseHTTPRequestHandler):
    config_ref: dict[str, Any] = {}
    app_id: str = ""
    ownership_token: str = ""
    healthy_flag: list[bool] = [True]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            if self.healthy_flag[0]:
                body = json.dumps({"status": "ok", "app_id": self.app_id, "ownership_token": self.ownership_token, "mode": self.config_ref.get("mode", "normal")}).encode("utf-8")
                self.send_response(200)
            else:
                body = json.dumps({"status": "failed", "app_id": self.app_id}).encode("utf-8")
                self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


class OwnedTestFixture:
    """Small benign localhost HTTP test application owned exclusively by TRINETRA Phase 7.5 tests."""

    def __init__(self, base_dir: Path, app_name: str = "trinetra_owned_fixture") -> None:
        self.app_id = f"FIXAPP-{uuid.uuid4().hex[:8].upper()}"
        self.app_name = app_name
        self.ownership_token = f"OWN-{uuid.uuid4().hex[:16]}"
        self.work_dir = (base_dir / self.app_id).resolve()
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.work_dir / "config.json"
        self.backup_dir = self.work_dir / "_trusted_backup"
        self.backup_dir.mkdir(exist_ok=True)
        self.data_file = self.work_dir / "app_asset.txt"
        self.unrelated_file = self.work_dir / "unrelated_keep.txt"

        self.baseline_config = {"service": self.app_name, "mode": "safe", "max_workers": 2}
        self.config_path.write_text(json.dumps(self.baseline_config, indent=2), encoding="utf-8")
        (self.backup_dir / "config.json").write_text(json.dumps(self.baseline_config, indent=2), encoding="utf-8")

        self.baseline_asset = f"TRINETRA_FIXTURE_ASSET:{self.app_id}\n"
        asset_bytes = self.baseline_asset.encode("utf-8")
        self.data_file.write_bytes(asset_bytes)
        (self.backup_dir / "app_asset.txt").write_bytes(asset_bytes)
        self.baseline_asset_sha256 = hashlib.sha256(asset_bytes).hexdigest()

        self.unrelated_file.write_text("DO_NOT_TOUCH\n", encoding="utf-8")

        self._healthy = [True]
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    @property
    def health_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/health" if self.port else ""

    def start(self) -> None:
        if self._server is not None:
            return
        cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        handler_cls = type(
            f"FixtureHandler_{self.app_id}",
            (_OwnedFixtureHandler,),
            {"config_ref": cfg, "app_id": self.app_id, "ownership_token": self.ownership_token, "healthy_flag": self._healthy},
        )
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self.port = self._server.server_address[1]
        self._healthy[0] = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def inject_failure(self) -> None:
        self._healthy[0] = False

    def check_health(self, timeout: float = 2.0) -> dict[str, Any]:
        if not self.port:
            return {"ok": False, "status_code": 0, "error": "not_running"}
        try:
            with urllib.request.urlopen(self.health_url, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                owned_ok = body.get("ownership_token") == self.ownership_token
                return {"ok": resp.status == 200 and owned_ok, "status_code": resp.status, "body": body}
        except Exception as exc:
            return {"ok": False, "status_code": 503, "error": str(exc)}

    def recover_restart(self, simulate_verification_fail: bool = False) -> dict[str, Any]:
        t0 = time.perf_counter()
        self.stop()
        self.start()
        if simulate_verification_fail:
            self._healthy[0] = False
        chk = self.check_health()
        v_status = VerificationStatus.VERIFIED_RECOVERED.value if chk["ok"] else VerificationStatus.ROLLBACK_REQUIRED.value
        return {
            "verification_status": v_status,
            "health_check": chk,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def restore_config_from_backup(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        backup_txt = (self.backup_dir / "config.json").read_text(encoding="utf-8")
        # Validate JSON before overwriting fixture config
        parsed = json.loads(backup_txt)
        self.config_path.write_text(backup_txt, encoding="utf-8")
        verified = json.loads(self.config_path.read_text(encoding="utf-8")) == parsed
        return {
            "verification_status": VerificationStatus.VERIFIED_RECOVERED.value if verified else VerificationStatus.FAILED_VERIFICATION.value,
            "config_matches_baseline": verified,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def restore_asset_from_backup(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        backup_bytes = (self.backup_dir / "app_asset.txt").read_bytes()
        if hashlib.sha256(backup_bytes).hexdigest() != self.baseline_asset_sha256:
            return {"verification_status": VerificationStatus.FAILED_VERIFICATION.value, "error": "Backup hash mismatch"}
        self.data_file.write_bytes(backup_bytes)
        restored_sha = hashlib.sha256(self.data_file.read_bytes()).hexdigest()
        ok = restored_sha == self.baseline_asset_sha256
        return {
            "verification_status": VerificationStatus.VERIFIED_RECOVERED.value if ok else VerificationStatus.FAILED_VERIFICATION.value,
            "restored_sha256": restored_sha,
            "baseline_sha256": self.baseline_asset_sha256,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }


class OSRepairAdapterRegistry:
    """Typed adapter framework for future isolated-guest Windows OS repairs (host strictly disabled)."""

    def list_adapters(self) -> list[dict[str, Any]]:
        return [
            {
                "adapter_id": "win_sfc_repair",
                "name": "System File Checker Repair",
                "capability_state": CapabilityState.INSUFFICIENT_PERMISSIONS.value,
                "execution_mode": "HOST_DISABLED",
                "lab_status": "OS_REPAIR_LAB_VALIDATION_PENDING",
                "rollback_supported": False,
                "notes": "Physical-host execution blocked; requires verified isolated Windows guest with snapshot.",
            },
            {
                "adapter_id": "win_dism_restore",
                "name": "DISM Component Store Repair",
                "capability_state": CapabilityState.INSUFFICIENT_PERMISSIONS.value,
                "execution_mode": "HOST_DISABLED",
                "lab_status": "OS_REPAIR_LAB_VALIDATION_PENDING",
                "rollback_supported": False,
                "notes": "Physical-host execution blocked; requires verified isolated Windows guest with snapshot.",
            },
            {
                "adapter_id": "win_update_recovery",
                "name": "Windows Update Recovery",
                "capability_state": CapabilityState.UNSUPPORTED.value,
                "execution_mode": "HOST_DISABLED",
                "lab_status": "OS_REPAIR_LAB_VALIDATION_PENDING",
                "rollback_supported": False,
                "notes": "Read-only pending-restart detection only.",
            },
            {
                "adapter_id": "win_storage_repair",
                "name": "Storage Diagnostics & Repair",
                "capability_state": CapabilityState.UNSUPPORTED.value,
                "execution_mode": "HOST_DISABLED",
                "lab_status": "OS_REPAIR_LAB_VALIDATION_PENDING",
                "rollback_supported": False,
                "notes": "Destructive storage operations strictly prohibited.",
            },
        ]
