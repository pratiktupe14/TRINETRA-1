"""Controlled Application-Level Containment Lab (Phase 7.6 — Experiments A–F).

ACTUAL_APPLICATION_FIXTURE_CONTAINMENT ONLY:
- Operates solely on TRINETRA-owned ephemeral localhost HTTP test fixtures.
- Does NOT modify Windows Firewall, physical network adapters, or OS-level isolation.
- Preserves dedicated /health management channel during peer communication restriction.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .models import ContainmentVerificationStatus


class _LabFixtureHandler(BaseHTTPRequestHandler):
    fixture_id: str = ""
    peer_allowed: list[bool] = [True]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            # Dedicated management / health channel stays ALWAYS reachable (Experiment C)
            body = json.dumps({"status": "ok", "fixture_id": self.fixture_id, "channel": "management"}).encode("utf-8")
            self.send_response(200)
        elif self.path == "/peer":
            if self.peer_allowed[0]:
                body = json.dumps({"status": "connected", "fixture_id": self.fixture_id, "channel": "peer"}).encode("utf-8")
                self.send_response(200)
            else:
                body = json.dumps({"status": "contained", "fixture_id": self.fixture_id, "channel": "peer"}).encode("utf-8")
                self.send_response(403)
        else:
            body = b'{"error":"not_found"}'
            self.send_response(404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class OwnedContainmentFixture:
    def __init__(self, fixture_id: str) -> None:
        self.fixture_id = fixture_id
        self._peer_allowed = [True]
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = 0

    def start(self) -> None:
        if self._server is not None:
            return
        cls = type(
            f"LabHandler_{self.fixture_id.replace('-', '_')}",
            (_LabFixtureHandler,),
            {"fixture_id": self.fixture_id, "peer_allowed": self._peer_allowed},
        )
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), cls)
        self.port = self._server.server_address[1]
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

    def _probe(self, path: str) -> int:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=2.0) as r:
                return int(r.status)
        except urllib.error.HTTPError as e:
            return int(e.code)
        except Exception:
            return 0

    def check_peer(self) -> int:
        return self._probe("/peer")

    def check_management(self) -> int:
        return self._probe("/health")

    def apply_peer_containment(self, simulate_provider_fail: bool = False) -> dict[str, Any]:
        t0 = time.perf_counter()
        if not simulate_provider_fail:
            self._peer_allowed[0] = False
        peer_code = self.check_peer()
        mgmt_code = self.check_management()
        if peer_code == 403 and mgmt_code == 200:
            v = ContainmentVerificationStatus.VERIFIED_CONTAINED.value
        elif peer_code == 403 and mgmt_code != 200:
            v = ContainmentVerificationStatus.MANAGEMENT_ACCESS_DEGRADED.value
        else:
            v = ContainmentVerificationStatus.CONTAINMENT_FAILED.value
        return {
            "scope": "ACTUAL_APPLICATION_FIXTURE_CONTAINMENT",
            "peer_http_status": peer_code,
            "management_http_status": mgmt_code,
            "verification_status": v,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def reintegrate_peer(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        self._peer_allowed[0] = True
        peer_code = self.check_peer()
        mgmt_code = self.check_management()
        ok = peer_code == 200 and mgmt_code == 200
        return {
            "scope": "ACTUAL_APPLICATION_FIXTURE_CONTAINMENT",
            "peer_http_status": peer_code,
            "management_http_status": mgmt_code,
            "reintegrated_verified": ok,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
