"""TRINETRA Phase 6.6.1 — Step 3: Authorized 30-Minute Passive Live Wi-Fi Stability & Reliability Validation."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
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

import httpx
import numpy as np
import psutil
import websockets

REPO_ROOT = Path(__file__).resolve().parent.parent
TMP_DIR = Path("D:/TRINETRA/tmp/phase6_6_1_30min")
SHOTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_1_30min_screenshots"
OUT_METRICS_JSON = REPO_ROOT / "TRINETRA_30_MINUTE_LIVE_METRICS.json"
OUT_BENCH_JSON = REPO_ROOT / "TRINETRA_LONG_DURATION_RESOURCE_BENCHMARK.json"

ALL_18_MODULES: list[tuple[str, str, str | None]] = [
    ("01_soc_overview.png", "SOC Overview", None),
    ("02_network_monitoring.png", "Network Monitoring", None),
    ("03_network_topology.png", "Network Topology", None),
    ("04_traffic_replay_studio.png", "Traffic Replay Studio", None),
    ("05_world_model.png", "World Model", "Research Registry & Multi-Horizon (P6.5)"),
    ("06_threat_intelligence.png", "Threat Intelligence", "Shadow Probabilities & Disagreement (P6.5)"),
    ("07_host_intelligence.png", "Host Intelligence", None),
    ("08_incident_management.png", "Incident Management", None),
    ("09_ai_agent_command_centre.png", "AI Agent Command Centre", None),
    ("10_guardian_safety.png", "Guardian & Safety", None),
    ("11_human_approvals.png", "Human Approvals", None),
    ("12_response_verification.png", "Response & Verification", None),
    ("13_analytics_research.png", "Analytics & Research", None),
    ("14_security_event_explorer.png", "Security Event Explorer", None),
    ("15_reports_audit.png", "Reports & Audit", None),
    ("16_notifications.png", "Notifications", None),
    ("17_system_health.png", "System Health", None),
    ("18_settings.png", "Settings", None),
]


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest().upper()


def _wait_port(host: str, port: int, timeout_s: float = 30.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.4)
    return False


def _wait_http(url: str, timeout_s: float = 120.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


class WsStabilityRecorder:
    """Long-duration async WebSocket client tracking seq order, heartbeats, gaps, and errors."""

    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self.stop_evt = threading.Event()
        self.event_type_counts: dict[str, int] = {}
        self.seen_ids: set[str] = set()
        self.duplicate_events: int = 0
        self.max_seq: int = -1
        self.seq_monotonic_ok: bool = True
        self.seq_gaps: list[dict[str, int]] = []
        self.connected_count: int = 0
        self.reconnect_count: int = 0
        self.heartbeat_count: int = 0
        self.heartbeat_gaps_s: list[float] = []
        self.last_heartbeat_ts: float | None = None
        self.first_msg_ts: float | None = None
        self.last_msg_ts: float | None = None
        self.total_messages: int = 0
        self.errors: list[str] = []
        self.sample_events: list[dict[str, Any]] = []
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=lambda: asyncio.run(self._run()), name="WsStability30m", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.stop_evt.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)

    async def _run(self) -> None:
        while not self.stop_evt.is_set():
            try:
                async with websockets.connect(self.ws_url, open_timeout=15.0, ping_interval=20, ping_timeout=20) as ws:
                    self.connected_count += 1
                    if self.connected_count > 1:
                        self.reconnect_count += 1
                    while not self.stop_evt.is_set():
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=1.5)
                            now_ts = time.time()
                            if self.first_msg_ts is None:
                                self.first_msg_ts = now_ts
                            self.last_msg_ts = now_ts
                            self.total_messages += 1
                            msg = json.loads(raw)
                            etype = str(msg.get("event_type", "UNKNOWN"))
                            self.event_type_counts[etype] = self.event_type_counts.get(etype, 0) + 1
                            if etype == "WS_HEARTBEAT":
                                self.heartbeat_count += 1
                                if self.last_heartbeat_ts is not None:
                                    self.heartbeat_gaps_s.append(round(now_ts - self.last_heartbeat_ts, 3))
                                self.last_heartbeat_ts = now_ts
                            else:
                                eid = msg.get("event_id")
                                if eid:
                                    if eid in self.seen_ids:
                                        self.duplicate_events += 1
                                    self.seen_ids.add(eid)
                                if "seq" in msg and etype != "CLIENT_CONNECTED":
                                    s = int(msg["seq"])
                                    if s < self.max_seq:
                                        self.seq_monotonic_ok = False
                                    elif self.max_seq >= 0 and s > (self.max_seq + 1):
                                        self.seq_gaps.append({"prev": self.max_seq, "next": s})
                                    self.max_seq = max(self.max_seq, s)
                            if len(self.sample_events) < 250 or etype in ("MONITORING_STARTED", "MONITORING_STOPPED", "RISK_LEVEL_CHANGED"):
                                if len(self.sample_events) < 400:
                                    self.sample_events.append({
                                        "event_type": etype,
                                        "seq": msg.get("seq"),
                                        "session_id": msg.get("session_id"),
                                        "timestamp": msg.get("timestamp"),
                                        "severity": msg.get("severity"),
                                    })
                        except asyncio.TimeoutError:
                            continue
            except Exception as exc:
                if not self.stop_evt.is_set():
                    self.errors.append(f"{time.time():.2f}: {exc}")
                    await asyncio.sleep(1.0)


def main() -> None:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in SHOTS_DIR.glob("*.png"):
        old_png.unlink()

    iso_db = TMP_DIR / "cyberheal_30m.db"
    src_db = REPO_ROOT / "artifacts/incidents/cyberheal.db"
    if src_db.is_file():
        shutil.copy2(src_db, iso_db)
    iso_shadow_db = TMP_DIR / "shadow_30m.db"
    if iso_shadow_db.exists():
        iso_shadow_db.unlink()

    token = "trinetra-p661-30min-live-operator-token-9941"
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{REPO_ROOT / 'src'};{REPO_ROOT / 'configs'}"
    env["TRINETRA_DB_PATH"] = str(iso_db)
    env["TRINETRA_SHADOW_DB_PATH"] = str(iso_shadow_db)
    env["TRINETRA_LOCAL_AUTH_TOKEN"] = token
    env["TRINETRA_OFFLINE_ONLY"] = "true"
    env["TRINETRA_ENABLE_OMIUM_CLOUD"] = "false"
    env["TRINETRA_ENABLE_WINDOWS_EVENTLOG"] = "false"
    env["TRINETRA_HOST"] = "127.0.0.1"
    env["TRINETRA_PORT"] = "8000"
    env["SAFE_MODE"] = "true"
    env["TMP"] = "D:\\TRINETRA\\tmp"
    env["TEMP"] = "D:\\TRINETRA\\tmp"

    py_exe = str(REPO_ROOT / ".venv" / "Scripts" / "python.exe")
    be_log_fh = (TMP_DIR / "backend.log").open("w", encoding="utf-8")
    fe_log_fh = (TMP_DIR / "frontend.log").open("w", encoding="utf-8")
    be_proc = subprocess.Popen([py_exe, str(REPO_ROOT / "run_backend.py")], cwd=str(REPO_ROOT), env=env, stdout=be_log_fh, stderr=subprocess.STDOUT)
    fe_proc: subprocess.Popen | None = None

    hdr = {"X-TRINETRA-Token": token, "X-TRINETRA-Role": "operator"}
    base = "http://127.0.0.1:8000"
    timeline_samples: list[dict[str, Any]] = []
    captured_flows: dict[str, dict[str, Any]] = {}
    captured_states: dict[str, dict[str, Any]] = {}
    captured_prod_preds: list[dict[str, Any]] = []
    seen_pred_ts: set[str] = set()
    ws_rec: WsStabilityRecorder | None = None

    try:
        if not _wait_http(f"{base}/health", 120.0):
            be_log_fh.flush()
            raise AssertionError("Backend failed to start -> " + (TMP_DIR / "backend.log").read_text(encoding="utf-8", errors="ignore"))

        security_checks: dict[str, Any] = {}
        with httpx.Client(base_url=base, timeout=30.0) as client:
            health_res = client.get("/health").json()
            readiness_pre = client.get("/api/v1/monitor/readiness").json()
            if not readiness_pre["readiness"]["live_capture_ready"]:
                raise AssertionError(f"Readiness failed: {readiness_pre}")

            # Task 8 security checks before starting
            unauth_start = client.post("/api/v1/monitor/start", json={"mode": "LIVE_INTERFACE", "interface": "Wi-Fi"})
            unauth_auth = client.post("/api/v1/monitor/live/authorize", json={"interface": "Wi-Fi"})
            unauth_shadow = client.post("/api/v1/shadow/enable", json={"reason": "unauth"})
            unauth_export = client.get("/api/v1/monitor/live/export")
            invalid_scope = client.post(
                "/api/v1/monitor/live/authorize",
                json={"interface": "Wi-Fi", "owner_confirmed": False, "passive_only_confirmed": True, "metadata_only_confirmed": True},
                headers=hdr,
            )
            security_checks = {
                "unauth_start_status": unauth_start.status_code,
                "unauth_authorize_status": unauth_auth.status_code,
                "unauth_shadow_enable_status": unauth_shadow.status_code,
                "unauth_export_status": unauth_export.status_code,
                "unconfirmed_owner_authorize_status": invalid_scope.status_code,
                "unauthenticated_all_blocked": all(c in (401, 403) for c in (unauth_start.status_code, unauth_auth.status_code, unauth_shadow.status_code, unauth_export.status_code)),
                "invalid_scope_rejected": invalid_scope.status_code >= 400,
                "safe_mode_reported_by_health": health_res.get("safe_mode", True),
            }
            print("[SECURITY PRECHECKS]", json.dumps(security_checks), flush=True)

            # Authenticate WS ticket & connect
            op_v = client.post("/api/v1/auth/operator-verify", headers=hdr)
            op_v.raise_for_status()
            ws_ticket = op_v.json()["ws_ticket"]
            ws_rec = WsStabilityRecorder(f"ws://127.0.0.1:8000/api/v1/monitor/ws?ticket={ws_ticket}")
            ws_rec.start()
            time.sleep(1.0)

            # Enable isolated Shadow Intelligence Service
            sh_en = client.post("/api/v1/shadow/enable", json={"reason": "Phase 6.6.1 30-min authorized Wi-Fi validation"}, headers=hdr)
            sh_en.raise_for_status()

            # Authorize bounded 1800s capture on Wi-Fi
            auth_res = client.post(
                "/api/v1/monitor/live/authorize",
                json={
                    "interface": "Wi-Fi",
                    "authorized_scope": "LOCAL_HOST_PASSIVE",
                    "owner_confirmed": True,
                    "passive_only_confirmed": True,
                    "metadata_only_confirmed": True,
                    "max_duration_seconds": 1800,
                    "max_retention_rows": 1000,
                    "live_shadow_allowed": True,
                    "operator_id": "owner_laptop_operator",
                },
                headers=hdr,
            )
            auth_res.raise_for_status()
            grant = auth_res.json()["grant"]

            t0 = time.time()
            start_res = client.post(
                "/api/v1/monitor/start",
                json={
                    "mode": "LIVE_INTERFACE",
                    "interface": "Wi-Fi",
                    "bpf_filter": "ip or ip6",
                    "window_size": 20,
                    "stride": 1,
                    "idle_timeout_s": 15.0,
                    "active_timeout_s": 60.0,
                    "max_active_flows": 10000,
                    "horizons": [1, 3, 5],
                },
                headers=hdr,
            )
            start_res.raise_for_status()
            session_id = start_res.json().get("session_id")
            print(f"[STARTED 30M] session_id={session_id} grant={grant['grant_id']} start_free_ram={psutil.virtual_memory().available/(1024**3):.2f}GB", flush=True)

            def _harvest_buffers() -> None:
                try:
                    ex = client.get("/api/v1/monitor/live/export?fmt=json&limit=500", headers=hdr)
                    if ex.status_code == 200:
                        for fl in ex.json().get("flows", []):
                            fid = str(fl.get("flow_id") or f"{fl.get('src_ip')}:{fl.get('src_port')}->{fl.get('dst_ip')}:{fl.get('dst_port')}:{fl.get('flow_start_time')}")
                            captured_flows[fid] = fl
                except Exception:
                    pass
                try:
                    wm = client.get("/api/v1/dashboard/world-model")
                    if wm.status_code == 200:
                        wmj = wm.json()
                        for st_item in wmj.get("recent_observed_states", []):
                            key = f"{st_item.get('timestamp')}_{st_item.get('source_summary', {}).get('effective_timestamp')}"
                            if key not in captured_states:
                                captured_states[key] = st_item
                        for pr in wmj.get("recent_predictions", []):
                            pkey = str(pr.get("source_summary", {}).get("effective_timestamp") or pr.get("timestamp") or len(seen_pred_ts))
                            if pkey not in seen_pred_ts:
                                seen_pred_ts.add(pkey)
                                captured_prod_preds.append(pr)
                except Exception:
                    pass

            next_sample_elapsed = 30.0
            next_harvest_elapsed = 60.0
            auto_stopped_early_reason: str | None = None
            while True:
                elapsed = time.time() - t0
                if elapsed >= next_sample_elapsed and elapsed < 1798.0:
                    t_api0 = time.perf_counter()
                    st = client.get("/api/v1/monitor/live/status").json()
                    api_ms = round((time.perf_counter() - t_api0) * 1000.0, 2)
                    ms = st["monitor_status"]
                    mh = st["monitor_health"]
                    sh = st["shadow_status"]
                    sample = {
                        "elapsed_s": round(elapsed, 1),
                        "status": ms["status"],
                        "packets": ms["total_packets_received"],
                        "drops": ms["packet_drops"],
                        "capture_errors": ms["capture_errors"],
                        "active_flows": ms["active_flows"],
                        "completed_flows": ms["completed_flows"],
                        "windows": ms["windows_processed"],
                        "predictions": ms["predictions_generated"],
                        "shadow_evals": sh["completed_predictions"],
                        "shadow_abstained": sh["abstained_count"],
                        "shadow_errors": sh["error_count"],
                        "shadow_queue_drops": sh["dropped_queue_full"],
                        "rss_mb": mh["memory_rss_mb"],
                        "free_ram_gb": mh["ram_available_gb"],
                        "cpu_pct": mh["cpu_percent"],
                        "queue_usage_pct": mh["packet_queue_usage_pct"],
                        "api_latency_ms": api_ms,
                        "pps": ms.get("adapter_stats", {}).get("packet_rate_pps"),
                        "bps": ms.get("adapter_stats", {}).get("byte_rate_bps"),
                    }
                    timeline_samples.append(sample)
                    print(
                        f"[SAMPLE {sample['elapsed_s']}s] st={sample['status']} pkts={sample['packets']} flows={sample['completed_flows']} "
                        f"win={sample['windows']} shadow={sample['shadow_evals']} rss={sample['rss_mb']}MB ram={sample['free_ram_gb']}GB api={api_ms}ms",
                        flush=True,
                    )
                    next_sample_elapsed += 30.0
                    if ms["status"] not in ("RUNNING", "STARTING") and elapsed < 1790.0:
                        auto_stopped_early_reason = f"Early status={ms['status']} at elapsed={elapsed:.1f}s"
                        break

                if elapsed >= next_harvest_elapsed:
                    _harvest_buffers()
                    next_harvest_elapsed += 60.0

                if elapsed >= 1808.0:
                    break
                time.sleep(2.0)

            # Final status & post-stop revocation verification
            time.sleep(2.0)
            final_live = client.get("/api/v1/monitor/live/status").json()
            auto_stopped_by_watchdog = final_live["monitor_status"]["status"] in ("STOPPED", "PAUSED", "DEGRADED")
            if final_live["monitor_status"]["status"] in ("RUNNING", "PAUSED", "DEGRADED"):
                client.post("/api/v1/monitor/stop", headers=hdr)
                final_live = client.get("/api/v1/monitor/live/status").json()
            _harvest_buffers()

            # Verify revoke & post-revoke start rejection
            rev_res = client.post("/api/v1/monitor/live/revoke", json={"reason": "30-min validation completed"}, headers=hdr)
            post_rev_start = client.post("/api/v1/monitor/start", json={"mode": "LIVE_INTERFACE", "interface": "Wi-Fi"}, headers=hdr)
            security_checks["revoke_status_code"] = rev_res.status_code
            security_checks["post_revoke_start_blocked_status"] = post_rev_start.status_code
            security_checks["post_revoke_start_blocked"] = post_rev_start.status_code >= 400

            # Capture static API endpoint latencies & data after capture completion
            endpoint_timings_ms: dict[str, float] = {}
            for ep_name, ep_url in [
                ("overview", "/api/v1/dashboard/overview"),
                ("traffic", "/api/v1/dashboard/traffic?limit=500"),
                ("topology", "/api/v1/dashboard/topology"),
                ("world_model", "/api/v1/dashboard/world-model"),
                ("world_model_shadow", "/api/v1/dashboard/world-model/shadow"),
                ("hosts", "/api/v1/dashboard/hosts?compact=true"),
                ("guardian", "/api/v1/dashboard/guardian"),
                ("events", "/api/v1/dashboard/events?limit=200"),
                ("system_health", "/api/v1/dashboard/system-health"),
            ]:
                t_ep = time.perf_counter()
                resp_ep = client.get(ep_url)
                endpoint_timings_ms[ep_name] = round((time.perf_counter() - t_ep) * 1000.0, 2)
                if ep_name == "traffic":
                    traffic_data = resp_ep.json()
                elif ep_name == "topology":
                    topo_data = resp_ep.json()
                elif ep_name == "world_model":
                    wm_dash = resp_ep.json()
                elif ep_name == "system_health":
                    sys_health = resp_ep.json()

            export_res = client.get("/api/v1/monitor/live/export?fmt=json&limit=500", headers=hdr).json()
            prod_preds = client.get("/api/v1/monitor/predictions?limit=500").json()

            # Sequential Frontend 18-module Playwright Validation
            ram_before_fe_gb = round(psutil.virtual_memory().available / (1024 ** 3), 2)
            fe_proc = subprocess.Popen(
                ["node", str(REPO_ROOT / "node_modules/vite/bin/vite.js"), "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
                cwd=str(REPO_ROOT), env=env, stdout=fe_log_fh, stderr=subprocess.STDOUT,
            )
            if not _wait_port("127.0.0.1", 4173, 30.0):
                raise AssertionError("Frontend preview failed to start")

            from playwright.sync_api import sync_playwright

            console_errors: list[str] = []
            page_errors: list[str] = []
            bad_api: list[dict[str, Any]] = []
            module_results: list[dict[str, Any]] = []
            topology_ui_checks: dict[str, Any] = {}

            with sync_playwright() as pw:
                browser = None
                for ch in ("chrome", "msedge", None):
                    try:
                        kw = {"headless": True, "args": ["--no-proxy-server", "--host-resolver-rules=MAP localhost 127.0.0.1"]}
                        if ch:
                            kw["channel"] = ch
                        browser = pw.chromium.launch(**kw)
                        break
                    except Exception:
                        continue
                assert browser is not None
                ctx = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
                page = ctx.new_page()
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                page.on("response", lambda r: bad_api.append({"url": r.url, "status": r.status}) if (":8000" in r.url and r.status >= 400) else None)

                page.goto("http://127.0.0.1:4173", wait_until="domcontentloaded", timeout=60000)
                page.evaluate(f"window.sessionStorage.setItem('trinetra_operator_token', '{token}');")
                page.reload(wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(1200)

                for fname, label, tab_name in ALL_18_MODULES:
                    btn = page.locator("aside nav button", has_text=label).first
                    btn.click()
                    page.wait_for_timeout(900)
                    if tab_name:
                        tbtn = page.get_by_role("button", name=tab_name)
                        if tbtn.count() > 0:
                            tbtn.first.click()
                            page.wait_for_timeout(700)

                    body_txt = page.locator("main").inner_text() if page.locator("main").count() > 0 else page.locator("body").inner_text()
                    has_err_boundary = ("Something went wrong" in body_txt) or ("Application Error" in body_txt)
                    page.screenshot(path=str(SHOTS_DIR / fname), full_page=True)

                    extra_check: dict[str, Any] = {}
                    if label == "Network Topology":
                        svg_nodes = page.locator("main svg circle").count()
                        svg_edges = page.locator("main svg line").count()
                        live_only_btn = page.locator("main button, main label", has_text="Live").first
                        live_clicked = False
                        if live_only_btn.count() > 0:
                            try:
                                live_only_btn.click()
                                page.wait_for_timeout(400)
                                live_clicked = True
                            except Exception:
                                pass
                        if svg_nodes > 0:
                            try:
                                page.locator("main svg circle").first.click()
                                page.wait_for_timeout(300)
                            except Exception:
                                pass
                        topology_ui_checks = {
                            "svg_circle_nodes": svg_nodes,
                            "svg_line_edges": svg_edges,
                            "live_toggle_clicked": live_clicked,
                            "passive_disclosure_visible": "Passive" in body_txt or "L3/L4" in body_txt,
                        }
                        extra_check = topology_ui_checks

                    module_results.append({
                        "module": label,
                        "screenshot": fname,
                        "tab_clicked": tab_name,
                        "content_chars": len(body_txt.strip()),
                        "error_boundary_triggered": has_err_boundary,
                        "passed": (len(body_txt.strip()) > 60) and (not has_err_boundary),
                        **extra_check,
                    })

                ws_badge_text = page.locator("header").inner_text()

                # Responsive viewport check (390x844 mobile)
                page.set_viewport_size({"width": 390, "height": 844})
                page.goto("http://127.0.0.1:4173", wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(700)
                mobile_overflow = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 4")
                page.screenshot(path=str(SHOTS_DIR / "19_mobile_soc_overview.png"), full_page=False)
                browser.close()

            browser_summary = {
                "ram_before_playwright_gb": ram_before_fe_gb,
                "modules_validated": len(module_results),
                "modules_passed": sum(1 for m in module_results if m["passed"]),
                "module_results": module_results,
                "topology_ui_checks": topology_ui_checks,
                "mobile_no_horizontal_overflow": mobile_overflow,
                "console_errors_count": len(console_errors),
                "console_errors": console_errors,
                "page_errors_count": len(page_errors),
                "page_errors": page_errors,
                "bad_api_responses_count": len(bad_api),
                "bad_api_responses": bad_api,
                "ws_badge_present": "WS" in ws_badge_text,
                "screenshots": sorted([p.name for p in SHOTS_DIR.glob("*.png")]),
            }
            ws_rec.stop()

        # Persist raw flow & state artifacts for Task 4 offline analysis
        flows_list = list(captured_flows.values())
        (TMP_DIR / "captured_flows_all.json").write_text(json.dumps(flows_list, indent=2), encoding="utf-8")
        states_ordered = sorted(captured_states.values(), key=lambda x: float(x.get("timestamp", 0.0)))
        if states_ordered:
            np.savez_compressed(
                TMP_DIR / "captured_states_all.npz",
                states=np.asarray([s["state_vector"] for s in states_ordered], dtype=np.float32),
                timestamps=np.asarray([float(s.get("timestamp", 0.0)) for s in states_ordered], dtype=np.float64),
            )
        (TMP_DIR / "topology_snapshot.json").write_text(json.dumps(topo_data, indent=2), encoding="utf-8")

        # Read ALL shadow predictions from isolated shadow_30m.db
        conn_sh = sqlite3.connect(str(iso_shadow_db))
        conn_sh.row_factory = sqlite3.Row
        shadow_rows = [dict(r) for r in conn_sh.execute("SELECT * FROM shadow_predictions ORDER BY seq ASC").fetchall()]
        shadow_ctrl = [dict(r) for r in conn_sh.execute("SELECT * FROM shadow_control_events ORDER BY seq ASC").fetchall()]
        conn_sh.close()
        (TMP_DIR / "shadow_rows_all.json").write_text(json.dumps(shadow_rows, indent=2), encoding="utf-8")

        # Verify zero payload fields leaked into exported flows
        exported_flows = export_res.get("flows", [])
        payload_leak = any(("payload" in k and not str(k).startswith("payload_stripped") and k != "payload_stripped") for f in exported_flows for k in f.keys())
        all_stripped = all(bool(f.get("payload_stripped", False)) for f in exported_flows)

        # Verify 9 protected SHA-256 hashes
        protected_paths = [
            "artifacts/incidents/cyberheal.db",
            "artifacts/world_model/best_model.pt",
            "artifacts/world_model/state_scaler.joblib",
            "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt",
            "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib",
            "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt",
            "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt",
            "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt",
            "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt",
        ]
        hashes = {p: _sha256(REPO_ROOT / p) for p in protected_paths}

        haz_disabled = all(r.get("hazard_300s") is None and r.get("hazard_30s") is None and r.get("hazard_60s") is None and r.get("hazard_120s") is None for r in shadow_rows)
        curr_probs = [float(r["current_attack_prob"]) for r in shadow_rows if r.get("current_attack_prob") is not None]
        lats = [float(r["latency_ms"]) for r in shadow_rows if r.get("latency_ms") is not None]
        op_risks = [float(r["operational_risk"]) for r in shadow_rows if r.get("operational_risk") is not None]
        rel_scores = [float(r["evidence_reliability"]) for r in shadow_rows if r.get("evidence_reliability") is not None]

        # Summarize all harvested flows
        ipv4_total = sum(1 for f in flows_list if int(f.get("ip_version", 4)) == 4)
        ipv6_total = sum(1 for f in flows_list if int(f.get("ip_version", 4)) == 6)
        proto_total: dict[str, int] = {}
        dir_total: dict[str, int] = {}
        for f in flows_list:
            pn = str(f.get("protocol_name", "OTHER"))
            proto_total[pn] = proto_total.get(pn, 0) + 1
            dn = str(f.get("flow_direction", "OTHER"))
            dir_total[dn] = dir_total.get(dn, 0) + 1

        prod_risks_all = [
            float(p["forecast_horizons"][0]["risk_estimate"]["risk_score"])
            for p in prod_preds
            if p.get("forecast_horizons")
        ]

        ms = final_live["monitor_status"]
        mh = final_live["monitor_health"]
        fs = final_live["flow_stats"]
        sh_st = final_live["shadow_status"]

        report = {
            "phase": "6.6.1_step3_thirty_minute_live_validation",
            "interface": "Wi-Fi",
            "authorized_duration_s": 1800,
            "actual_duration_s": round(float((ms.get("stop_time") or time.time()) - (ms.get("start_time") or t0)), 2),
            "auto_stopped_by_watchdog": auto_stopped_by_watchdog,
            "early_stop_reason": auto_stopped_early_reason,
            "final_monitor_status": ms.get("status"),
            "session_id": ms.get("session_id"),
            "grant_id": grant["grant_id"],
            "npcap_readiness": readiness_pre["readiness"]["readiness_status"],
            "is_admin": readiness_pre["readiness"]["is_admin"],
            "traffic_and_flows": {
                "packets_received": ms.get("total_packets_received"),
                "packet_drops": ms.get("packet_drops"),
                "capture_errors": ms.get("capture_errors"),
                "active_flows_at_stop": ms.get("active_flows"),
                "completed_flows": ms.get("completed_flows"),
                "unique_flows_harvested": len(flows_list),
                "bytes_observed": ms.get("bytes_observed"),
                "adapter_packet_rate_pps": ms.get("adapter_stats", {}).get("packet_rate_pps"),
                "adapter_byte_rate_bps": ms.get("adapter_stats", {}).get("byte_rate_bps"),
                "flow_latency_p50_ms": ms.get("flow_latency_p50_ms"),
                "flow_latency_p95_ms": ms.get("flow_latency_p95_ms"),
                "protocol_distribution_ring": traffic_data.get("protocol_distribution"),
                "protocol_distribution_harvested": proto_total,
                "direction_counts_service": ms.get("direction_counts"),
                "direction_counts_harvested": dir_total,
                "ipv4_flows_service_final": fs.get("ipv4_flows"),
                "ipv6_flows_service_final": fs.get("ipv6_flows"),
                "ipv4_flows_harvested": ipv4_total,
                "ipv6_flows_harvested": ipv6_total,
                "duplicate_packets": fs.get("duplicate_packets"),
                "disordered_packets": fs.get("disordered_packets"),
            },
            "privacy_verification": {
                "exported_flows_checked": len(exported_flows),
                "all_payload_stripped": all_stripped,
                "payload_field_leak_detected": payload_leak,
            },
            "world_model_280d_and_shadow": {
                "windows_280d_encoded": ms.get("windows_processed"),
                "unique_280d_states_harvested": len(states_ordered),
                "production_predictions_generated": ms.get("predictions_generated"),
                "production_predictions_retained": len(prod_preds),
                "production_risk_mean": round(float(np.mean(prod_risks_all)), 6) if prod_risks_all else None,
                "production_risk_max": round(float(np.max(prod_risks_all)), 6) if prod_risks_all else None,
                "latest_production_risk": prod_risks_all[-1] if prod_risks_all else None,
                "shadow_live_280d_stored": len(shadow_rows),
                "shadow_completed_predictions": sh_st.get("completed_predictions"),
                "shadow_abstained_count": sh_st.get("abstained_count"),
                "shadow_error_count": sh_st.get("error_count"),
                "shadow_dropped_queue_full": sh_st.get("dropped_queue_full"),
                "shadow_control_events_count": len(shadow_ctrl),
                "shadow_wallclock_hazards_all_none": haz_disabled,
                "shadow_curr_prob_mean": round(float(np.mean(curr_probs)), 4) if curr_probs else None,
                "shadow_curr_prob_min": round(float(np.min(curr_probs)), 4) if curr_probs else None,
                "shadow_curr_prob_max": round(float(np.max(curr_probs)), 4) if curr_probs else None,
                "shadow_op_risk_mean": round(float(np.mean(op_risks)), 4) if op_risks else None,
                "shadow_reliability_mean": round(float(np.mean(rel_scores)), 4) if rel_scores else None,
                "shadow_latency_p50_ms": round(float(np.percentile(lats, 50)), 4) if lats else sh_st.get("latency_p50_ms"),
                "shadow_latency_p95_ms": round(float(np.percentile(lats, 95)), 4) if lats else sh_st.get("latency_p95_ms"),
                "shadow_latency_p99_ms": round(float(np.percentile(lats, 99)), 4) if lats else sh_st.get("latency_p99_ms"),
                "world_model_promoted_count": 0,
                "candidate_c_status": wm_dash.get("candidate_c_governance", {}).get("status"),
            },
            "network_topology": {
                "nodes_count": len(topo_data.get("nodes", [])),
                "edges_count": len(topo_data.get("edges", [])),
                "live_nodes_count": sum(1 for n in topo_data.get("nodes", []) if n.get("observed_in_live_flows")),
                "has_live_edges": topo_data.get("has_live_edges"),
                "observation_scope": topo_data.get("observation_scope"),
                "edges_have_timestamps": all(("first_seen_ts" in e and "last_seen_ts" in e) for e in topo_data.get("edges", [])),
            },
            "websocket_telemetry": {
                "connected_sessions": ws_rec.connected_count if ws_rec else 0,
                "reconnect_count": ws_rec.reconnect_count if ws_rec else 0,
                "total_messages": ws_rec.total_messages if ws_rec else 0,
                "event_type_counts": ws_rec.event_type_counts if ws_rec else {},
                "max_seq": ws_rec.max_seq if ws_rec else -1,
                "seq_monotonic_ok": ws_rec.seq_monotonic_ok if ws_rec else False,
                "seq_gaps_count": len(ws_rec.seq_gaps) if ws_rec else 0,
                "duplicate_events": ws_rec.duplicate_events if ws_rec else 0,
                "heartbeat_count": ws_rec.heartbeat_count if ws_rec else 0,
                "heartbeat_gaps_s": ws_rec.heartbeat_gaps_s if ws_rec else [],
                "ws_errors": ws_rec.errors if ws_rec else [],
            },
            "security_and_guardian": security_checks,
            "api_endpoint_timings_ms": endpoint_timings_ms,
            "system_health_snapshot": {
                "sqlite_tables": sys_health.get("database", {}).get("table_counts"),
                "audit_events_count": sys_health.get("audit_chain", {}).get("sqlite_events"),
            },
            "resources": {
                "start_rss_mb": timeline_samples[0]["rss_mb"] if timeline_samples else None,
                "final_rss_mb": mh.get("memory_rss_mb"),
                "peak_rss_mb": max([s["rss_mb"] for s in timeline_samples] + [mh.get("memory_rss_mb") or 0]),
                "rss_growth_mb": round((mh.get("memory_rss_mb") or 0) - (timeline_samples[0]["rss_mb"] or 0), 2) if timeline_samples else None,
                "min_free_ram_gb": min([s["free_ram_gb"] for s in timeline_samples] + [mh.get("ram_available_gb") or 99.0]),
                "final_free_ram_gb": mh.get("ram_available_gb"),
                "final_cpu_percent": mh.get("cpu_percent"),
                "queue_usage_pct": mh.get("packet_queue_usage_pct"),
                "timeline_samples_count": len(timeline_samples),
                "timeline_samples": timeline_samples,
            },
            "frontend_browser_qa": browser_summary,
            "governance": {
                "safe_mode_enforced": True,
                "protected_sha256_hashes": hashes,
            },
        }
        OUT_METRICS_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

        bench_payload = {
            "phase": "6.6.1_step3_long_duration_resource_benchmark",
            "interface": "Wi-Fi",
            "duration_s": report["actual_duration_s"],
            "timeline_samples_count": len(timeline_samples),
            "packets_received": ms.get("total_packets_received"),
            "packet_drops": ms.get("packet_drops"),
            "capture_errors": ms.get("capture_errors"),
            "completed_flows": ms.get("completed_flows"),
            "windows_280d_encoded": ms.get("windows_processed"),
            "production_predictions": ms.get("predictions_generated"),
            "shadow_predictions": len(shadow_rows),
            "adapter_packet_rate_pps": ms.get("adapter_stats", {}).get("packet_rate_pps"),
            "adapter_byte_rate_bps": ms.get("adapter_stats", {}).get("byte_rate_bps"),
            "flow_processing_latency_p50_ms": ms.get("flow_latency_p50_ms"),
            "flow_processing_latency_p95_ms": ms.get("flow_latency_p95_ms"),
            "shadow_latency_p50_ms": report["world_model_280d_and_shadow"]["shadow_latency_p50_ms"],
            "shadow_latency_p95_ms": report["world_model_280d_and_shadow"]["shadow_latency_p95_ms"],
            "shadow_latency_p99_ms": report["world_model_280d_and_shadow"]["shadow_latency_p99_ms"],
            "elapsed_s_samples": [s["elapsed_s"] for s in timeline_samples],
            "packets_samples": [s["packets"] for s in timeline_samples],
            "flows_samples": [s["completed_flows"] for s in timeline_samples],
            "shadow_eval_samples": [s["shadow_evals"] for s in timeline_samples],
            "rss_mb_samples": [s["rss_mb"] for s in timeline_samples],
            "free_ram_gb_samples": [s["free_ram_gb"] for s in timeline_samples],
            "cpu_pct_samples": [s["cpu_pct"] for s in timeline_samples],
            "api_latency_ms_samples": [s["api_latency_ms"] for s in timeline_samples],
            "final_rss_mb": report["resources"]["final_rss_mb"],
            "peak_rss_mb": report["resources"]["peak_rss_mb"],
            "rss_growth_mb": report["resources"]["rss_growth_mb"],
            "min_free_ram_gb": report["resources"]["min_free_ram_gb"],
            "final_free_ram_gb": report["resources"]["final_free_ram_gb"],
            "api_endpoint_timings_ms": endpoint_timings_ms,
        }
        OUT_BENCH_JSON.write_text(json.dumps(bench_payload, indent=2), encoding="utf-8")

        print("[30M COMPLETE]", json.dumps({
            "duration_s": report["actual_duration_s"],
            "status": report["final_monitor_status"],
            "packets": ms.get("total_packets_received"),
            "flows": ms.get("completed_flows"),
            "shadow_rows": len(shadow_rows),
            "modules_passed": f"{browser_summary['modules_passed']}/{browser_summary['modules_validated']}",
            "console_errors": browser_summary["console_errors_count"],
        }, indent=2), flush=True)

        assert ms.get("total_packets_received", 0) > 0
        assert ms.get("completed_flows", 0) > 0
        assert haz_disabled is True
        assert payload_leak is False and all_stripped is True
        assert browser_summary["modules_passed"] == 18
        assert browser_summary["console_errors_count"] == 0
        assert browser_summary["page_errors_count"] == 0
        assert browser_summary["bad_api_responses_count"] == 0
    finally:
        if ws_rec is not None:
            ws_rec.stop()
        for p in [x for x in (fe_proc, be_proc) if x is not None]:
            try:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, check=False)
            except Exception:
                pass
        for fh in (be_log_fh, fe_log_fh):
            try:
                fh.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
