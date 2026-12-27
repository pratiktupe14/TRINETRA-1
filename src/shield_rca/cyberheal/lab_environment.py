"""Disposable User-Space Loopback Cybersecurity Laboratory (Phase 6.7.2).

Provides an explicitly isolated, disposable HTTP/TCP laboratory bound strictly to
`127.0.0.1` ephemeral sockets under a disposable temporary workspace:
- Primary disposable test service (`svc-lab-web`)
- Independent unrelated healthy peer service (`svc-lab-auth`)
- Isolated laboratory policy enforcement reverse proxy (`gw-lab-proxy`)
- Live request telemetry collector and state snapshot / full rollback helpers

Explicitly does NOT modify Windows Firewall rules, OS routing tables, virtualization
settings, or production networks. Host `SAFE_MODE=True` remains untouched.
"""

from __future__ import annotations

import http.client
import json
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


LAB_SUPPORTED_ACTIONS = frozenset({
    "LAB_MONITOR_TELEMETRY",
    "LAB_RATE_LIMIT_CLIENT",
    "LAB_BLOCK_CLIENT",
    "LAB_ISOLATE_SERVICE",
    "LAB_RESTART_SERVICE",
    "MONITOR_TELEMETRY",
    "RATE_LIMIT_IP",
    "BLOCK_IP",
    "QUARANTINE_SERVICE",
    "RESTART_SERVICE",
})


