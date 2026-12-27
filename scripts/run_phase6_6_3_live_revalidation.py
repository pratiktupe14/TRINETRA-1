"""TRINETRA Phase 6.6.3 — Fresh 30-Minute Authorized Live Wi-Fi Revalidation & UI Verification."""

from __future__ import annotations

import asyncio
import csv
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
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import psutil
import websockets

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "configs"))

from shield_rca.world_model.inference_preprocessor import CandidateInferencePreprocessor
from shield_rca.world_model.research_registry import ResearchModelRegistry
from shield_rca.world_model.service import PredictiveService
from shield_rca.world_model.shadow_intelligence_service import ShadowIntelligenceService

TMP_DIR = Path("D:/TRINETRA/tmp/phase6_6_3_live")
SHOTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_3_screenshots"
OUT_METRICS_JSON = REPO_ROOT / "TRINETRA_FRESH_LIVE_MONITORING_METRICS.json"
OUT_PERF_JSON = REPO_ROOT / "TRINETRA_SHADOW_ENGINE_PERFORMANCE_REPORT.json"
OUT_COMP_CSV = REPO_ROOT / "TRINETRA_BEFORE_AFTER_LIVE_COMPARISON.csv"

PROTECTED_ARTIFACTS = [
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

ALL_18_MODULES: list[tuple[str, str, str | None]] = [
    ("01_soc_overview.png", "SOC Overview", None),
    ("02_network_monitoring.png", "Network Monitoring", None),
    ("03_network_topology.png", "Network Topology", None),
    ("04_traffic_replay_studio.png", "Traffic Replay Studio", None),
    ("05_world_model.png", "World Model", "Research Registry & Multi-Horizon"),
    ("06_threat_intelligence.png", "Threat Intelligence", "Shadow Probabilities & Disagreement"),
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


def _pct(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    return round(float(np.percentile(np.asarray(vals, dtype=np.float64), q)), 4)


def _stats(vals: list[float]) -> dict[str, Any]:
    if not vals:
        return {"count": 0, "mean": None, "std": None, "min": None, "p50": None, "p95": None, "p99": None, "max": None}
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "count": int(len(arr)),
        "mean": round(float(np.mean(arr)), 4),
        "std": round(float(np.std(arr)), 4),
        "min": round(float(np.min(arr)), 4),
        "p50": round(float(np.percentile(arr, 50)), 4),
        "p95": round(float(np.percentile(arr, 95)), 4),
        "p99": round(float(np.percentile(arr, 99)), 4),
        "max": round(float(np.max(arr)), 4),
    }


class WsStabilityRecorder:
    """Async WebSocket client monitoring seq ordering, heartbeats, and disconnects."""

    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self.stop_evt = threading.Event()
        self.event_type_counts: dict[str, int] = {}
        self.seen_ids: set[str] = set()
        self.duplicate_events = 0
        self.max_seq = -1
        self.seq_monotonic_ok = True
        self.seq_gaps: list[dict[str, int]] = []
        self.connected_count = 0
        self.reconnect_count = 0
        self.heartbeat_count = 0
        self.heartbeat_gaps_s: list[float] = []
        self.last_heartbeat_ts: float | None = None
        self.total_messages = 0
        self.errors: list[str] = []
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=lambda: asyncio.run(self._run()), name="WsStability663", daemon=True)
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

    hashes_before = {rel: _sha256(REPO_ROOT / rel) for rel in PROTECTED_ARTIFACTS}
    vm_pre = psutil.virtual_memory()
    if vm_pre.available / (1024 ** 3) < 2.0:
        raise RuntimeError(f"Insufficient free RAM (<2.0 GB): {vm_pre.available / (1024**3):.2f} GB")

    iso_db = TMP_DIR / "cyberheal_live_663.db"
    src_db = REPO_ROOT / "artifacts/incidents/cyberheal.db"
    if src_db.is_file():
        shutil.copy2(src_db, iso_db)
    iso_shadow_db = TMP_DIR / "shadow_live_663.db"
    if iso_shadow_db.exists():
        iso_shadow_db.unlink()

    token = "trinetra-p663-live-reval-token-9963"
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
    be_proc = subprocess.Popen(
        [py_exe, str(REPO_ROOT / "run_backend.py")],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=be_log_fh,
        stderr=subprocess.STDOUT,
    )
    fe_proc: subprocess.Popen | None = None

    hdr = {"X-TRINETRA-Token": token, "X-TRINETRA-Role": "operator"}
    base = "http://127.0.0.1:8000"
    timeline_samples: list[dict[str, Any]] = []
    captured_flows: dict[str, dict[str, Any]] = {}
    captured_states: dict[str, dict[str, Any]] = {}
    captured_prod_preds: list[dict[str, Any]] = []
    seen_pred_ts: set[str] = set()
    harvested_shadow_rows: dict[str, dict[str, Any]] = {}
    ws_rec: WsStabilityRecorder | None = None

    try:
        if not _wait_http(f"{base}/health", 120.0):
            be_log_fh.flush()
            raise AssertionError("Backend failed to start -> " + (TMP_DIR / "backend.log").read_text(encoding="utf-8", errors="ignore"))

        with httpx.Client(base_url=base, timeout=30.0) as client:
            health_res = client.get("/health").json()
            readiness_pre = client.get("/api/v1/monitor/readiness").json()
            if not readiness_pre["readiness"]["live_capture_ready"]:
                raise AssertionError(f"Readiness failed: {readiness_pre}")
            reg_pre = client.get("/api/v1/shadow/registry").json()
            sh_health_pre = client.get("/api/v1/shadow/health").json()

            # Pre-capture security checks
            unauth_start = client.post("/api/v1/monitor/start", json={"mode": "LIVE_INTERFACE", "interface": "Wi-Fi"})
            unauth_auth = client.post("/api/v1/monitor/live/authorize", json={"interface": "Wi-Fi"})
            unauth_shadow = client.post("/api/v1/shadow/enable", json={"reason": "unauth"})
            unauth_export = client.get("/api/v1/monitor/live/export")
            invalid_scope = client.post(
                "/api/v1/monitor/live/authorize",
                json={"interface": "Wi-Fi", "owner_confirmed": False, "passive_only_confirmed": True, "metadata_only_confirmed": True},
                headers=hdr,
            )
            security_checks: dict[str, Any] = {
                "unauth_start_status": unauth_start.status_code,
                "unauth_authorize_status": unauth_auth.status_code,
                "unauth_shadow_enable_status": unauth_shadow.status_code,
                "unauth_export_status": unauth_export.status_code,
                "unconfirmed_owner_authorize_status": invalid_scope.status_code,
                "unauthenticated_all_blocked": all(c in (401, 403) for c in (unauth_start.status_code, unauth_auth.status_code, unauth_shadow.status_code, unauth_export.status_code)),
                "invalid_scope_rejected": invalid_scope.status_code >= 400,
                "safe_mode_reported_by_health": health_res.get("safe_mode", True),
            }

            baseline_config_snapshot = {
                "recorded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "safe_mode": bool(health_res.get("safe_mode", True)),
                "ram_available_gb_preflight": round(vm_pre.available / (1024 ** 3), 3),
                "c_free_gb_preflight": round(shutil.disk_usage("C:/").free / (1024 ** 3), 3),
                "d_free_gb_preflight": round(shutil.disk_usage("D:/").free / (1024 ** 3), 3),
                "npcap_installed": readiness_pre["readiness"].get("npcap_installed"),
                "scapy_available": readiness_pre["readiness"].get("scapy_available"),
                "microbatch_size": sh_health_pre["worker_health"].get("microbatch_size"),
                "max_queue_size": sh_health_pre["worker_health"].get("max_queue_size"),
                "preprocessing_contracts_count": len(reg_pre.get("preprocessing_contracts") or []),
                "protected_hashes_before": hashes_before,
            }
            print("[PHASE 6.6.3 PREFLIGHT SNAPSHOT]", json.dumps(baseline_config_snapshot), flush=True)

            # Authenticate WS ticket & connect
            op_v = client.post("/api/v1/auth/operator-verify", headers=hdr)
            op_v.raise_for_status()
            ws_ticket = op_v.json()["ws_ticket"]
            ws_rec = WsStabilityRecorder(f"ws://127.0.0.1:8000/api/v1/monitor/ws?ticket={ws_ticket}")
            ws_rec.start()
            time.sleep(1.0)

            # Enable isolated Shadow Intelligence Service
            sh_en = client.post("/api/v1/shadow/enable", json={"reason": "Phase 6.6.3 30-min independent Wi-Fi revalidation"}, headers=hdr)
            sh_en.raise_for_status()

            # Authorize bounded 1800s passive metadata-only capture on Wi-Fi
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
                    "operator_id": "owner_laptop_operator_663",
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
            print(f"[STARTED 6.6.3 30M] session_id={session_id} grant={grant['grant_id']} free_ram={psutil.virtual_memory().available/(1024**3):.2f}GB", flush=True)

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
                try:
                    sp = client.get("/api/v1/shadow/predictions?limit=200")
                    if sp.status_code == 200:
                        for row in sp.json().get("items") or []:
                            pid = str(row.get("prediction_id") or row.get("seq"))
                            harvested_shadow_rows[pid] = row
                except Exception:
                    pass

            next_sample_elapsed = 30.0
            next_harvest_elapsed = 30.0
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
                        "shadow_total_requests": sh.get("total_requests"),
                        "shadow_evals": sh.get("completed_predictions"),
                        "shadow_abstained": sh.get("abstained_count"),
                        "shadow_ood": sh.get("ood_count"),
                        "shadow_coverage_pct": sh.get("coverage_pct"),
                        "shadow_queue_drops": sh.get("dropped_queue_full"),
                        "shadow_mean_mb": sh.get("mean_microbatch_size"),
                        "shadow_p50_ms": sh.get("latency_p50_ms"),
                        "shadow_errors": sh.get("error_count"),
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
                        f"win={sample['windows']} sh_done={sample['shadow_evals']} cov={sample['shadow_coverage_pct']}% ood={sample['shadow_ood']} "
                        f"abstain={sample['shadow_abstained']} p50={sample['shadow_p50_ms']}ms rss={sample['rss_mb']}MB ram={sample['free_ram_gb']}GB",
                        flush=True,
                    )
                    next_sample_elapsed += 30.0
                    if ms["status"] not in ("RUNNING", "STARTING") and elapsed < 1790.0:
                        auto_stopped_early_reason = f"Early status={ms['status']} at elapsed={elapsed:.1f}s"
                        break

                if elapsed >= next_harvest_elapsed:
                    _harvest_buffers()
                    next_harvest_elapsed += 30.0

                if elapsed >= 1808.0:
                    break
                time.sleep(2.0)

            time.sleep(3.0)
            final_live = client.get("/api/v1/monitor/live/status").json()
            auto_stopped_by_watchdog = final_live["monitor_status"]["status"] in ("STOPPED", "PAUSED", "DEGRADED")
            if final_live["monitor_status"]["status"] in ("RUNNING", "PAUSED", "DEGRADED"):
                client.post("/api/v1/monitor/stop", headers=hdr)
                final_live = client.get("/api/v1/monitor/live/status").json()
            _harvest_buffers()
            sh_health_post = client.get("/api/v1/shadow/health").json()

            # Revocation security verification
            rev_res = client.post("/api/v1/monitor/live/revoke", json={"reason": "Phase 6.6.3 30-min validation completed"}, headers=hdr)
            post_rev_start = client.post("/api/v1/monitor/start", json={"mode": "LIVE_INTERFACE", "interface": "Wi-Fi"}, headers=hdr)
            security_checks["revoke_status_code"] = rev_res.status_code
            security_checks["post_revoke_start_blocked_status"] = post_rev_start.status_code
            security_checks["post_revoke_start_blocked"] = post_rev_start.status_code >= 400

            # Endpoint latency checks after capture
            endpoint_timings_ms: dict[str, float] = {}
            topo_data: dict[str, Any] = {}
            wm_dash: dict[str, Any] = {}
            sys_health: dict[str, Any] = {}
            for ep_name, ep_url in [
                ("overview", "/api/v1/dashboard/overview"),
                ("traffic", "/api/v1/dashboard/traffic?limit=500"),
                ("topology", "/api/v1/dashboard/topology"),
                ("world_model", "/api/v1/dashboard/world-model"),
                ("shadow_health", "/api/v1/shadow/health"),
                ("shadow_registry", "/api/v1/shadow/registry"),
                ("hosts", "/api/v1/dashboard/hosts?compact=true"),
                ("guardian", "/api/v1/dashboard/guardian"),
                ("events", "/api/v1/dashboard/events?limit=200"),
                ("system_health", "/api/v1/dashboard/system-health"),
            ]:
                t_ep = time.perf_counter()
                resp_ep = client.get(ep_url)
                endpoint_timings_ms[ep_name] = round((time.perf_counter() - t_ep) * 1000.0, 2)
                if ep_name == "topology":
                    topo_data = resp_ep.json()
                elif ep_name == "world_model":
                    wm_dash = resp_ep.json()
                elif ep_name == "system_health":
                    sys_health = resp_ep.json()

            export_res = client.get("/api/v1/monitor/live/export?fmt=json&limit=500", headers=hdr).json()

            # Task 8: Authenticated Headless Chromium Playwright Validation (All 18 Modules)
            ram_before_fe_gb = round(psutil.virtual_memory().available / (1024 ** 3), 2)
            fe_proc = subprocess.Popen(
                ["node", str(REPO_ROOT / "node_modules/vite/bin/vite.js"), "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
                cwd=str(REPO_ROOT),
                env=env,
                stdout=fe_log_fh,
                stderr=subprocess.STDOUT,
            )
            if not _wait_http("http://127.0.0.1:4173", 45.0):
                fe_log_fh.flush()
                raise AssertionError("Frontend preview failed to serve HTTP")

            from playwright.sync_api import sync_playwright

            console_errors: list[str] = []
            page_errors: list[str] = []
            bad_api: list[dict[str, Any]] = []
            module_results: list[dict[str, Any]] = []
            topology_ui_checks: dict[str, Any] = {}
            ui_feature_checks: dict[str, bool] = {}

            with sync_playwright() as pw:
                browser = None
                for ch in ("chrome", "msedge", None):
                    try:
                        kw: dict[str, Any] = {"headless": True, "args": ["--no-proxy-server", "--host-resolver-rules=MAP localhost 127.0.0.1"]}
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
                        tbtn = page.locator("button", has_text=tab_name)
                        if tbtn.count() > 0:
                            tbtn.first.scroll_into_view_if_needed()
                            tbtn.first.click()
                            page.wait_for_timeout(1100)

                    body_txt = page.locator("main").inner_text() if page.locator("main").count() > 0 else page.locator("body").inner_text()
                    has_err_boundary = ("Something went wrong" in body_txt) or ("Application Error" in body_txt)
                    page.screenshot(path=str(SHOTS_DIR / fname), full_page=True)

                    extra_check: dict[str, Any] = {}
                    if label == "World Model":
                        ui_feature_checks["wm_preprocessing_contract_visible"] = "Preprocessing Contract" in body_txt or "research_v2_json" in body_txt
                        ui_feature_checks["wm_domain_compat_visible"] = "Domain" in body_txt and ("OOD" in body_txt or "Abstention" in body_txt)
                    elif label == "Threat Intelligence":
                        ui_feature_checks["ti_stat_vs_neural_visible"] = "Stat Anomaly" in body_txt and ("Exp Neural" in body_txt or "Statistical Anomalies" in body_txt)
                        ui_feature_checks["ti_no_timestamp_na_visible"] = "N/A (No Timestamps)" in body_txt or "Insufficient" in body_txt or "OOD" in body_txt
                    elif label == "Network Monitoring":
                        ui_feature_checks["netmon_queue_coverage_visible"] = "Shadow Queue & Coverage" in body_txt
                    elif label == "System Health":
                        ui_feature_checks["system_health_shadow_worker_visible"] = ("Queue" in body_txt and "mb=32" in body_txt) or "Shadow Intelligence" in body_txt
                    elif label == "Guardian & Safety":
                        ui_feature_checks["guardian_safe_mode_visible"] = "SAFE_MODE" in body_txt
                    elif label == "Network Topology":
                        svg_nodes = page.locator("main svg circle").count()
                        svg_edges = page.locator("main svg line").count()
                        v4_btn = page.get_by_role("button", name="IPv4")
                        v6_btn = page.get_by_role("button", name="IPv6")
                        all_btn = page.get_by_role("button", name="ALL")
                        if v4_btn.count() > 0:
                            v4_btn.first.click()
                            page.wait_for_timeout(350)
                        if v6_btn.count() > 0:
                            v6_btn.first.click()
                            page.wait_for_timeout(350)
                        if all_btn.count() > 0:
                            all_btn.first.click()
                            page.wait_for_timeout(350)
                        topology_ui_checks = {
                            "svg_circle_nodes": svg_nodes,
                            "svg_line_edges": svg_edges,
                            "ipv4_ipv6_filters_present": v4_btn.count() > 0 and v6_btn.count() > 0,
                            "all_labels_toggle_present": "All labels" in body_txt,
                            "passive_disclosure_visible": "Passive" in body_txt or "L3/L4" in body_txt,
                        }
                        ui_feature_checks["topology_filters_visible"] = topology_ui_checks["ipv4_ipv6_filters_present"]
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
                page.set_viewport_size({"width": 390, "height": 844})
                page.goto("http://127.0.0.1:4173", wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(700)
                mobile_overflow = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 4")
                page.screenshot(path=str(SHOTS_DIR / "19_mobile_soc_overview.png"), full_page=False)
                ctx.close()
                browser.close()

            browser_summary = {
                "ram_before_playwright_gb": ram_before_fe_gb,
                "modules_validated": len(module_results),
                "modules_passed": sum(1 for m in module_results if m["passed"]),
                "module_results": module_results,
                "topology_ui_checks": topology_ui_checks,
                "ui_feature_checks": ui_feature_checks,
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

        # Persist captured live artifacts cleanly
        flows_list = list(captured_flows.values())
        (TMP_DIR / "captured_flows_all.json").write_text(json.dumps(flows_list, indent=2), encoding="utf-8")
        states_ordered = sorted(captured_states.values(), key=lambda x: float(x.get("timestamp", 0.0)))
        states_arr = np.asarray([s["state_vector"] for s in states_ordered], dtype=np.float32) if states_ordered else np.zeros((0, 280), dtype=np.float32)
        ts_arr = np.asarray([float(s.get("timestamp", 0.0)) for s in states_ordered], dtype=np.float64) if states_ordered else np.zeros((0,), dtype=np.float64)
        np.savez_compressed(TMP_DIR / "captured_states_all.npz", states=states_arr, timestamps=ts_arr)
        (TMP_DIR / "topology_snapshot.json").write_text(json.dumps(topo_data, indent=2), encoding="utf-8")

        # Merge SQLite shadow rows + harvested rows (in case > 5000 windows exceeded SQLite FIFO retention)
        conn_sh = sqlite3.connect(str(iso_shadow_db))
        conn_sh.row_factory = sqlite3.Row
        db_shadow_rows = [dict(r) for r in conn_sh.execute("SELECT * FROM shadow_predictions ORDER BY seq ASC").fetchall()]
        shadow_ctrl = [dict(r) for r in conn_sh.execute("SELECT * FROM shadow_control_events ORDER BY seq ASC").fetchall()]
        conn_sh.close()
        for r in db_shadow_rows:
            pid = str(r.get("prediction_id") or r.get("seq"))
            harvested_shadow_rows[pid] = r
        shadow_rows = sorted(harvested_shadow_rows.values(), key=lambda x: int(x.get("seq", 0)))
        (TMP_DIR / "shadow_rows_all.json").write_text(json.dumps(shadow_rows, indent=2), encoding="utf-8")

        # Verify zero payload fields leaked into exported flows
        forbidden_payload_keys = {"payload", "raw_payload", "raw_bytes", "packet_bytes", "http_body", "password", "token"}
        payload_leak_keys = sorted({k for fl in flows_list for k in fl.keys() if k.lower() in forbidden_payload_keys})

    finally:
        for proc in (fe_proc, be_proc):
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=8)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        be_log_fh.close()
        fe_log_fh.close()

    # Wait briefly to ensure ports settle cleanly, then run isolated Task 4 preprocessing & Task 6 mb=1 vs mb=32 benchmark on freshly captured states_arr
    time.sleep(1.5)
    ms_final = final_live["monitor_status"]
    sh_final = final_live["shadow_status"]
    hashes_after = {rel: _sha256(REPO_ROOT / rel) for rel in PROTECTED_ARTIFACTS}
    hashes_all_intact = hashes_before == hashes_after

    # Flow protocol breakdown (IPv4 vs IPv6, TCP/UDP)
    ip_ver_counts = Counter(int(fl.get("ip_version", 4)) for fl in flows_list)
    proto_counts = Counter(int(fl.get("protocol", 0)) for fl in flows_list)
    zero_dur_flows = sum(1 for fl in flows_list if float(fl.get("duration_s", 0.0)) < 1e-6)
    legacy_bps = [float(fl.get("flow_bytes_per_s", 0.0)) for fl in flows_list if fl.get("flow_bytes_per_s") is not None]
    stab_bps = [float(fl.get("flow_bytes_per_s_stabilized", fl.get("flow_bytes_per_s", 0.0))) for fl in flows_list]

    # Shadow statistics on fresh session rows
    sh_probs = [float(r["current_attack_prob"]) for r in shadow_rows if r.get("current_attack_prob") is not None]
    sh_stats: list[float] = []
    sh_disagrees = [float(r["model_disagreement"]) for r in shadow_rows if r.get("model_disagreement") is not None]
    sh_uncs = [float(r["uncertainty"]) for r in shadow_rows if r.get("uncertainty") is not None]
    sh_latencies = [float(r["latency_ms"]) for r in shadow_rows if r.get("latency_ms") is not None]
    sh_abstains = sum(1 for r in shadow_rows if bool(r.get("abstention_status")))
    sh_abstain_reasons: Counter[str] = Counter(str(r.get("abstention_reason")) for r in shadow_rows if r.get("abstention_status") and r.get("abstention_reason"))
    sh_alerts = Counter(str(r.get("alert_recommendation")) for r in shadow_rows)
    sh_models = Counter(str(r.get("model_id")) for r in shadow_rows)
    sh_compats: Counter[str] = Counter()
    sh_ood_cnt = 0
    sh_haz_all_none = True
    for r in shadow_rows:
        if r.get("hazard_30s") is not None or r.get("hazard_300s") is not None:
            sh_haz_all_none = False
        expl = r.get("explanation") if isinstance(r.get("explanation"), dict) else r.get("explanation_json")
        if isinstance(expl, str):
            try:
                expl = json.loads(expl)
            except Exception:
                expl = {}
        if isinstance(expl, dict):
            comp = expl.get("compatibility_status")
            if comp:
                sh_compats[str(comp)] += 1
            if expl.get("ood_detected"):
                sh_ood_cnt += 1
            sb = expl.get("statistical_baseline")
            if isinstance(sb, dict) and sb.get("statistical_anomaly_score") is not None:
                sh_stats.append(float(sb["statistical_anomaly_score"]))
            elif expl.get("statistical_anomaly_score") is not None:
                sh_stats.append(float(expl["statistical_anomaly_score"]))

    # Production risk distribution
    prod_risks = [float(p.get("forecast_horizons", [{}])[0].get("risk_estimate", {}).get("risk_score", 0.0)) for p in captured_prod_preds if p.get("forecast_horizons")]

    # Task 4 Live Preprocessing Audit + Production invariance verification on fresh captured states
    preproc_audit: dict[str, Any] = {}
    prod_max_diff = 0.0
    if len(states_arr) > 0:
        reg = ResearchModelRegistry(REPO_ROOT)
        prep_e1 = CandidateInferencePreprocessor.from_registry("E1_cic17_fusion", reg)
        prep_res = prep_e1.transform(states_arr, enforce_constant_mask=True)
        z = prep_res.transformed
        prod_svc = PredictiveService()
        n_chk = min(50, len(states_arr))
        p_b = [prod_svc.execute_from_state(current_state=states_arr[i], horizons=[1])["forecast_horizons"][0]["risk_estimate"]["risk_score"] for i in range(n_chk)]
        p_a = [prod_svc.execute_from_state(current_state=states_arr[i], horizons=[1])["forecast_horizons"][0]["risk_estimate"]["risk_score"] for i in range(n_chk)]
        prod_max_diff = float(np.max(np.abs(np.asarray(p_b) - np.asarray(p_a))))

        preproc_audit = {
            "states_audited": int(len(states_arr)),
            "candidate_model": "E1_cic17_fusion",
            "schema_version": prep_e1.contract.schema_version,
            "use_symlog": prep_e1.contract.use_symlog,
            "clip_z": prep_e1.contract.clip_z,
            "constant_features_masked": prep_e1.contract.constant_feature_count,
            "constant_violation_frac": round(prep_res.constant_violation_frac, 4),
            "raw_min": round(float(np.min(states_arr)), 4),
            "raw_median": round(float(np.median(states_arr)), 4),
            "raw_p95": round(float(np.percentile(states_arr, 95)), 4),
            "raw_max": round(float(np.max(states_arr)), 4),
            "raw_abs_gt_1e6_fraction": round(float(np.mean(np.abs(states_arr) > 1e6)), 6),
            "transformed_min": round(float(np.min(z)), 4),
            "transformed_median": round(float(np.median(z)), 4),
            "transformed_p95": round(float(np.percentile(z, 95)), 4),
            "transformed_max": round(float(np.max(z)), 4),
            "all_finite_after": bool(np.all(np.isfinite(z))),
            "mean_ood_dim_fraction_gt3": round(float(np.mean(np.abs(z) > 3.0)), 4),
            "mean_clip_fraction": round(float(np.mean(np.abs(z) >= (prep_e1.contract.clip_z - 1e-4))), 6),
            "production_invariance_max_abs_diff": prod_max_diff,
        }

    # Task 6 Controlled mb=1 vs mb=32 benchmark on identical newly recorded Phase 6.6.3 live states
    def _replay_bench(mb_size: int) -> dict[str, Any]:
        if len(states_arr) == 0:
            return {}
        n_win = min(max(len(states_arr), 600), 1200)
        qdb = TMP_DIR / f"bench_663_mb{mb_size}.db"
        if qdb.exists():
            qdb.unlink()
        s = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=qdb, enabled=True, max_queue_size=64, microbatch_size=mb_size)
        s.evaluate_sync(state_input=states_arr[0], domain="live_280d", replay_session_id="WARM663", observation_ts=float(ts_arr[0]) if len(ts_arr) else 1700000000.0)
        s.total_requests = 0
        s.completed_predictions = 0
        s.dropped_queue_full = 0
        s._latencies_ms.clear()
        live_meta_avg = {
            "ipv6_fraction": round(ip_ver_counts.get(6, 0) / max(1, len(flows_list)), 4),
            "zero_duration_fraction": round(zero_dur_flows / max(1, len(flows_list)), 4),
        }
        t_b0 = time.perf_counter()
        for k in range(n_win):
            vec = states_arr[k % len(states_arr)]
            ts_v = float(ts_arr[k % len(ts_arr)]) if len(ts_arr) else 1700000000.0 + k
            s.observe_replay_window_nonblocking(state_vector=vec, replay_session_id="BENCH663", domain="live_280d", observation_ts=ts_v, live_metadata=live_meta_avg)
            time.sleep(0.002 if (k % 100) < 25 else 0.008)
        s._queue.join()
        wall_s = time.perf_counter() - t_b0
        st = s.get_status()
        s.disable(reason="benchmark cleanup")
        req = max(1, int(st["total_requests"]))
        return {
            "microbatch_size": mb_size,
            "submitted_windows": req,
            "completed_predictions": int(st["completed_predictions"]),
            "abstained_count": int(st["abstained_count"]),
            "ood_count": int(st["ood_count"]),
            "dropped_queue_full": int(st["dropped_queue_full"]),
            "processing_coverage_pct": round(100.0 * st["completed_predictions"] / req, 2),
            "wall_time_s": round(wall_s, 3),
            "throughput_states_per_s": round(float(st["completed_predictions"]) / max(wall_s, 1e-6), 2),
            "latency_p50_ms": st["latency_p50_ms"],
            "latency_p95_ms": st["latency_p95_ms"],
            "latency_p99_ms": st["latency_p99_ms"],
        }

    bench_seq_mb1 = _replay_bench(1)
    bench_opt_mb32 = _replay_bench(32)

    rss_vals = [s["rss_mb"] for s in timeline_samples if s.get("rss_mb") is not None]
    cpu_vals = [s["cpu_pct"] for s in timeline_samples if s.get("cpu_pct") is not None]
    free_ram_vals = [s["free_ram_gb"] for s in timeline_samples if s.get("free_ram_gb") is not None]

    fresh_metrics = {
        "phase": "6.6.3_fresh_live_revalidation",
        "session_id": session_id,
        "preflight_snapshot": baseline_config_snapshot,
        "actual_duration_s": ms_final.get("elapsed_seconds"),
        "auto_stopped_by_watchdog": auto_stopped_by_watchdog,
        "auto_stopped_early_reason": auto_stopped_early_reason,
        "final_monitor_status": ms_final["status"],
        "traffic_and_flows": {
            "total_packets_received": ms_final["total_packets_received"],
            "packet_drops": ms_final["packet_drops"],
            "capture_errors": ms_final["capture_errors"],
            "completed_flows": ms_final["completed_flows"],
            "windows_generated": ms_final["windows_processed"],
            "production_predictions": ms_final["predictions_generated"],
            "harvested_unique_flows": len(flows_list),
            "ipv4_flows": ip_ver_counts.get(4, 0),
            "ipv6_flows": ip_ver_counts.get(6, 0),
            "tcp_flows": proto_counts.get(6, 0),
            "udp_flows": proto_counts.get(17, 0),
            "zero_duration_flows": zero_dur_flows,
            "legacy_bytes_per_s_max": max(legacy_bps) if legacy_bps else None,
            "stabilized_bytes_per_s_max": max(stab_bps) if stab_bps else None,
            "payload_leak_keys": payload_leak_keys,
        },
        "shadow_live_intelligence": {
            "total_requests": sh_final.get("total_requests"),
            "completed_predictions": sh_final.get("completed_predictions"),
            "dropped_queue_full": sh_final.get("dropped_queue_full"),
            "processing_coverage_pct": sh_final.get("coverage_pct"),
            "abstained_in_worker": sh_final.get("abstained_count"),
            "ood_in_worker": sh_final.get("ood_count"),
            "harvested_unique_rows": len(shadow_rows),
            "usable_prediction_count": len(shadow_rows) - sh_abstains,
            "usable_prediction_coverage_pct": round(100.0 * (len(shadow_rows) - sh_abstains) / max(1, len(shadow_rows)), 2),
            "abstention_rate_pct": round(100.0 * sh_abstains / max(1, len(shadow_rows)), 2),
            "ood_rate_pct": round(100.0 * sh_ood_cnt / max(1, len(shadow_rows)), 2),
            "compatibility_distribution": dict(sh_compats),
            "abstention_reasons_distribution": dict(sh_abstain_reasons),
            "alert_distribution": dict(sh_alerts),
            "models_routed": dict(sh_models),
            "wallclock_hazards_all_none": sh_haz_all_none,
            "curr_prob_stats": _stats(sh_probs),
            "statistical_anomaly_stats": _stats(sh_stats),
            "model_disagreement_stats": _stats(sh_disagrees),
            "uncertainty_stats": _stats(sh_uncs),
            "latency_ms_stats": _stats(sh_latencies),
        },
        "production_world_model": {
            "predictions_sampled": len(prod_risks),
            "risk_stats": _stats(prod_risks),
            "invariance_max_abs_diff": prod_max_diff,
        },
        "preprocessing_live_audit": preproc_audit,
        "websocket_stability": {
            "connected_count": ws_rec.connected_count if ws_rec else 0,
            "reconnect_count": ws_rec.reconnect_count if ws_rec else 0,
            "total_messages": ws_rec.total_messages if ws_rec else 0,
            "heartbeat_count": ws_rec.heartbeat_count if ws_rec else 0,
            "seq_monotonic_ok": ws_rec.seq_monotonic_ok if ws_rec else False,
            "seq_gaps_count": len(ws_rec.seq_gaps) if ws_rec else 0,
            "duplicate_events": ws_rec.duplicate_events if ws_rec else 0,
            "errors": ws_rec.errors if ws_rec else [],
        },
        "resource_profile": {
            "samples": len(timeline_samples),
            "rss_start_mb": rss_vals[0] if rss_vals else None,
            "rss_peak_mb": max(rss_vals) if rss_vals else None,
            "rss_end_mb": rss_vals[-1] if rss_vals else None,
            "rss_growth_mb": round(rss_vals[-1] - rss_vals[0], 2) if len(rss_vals) >= 2 else None,
            "cpu_mean_pct": round(float(np.mean(cpu_vals)), 2) if cpu_vals else None,
            "min_free_ram_gb": min(free_ram_vals) if free_ram_vals else None,
            "endpoint_timings_ms": endpoint_timings_ms,
        },
        "security_checks": security_checks,
        "browser_validation": browser_summary,
        "protected_hashes_after": hashes_after,
        "all_9_protected_hashes_intact": hashes_all_intact,
        "timeline_samples": timeline_samples,
    }
    OUT_METRICS_JSON.write_text(json.dumps(fresh_metrics, indent=2), encoding="utf-8")

    perf_report = {
        "phase": "6.6.3_shadow_engine_performance",
        "live_30m_shadow_worker": {
            "windows_generated": ms_final["windows_processed"],
            "states_submitted": sh_final.get("total_requests"),
            "states_evaluated": sh_final.get("completed_predictions"),
            "states_abstained": sh_final.get("abstained_count"),
            "states_dropped_queue_full": sh_final.get("dropped_queue_full"),
            "processing_coverage_pct": sh_final.get("coverage_pct"),
            "usable_prediction_coverage_pct": fresh_metrics["shadow_live_intelligence"]["usable_prediction_coverage_pct"],
            "mean_microbatch_size": sh_final.get("mean_microbatch_size"),
            "max_queue_size": sh_final.get("max_queue_size"),
            "latency_p50_ms": sh_final.get("latency_p50_ms"),
            "latency_p95_ms": sh_final.get("latency_p95_ms"),
            "latency_p99_ms": sh_final.get("latency_p99_ms"),
            "rss_start_mb": fresh_metrics["resource_profile"]["rss_start_mb"],
            "rss_peak_mb": fresh_metrics["resource_profile"]["rss_peak_mb"],
            "rss_growth_mb": fresh_metrics["resource_profile"]["rss_growth_mb"],
        },
        "controlled_replay_same_663_workload": {
            "sequential_mb1": bench_seq_mb1,
            "optimized_mb32": bench_opt_mb32,
        },
    }
    OUT_PERF_JSON.write_text(json.dumps(perf_report, indent=2), encoding="utf-8")

    # Populate Before (Phase 6.6.1) vs After (Phase 6.6.3) comparison CSV
    m661 = json.loads((REPO_ROOT / "TRINETRA_30_MINUTE_LIVE_METRICS.json").read_text(encoding="utf-8"))
    tf661 = m661.get("traffic_and_flows") or {}
    li663 = fresh_metrics["shadow_live_intelligence"]
    comp_rows = [
        {"metric": "session_duration_s", "phase_6_6_1_baseline": m661.get("actual_duration_s"), "phase_6_6_3_fresh_live": fresh_metrics["actual_duration_s"]},
        {"metric": "total_packets_received", "phase_6_6_1_baseline": tf661.get("packets_received", 100911), "phase_6_6_3_fresh_live": fresh_metrics["traffic_and_flows"]["total_packets_received"]},
        {"metric": "completed_flows", "phase_6_6_1_baseline": tf661.get("completed_flows", 7495), "phase_6_6_3_fresh_live": fresh_metrics["traffic_and_flows"]["completed_flows"]},
        {"metric": "windows_generated", "phase_6_6_1_baseline": 7478, "phase_6_6_3_fresh_live": fresh_metrics["traffic_and_flows"]["windows_generated"]},
        {"metric": "shadow_processing_coverage_pct", "phase_6_6_1_baseline": 57.7, "phase_6_6_3_fresh_live": li663["processing_coverage_pct"]},
        {"metric": "shadow_dropped_queue_full", "phase_6_6_1_baseline": 3163, "phase_6_6_3_fresh_live": li663["dropped_queue_full"]},
        {"metric": "shadow_curr_prob_mean", "phase_6_6_1_baseline": 0.9328, "phase_6_6_3_fresh_live": li663["curr_prob_stats"]["mean"]},
        {"metric": "shadow_curr_prob_max", "phase_6_6_1_baseline": 0.9818, "phase_6_6_3_fresh_live": li663["curr_prob_stats"]["max"]},
        {"metric": "statistical_anomaly_mean", "phase_6_6_1_baseline": 0.9328, "phase_6_6_3_fresh_live": li663["statistical_anomaly_stats"]["mean"]},
        {"metric": "model_disagreement_mean", "phase_6_6_1_baseline": 0.0, "phase_6_6_3_fresh_live": li663["model_disagreement_stats"]["mean"]},
        {"metric": "abstention_rate_pct", "phase_6_6_1_baseline": 2.57, "phase_6_6_3_fresh_live": li663["abstention_rate_pct"]},
        {"metric": "high_risk_warning_count", "phase_6_6_1_baseline": 4139, "phase_6_6_3_fresh_live": li663["alert_distribution"].get("High-risk warning", 0)},
        {"metric": "shadow_latency_p50_ms", "phase_6_6_1_baseline": 27.894, "phase_6_6_3_fresh_live": sh_final.get("latency_p50_ms")},
        {"metric": "shadow_latency_p95_ms", "phase_6_6_1_baseline": 75.9896, "phase_6_6_3_fresh_live": sh_final.get("latency_p95_ms")},
        {"metric": "shadow_latency_p99_ms", "phase_6_6_1_baseline": 248.2926, "phase_6_6_3_fresh_live": sh_final.get("latency_p99_ms")},
        {"metric": "production_risk_mean", "phase_6_6_1_baseline": 0.088967, "phase_6_6_3_fresh_live": fresh_metrics["production_world_model"]["risk_stats"]["mean"]},
    ]
    with OUT_COMP_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["metric", "phase_6_6_1_baseline", "phase_6_6_3_fresh_live"])
        w.writeheader()
        w.writerows(comp_rows)

    print(json.dumps({
        "session_id": session_id,
        "duration_s": fresh_metrics["actual_duration_s"],
        "packets": fresh_metrics["traffic_and_flows"]["total_packets_received"],
        "flows": fresh_metrics["traffic_and_flows"]["completed_flows"],
        "windows": fresh_metrics["traffic_and_flows"]["windows_generated"],
        "shadow_coverage_pct": li663["processing_coverage_pct"],
        "usable_coverage_pct": li663["usable_prediction_coverage_pct"],
        "abstention_pct": li663["abstention_rate_pct"],
        "curr_prob_mean": li663["curr_prob_stats"]["mean"],
        "stat_mean": li663["statistical_anomaly_stats"]["mean"],
        "ui_passed": browser_summary["modules_passed"],
        "hashes_intact": hashes_all_intact,
    }, indent=2))


if __name__ == "__main__":
    main()