def audit_host_isolation_capabilities() -> dict[str, Any]:
    """Read-only hardware & virtualization readiness audit without admin privileges."""
    wsl_exe = shutil.which("wsl")
    docker_exe = shutil.which("docker")
    podman_exe = shutil.which("podman")
    vbox_exe = shutil.which("VBoxManage")
    sandbox_exe = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "WindowsSandbox.exe"

    wsl_installed = False
    wsl_distros: list[str] = []
    if wsl_exe:
        try:
            proc = subprocess.run(
                [wsl_exe, "--list", "--quiet"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode == 0:
                lines = [ln.replace("\x00", "").strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
                wsl_distros = lines
                wsl_installed = len(lines) > 0
        except Exception:
            wsl_installed = False

    ram_free_gb = None
    ram_total_gb = None
    try:
        import psutil
        vm = psutil.virtual_memory()
        ram_free_gb = round(vm.available / (1024**3), 2)
        ram_total_gb = round(vm.total / (1024**3), 2)
    except Exception:
        pass

    return {
        "os": platform.platform(),
        "windows_sandbox_available": bool(sandbox_exe.is_file()),
        "wsl2_installed": wsl_installed,
        "wsl2_distros": wsl_distros,
        "docker_available": bool(docker_exe),
        "podman_available": bool(podman_exe),
        "virtualbox_available": bool(vbox_exe),
        "ram_free_gb": ram_free_gb,
        "ram_total_gb": ram_total_gb,
        "selected_lab_tier": "USER_SPACE_LOOPBACK_127_0_0_1",
        "os_kernel_isolation_available": bool(wsl_installed or docker_exe or sandbox_exe.is_file()),
        "os_isolation_blocker": (
            "WSL2 distro not installed, WindowsSandbox.exe absent, Docker/Podman/VirtualBox absent; "
            "no admin feature install performed per Phase 6.7.2 safety policy."
            if not (wsl_installed or docker_exe or sandbox_exe.is_file())
            else None
        ),
        "host_firewall_touched": False,
        "safe_mode_enforced": True,
    }


class DisposableCyberLab:
    """Disposable localhost (`127.0.0.1`) HTTP service pair + reverse-proxy policy gateway."""

    def __init__(self, lab_env_id: str | None = None, base_dir: Path | None = None) -> None:
        self.lab_env_id = lab_env_id or f"LAB-{uuid.uuid4().hex[:8].upper()}"
        root = Path(base_dir) if base_dir else Path(r"D:\TRINETRA\tmp")
        if not root.exists():
            root = Path(tempfile.gettempdir())
        self.workspace_dir = root / f"trinetra_lab_{self.lab_env_id.lower()}"
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

        self._lock = threading.RLock()
        self._running = False
        self._primary_gen = 1
        self._peer_gen = 1

        # Active gateway policy tables (scoped strictly inside gw-lab-proxy)
        self._blocked_clients: dict[str, dict[str, Any]] = {}
        self._rate_limited_clients: dict[str, dict[str, Any]] = {}
        self._isolated_services: dict[str, dict[str, Any]] = {}
        self._monitored_targets: dict[str, dict[str, Any]] = {}
        self._client_request_timestamps: dict[str, list[float]] = {}
        self._telemetry_events: list[dict[str, Any]] = []
        self._snapshot: dict[str, Any] | None = None

        self._primary_server: ThreadingHTTPServer | None = None
        self._peer_server: ThreadingHTTPServer | None = None
        self._gateway_server: ThreadingHTTPServer | None = None
        self._threads: list[threading.Thread] = []

        self.primary_port: int = 0
        self.peer_port: int = 0
        self.gateway_port: int = 0

        # Explicit allowlisted laboratory targets ONLY
        self.authorized_targets: frozenset[str] = frozenset({
            "lab-client-suspect",
            "lab-client-legit",
            "svc-lab-web",
            "127.0.0.1",
            "127.0.0.10",
            "127.0.0.25",
            "127.0.0.50",
        })

    def start(self) -> dict[str, Any]:
        """Start disposable `127.0.0.1` backend services and reverse-proxy gateway."""
        lab = self
        if self._running:
            return self.get_status()

        class PrimaryBackendHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                payload = json.dumps({
                    "service": "svc-lab-web",
                    "lab_env_id": lab.lab_env_id,
                    "generation": lab._primary_gen,
                    "status": "HEALTHY",
                    "path": self.path,
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        class PeerBackendHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                payload = json.dumps({
                    "service": "svc-lab-auth",
                    "lab_env_id": lab.lab_env_id,
                    "generation": lab._peer_gen,
                    "status": "HEALTHY_UNRELATED",
                    "path": self.path,
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        class GatewayHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                t0 = time.perf_counter()
                client_id = str(self.headers.get("X-Lab-Client-Id") or "lab-client-anon").strip()
                service_id = "svc-lab-auth" if self.path.startswith("/peer") else "svc-lab-web"

                decision, status_code, detail = lab._evaluate_gateway_request(client_id, service_id)
                if status_code != 200:
                    body = json.dumps({
                        "lab_env_id": lab.lab_env_id,
                        "service": service_id,
                        "client_id": client_id,
                        "policy_decision": decision,
                        "detail": detail,
                    }).encode("utf-8")
                    self.send_response(status_code)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("X-Lab-Policy", decision)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    lab._record_telemetry(client_id, service_id, status_code, decision, (time.perf_counter() - t0) * 1000.0)
                    return

                target_port = lab.peer_port if service_id == "svc-lab-auth" else lab.primary_port
                try:
                    conn = http.client.HTTPConnection("127.0.0.1", target_port, timeout=2.0)
                    conn.request("GET", self.path)
                    resp = conn.getresponse()
                    raw = resp.read()
                    upstream_code = resp.status
                    conn.close()
                except Exception as exc:
                    upstream_code = 502
                    raw = json.dumps({"error": str(exc)}).encode("utf-8")

                self.send_response(upstream_code)
                self.send_header("Content-Type", "application/json")
                self.send_header("X-Lab-Policy", decision)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                lab._record_telemetry(client_id, service_id, upstream_code, decision, (time.perf_counter() - t0) * 1000.0)

        self._primary_server = ThreadingHTTPServer(("127.0.0.1", 0), PrimaryBackendHandler)
        self._peer_server = ThreadingHTTPServer(("127.0.0.1", 0), PeerBackendHandler)
        self._gateway_server = ThreadingHTTPServer(("127.0.0.1", 0), GatewayHandler)
        self.primary_port = int(self._primary_server.server_address[1])
        self.peer_port = int(self._peer_server.server_address[1])
        self.gateway_port = int(self._gateway_server.server_address[1])

        for srv, name in (
            (self._primary_server, f"{self.lab_env_id}-svc-web"),
            (self._peer_server, f"{self.lab_env_id}-svc-auth"),
            (self._gateway_server, f"{self.lab_env_id}-gw"),
        ):
            th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, name=name, daemon=True)
            th.start()
            self._threads.append(th)

        self._running = True
        self._snapshot = self.capture_policy_snapshot()
        return self.get_status()

    def _evaluate_gateway_request(self, client_id: str, service_id: str) -> tuple[str, int, str]:
        now = time.time()
        with self._lock:
            iso = self._isolated_services.get(service_id)
            if iso and iso.get("active"):
                return "SERVICE_ISOLATED", 503, f"Service {service_id} isolated in lab gateway"

            if service_id == "svc-lab-web":
                blk = self._blocked_clients.get(client_id)
                if blk and blk.get("active"):
                    return "BLOCKED", 403, f"Client {client_id} blocked by lab policy"

                rl = self._rate_limited_clients.get(client_id)
                if rl and rl.get("active"):
                    max_rpm = max(1, int(rl.get("max_requests_per_window", 1)))
                    window_s = float(rl.get("window_s", 5.0))
                    stamps = [ts for ts in self._client_request_timestamps.get(client_id, []) if (now - ts) <= window_s]
                    if len(stamps) >= max_rpm:
                        self._client_request_timestamps[client_id] = stamps
                        return "RATE_LIMITED", 429, f"Client {client_id} throttled (>{max_rpm} req/{window_s:.1f}s)"
                    stamps.append(now)
                    self._client_request_timestamps[client_id] = stamps

            if client_id in self._monitored_targets or service_id in self._monitored_targets:
                return "MONITORED_ALLOW", 200, "Telemetry monitoring elevated; forwarding cleanly"
            return "ALLOW", 200, "Permitted"

    def _record_telemetry(
        self,
        client_id: str,
        service_id: str,
        status_code: int,
        policy: str,
        latency_ms: float,
    ) -> None:
        with self._lock:
            self._telemetry_events.append({
                "timestamp": time.time(),
                "client_id": client_id,
                "service_id": service_id,
                "status_code": status_code,
                "policy": policy,
                "latency_ms": round(latency_ms, 3),
            })
            if len(self._telemetry_events) > 2000:
                self._telemetry_events = self._telemetry_events[-1000:]

    def capture_policy_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "lab_env_id": self.lab_env_id,
                "blocked_clients": {k: dict(v) for k, v in self._blocked_clients.items()},
                "rate_limited_clients": {k: dict(v) for k, v in self._rate_limited_clients.items()},
                "isolated_services": {k: dict(v) for k, v in self._isolated_services.items()},
                "monitored_targets": {k: dict(v) for k, v in self._monitored_targets.items()},
                "primary_generation": self._primary_gen,
                "peer_generation": self._peer_gen,
                "real_os_firewall_mutated": False,
            }

    def restore_policy_snapshot(self, snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
        """Restore laboratory gateway & services cleanly to a saved snapshot (or baseline)."""
        with self._lock:
            snap = snapshot if snapshot is not None else (self._snapshot or {})
            self._blocked_clients = {k: dict(v) for k, v in (snap.get("blocked_clients") or {}).items()}
            self._rate_limited_clients = {k: dict(v) for k, v in (snap.get("rate_limited_clients") or {}).items()}
            self._isolated_services = {k: dict(v) for k, v in (snap.get("isolated_services") or {}).items()}
            self._monitored_targets = {k: dict(v) for k, v in (snap.get("monitored_targets") or {}).items()}
            self._client_request_timestamps.clear()
            return self.capture_policy_snapshot()

    def apply_lab_policy(
        self,
        *,
        action_type: str,
        target_id: str,
        parameters: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any], str]:
        """Apply a scoped policy inside the disposable reverse proxy ONLY."""
        act = str(action_type).upper().strip()
        params = dict(params_in) if (params_in := parameters) else {}
        with self._lock:
            before = self.capture_policy_snapshot()
            now = time.time()
            if act in ("LAB_BLOCK_CLIENT", "BLOCK_IP"):
                self._blocked_clients[target_id] = {"active": True, "since": now}
                msg = f"[ISOLATED_LAB] Gateway dropping requests from {target_id} (HTTP 403)"
            elif act in ("LAB_RATE_LIMIT_CLIENT", "RATE_LIMIT_IP"):
                max_req = int(params.get("max_requests_per_window", 1))
                win_s = float(params.get("window_s", 5.0))
                self._rate_limited_clients[target_id] = {
                    "active": True,
                    "max_requests_per_window": max_req,
                    "window_s": win_s,
                    "since": now,
                }
                self._client_request_timestamps.pop(target_id, None)
                msg = f"[ISOLATED_LAB] Gateway throttling {target_id} (> {max_req} req / {win_s:.1f}s -> HTTP 429)"
            elif act in ("LAB_ISOLATE_SERVICE", "QUARANTINE_SERVICE"):
                svc = "svc-lab-web" if target_id in ("svc-lab-web", "127.0.0.1") else target_id
                self._isolated_services[svc] = {"active": True, "since": now}
                msg = f"[ISOLATED_LAB] Service {svc} isolated via gateway (HTTP 503); svc-lab-auth unaffected"
            elif act in ("LAB_RESTART_SERVICE", "RESTART_SERVICE"):
                self._primary_gen += 1
                self._client_request_timestamps.clear()
                msg = f"[ISOLATED_LAB] Recycled svc-lab-web worker state to generation #{self._primary_gen}"
            elif act in ("LAB_MONITOR_TELEMETRY", "MONITOR_TELEMETRY"):
                self._monitored_targets[target_id] = {"active": True, "hz": int(params.get("hz", 100)), "since": now}
                msg = f"[ISOLATED_LAB] Telemetry capture elevated for {target_id} (non-disruptive ALLOW)"
            else:
                raise ValueError(f"Unsupported laboratory policy action: {act}")
            after = self.capture_policy_snapshot()
            return before, after, msg

    def probe_endpoint(
        self,
        *,
        client_id: str,
        path: str = "/health",
        timeout_s: float = 2.0,
    ) -> dict[str, Any]:
        """Execute a live HTTP/TCP probe against the disposable 127.0.0.1 lab gateway."""
        if not self._running:
            raise RuntimeError(f"Disposable lab {self.lab_env_id} is not running")
        url = f"http://127.0.0.1:{self.gateway_port}{path}"
        req = urllib.request.Request(url, headers={"X-Lab-Client-Id": client_id})
        t0 = time.perf_counter()
        status_code = 0
        body: dict[str, Any] = {}
        policy_hdr = ""
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                status_code = int(resp.status)
                policy_hdr = str(resp.headers.get("X-Lab-Policy", ""))
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as http_err:
            status_code = int(http_err.code)
            policy_hdr = str(http_err.headers.get("X-Lab-Policy", "")) if http_err.headers else ""
            try:
                body = json.loads(http_err.read().decode("utf-8"))
            except Exception:
                body = {"error": str(http_err)}
        except Exception as exc:
            status_code = 0
            body = {"error": str(exc)}
        return {
            "client_id": client_id,
            "path": path,
            "status_code": status_code,
            "policy_header": policy_hdr,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "body": body,
        }

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "lab_env_id": self.lab_env_id,
                "running": self._running,
                "bind_host": "127.0.0.1",
                "gateway_port": self.gateway_port,
                "primary_port": self.primary_port,
                "peer_port": self.peer_port,
                "workspace_dir": str(self.workspace_dir),
                "authorized_targets": sorted(self.authorized_targets),
                "policy_snapshot": self.capture_policy_snapshot(),
                "telemetry_count": len(self._telemetry_events),
                "host_firewall_mutated": False,
            }

    def get_telemetry(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._telemetry_events[-limit:])

    def teardown(self) -> None:
        """Cleanly shut down ephemeral sockets and delete the disposable workspace."""
        for srv in (self._gateway_server, self._primary_server, self._peer_server):
            if srv is not None:
                try:
                    srv.shutdown()
                    srv.server_close()
                except Exception:
                    pass
        self._gateway_server = None
        self._primary_server = None
        self._peer_server = None
        self._running = False
        try:
            shutil.rmtree(self.workspace_dir, ignore_errors=True)
        except Exception:
            pass


@dataclass
class LabRegistry:
    """Process-local registry tracking explicitly started disposable laboratories."""

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _labs: dict[str, DisposableCyberLab] = field(default_factory=dict)

    def register(self, lab: DisposableCyberLab) -> None:
        with self._lock:
            self._labs[lab.lab_env_id] = lab

    def unregister(self, lab_env_id: str) -> None:
        with self._lock:
            self._labs.pop(lab_env_id, None)

    def get(self, lab_env_id: str | None) -> DisposableCyberLab | None:
        if not lab_env_id:
            return None
        with self._lock:
            return self._labs.get(lab_env_id)

    def list_status(self) -> list[dict[str, Any]]:
        with self._lock:
            return [lab.get_status() for lab in self._labs.values()]


lab_registry = LabRegistry()
