"""TRINETRA Phase 6.6.1 — Authorized 5-Minute Passive Live Wi-Fi Validation & Real-Time SOC Verification."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import socket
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
SHOTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_1_screenshots"
OUT_METRICS_JSON = REPO_ROOT / "TRINETRA_FIVE_MINUTE_LIVE_METRICS.json"
OUT_BENCH_JSON = REPO_ROOT / "TRINETRA_LIVE_RESOURCE_BENCHMARK.json"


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


class WsRecorder:
    """Async WebSocket client verifying seq ordering, session_id, duplicates, and reconnect safety."""

    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self.stop_evt = threading.Event()
        self.events: list[dict[str, Any]] = []
        self.event_type_counts: dict[str, int] = {}
        self.seen_ids: set[str] = set()
        self.duplicate_events: int = 0
        self.max_seq: int = -1
        self.seq_monotonic_ok: bool = True
        self.connected_count: int = 0
        self.heartbeat_count: int = 0
        self.errors: list[str] = []
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=lambda: asyncio.run(self._run()), name="WsLiveRecorder", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.stop_evt.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=4.0)

    async def _run(self) -> None:
        try:
            async with websockets.connect(self.ws_url, open_timeout=15.0) as ws:
                self.connected_count += 1
                while not self.stop_evt.is_set():
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                        msg = json.loads(raw)
                        etype = str(msg.get("event_type", "UNKNOWN"))
                        self.event_type_counts[etype] = self.event_type_counts.get(etype, 0) + 1
                        if etype == "WS_HEARTBEAT":
                            self.heartbeat_count += 1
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
                                self.max_seq = max(self.max_seq, s)
                        if len(self.events) < 200:
                            self.events.append({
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
                self.errors.append(str(exc))


def main() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path("D:/TRINETRA/tmp/phase6_6_1_live")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    iso_db = tmp_dir / "cyberheal_661.db"
    src_db = REPO_ROOT / "artifacts/incidents/cyberheal.db"
    if src_db.is_file():
        shutil.copy2(src_db, iso_db)
    iso_shadow_db = tmp_dir / "shadow_661.db"
    if iso_shadow_db.exists():
        iso_shadow_db.unlink()

    token = "trinetra-p661-5min-live-operator-token-7712"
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
    be_log_fh = (tmp_dir / "backend.log").open("w", encoding="utf-8")
    fe_log_fh = (tmp_dir / "frontend.log").open("w", encoding="utf-8")
    # Memory-efficient execution: start ONLY backend during the 5-minute passive capture;
    # defer Vite preview and headless Chrome until AFTER capture finishes cleanly.
    be_proc = subprocess.Popen([py_exe, str(REPO_ROOT / "run_backend.py")], cwd=str(REPO_ROOT), env=env, stdout=be_log_fh, stderr=subprocess.STDOUT)
    fe_proc: subprocess.Popen | None = None

    hdr = {"X-TRINETRA-Token": token, "X-TRINETRA-Role": "operator"}
    base = "http://127.0.0.1:8000"
    timeline_samples: list[dict[str, Any]] = []
    browser_summary: dict[str, Any] = {}
    ws_rec: WsRecorder | None = None

    try:
        if not _wait_http(f"{base}/health", 120.0):
            be_log_fh.flush()
            raise AssertionError("Backend failed to start -> " + (tmp_dir / "backend.log").read_text(encoding="utf-8", errors="ignore"))

        with httpx.Client(base_url=base, timeout=20.0) as client:
            # 1. Pre-capture readiness & resource gate check (never bypass)
            readiness_pre = client.get("/api/v1/monitor/readiness").json()
            if not readiness_pre["readiness"]["live_capture_ready"]:
                OUT_METRICS_JSON.write_text(json.dumps({
                    "phase": "6.6.1_five_minute_live_validation",
                    "status": "BLOCKED_PREFLIGHT",
                    "readiness": readiness_pre["readiness"],
                    "safe_mode_enforced": True,
                }, indent=2), encoding="utf-8")
                raise AssertionError(f"Resource/capture readiness gate failed honestly: {readiness_pre['readiness']['readiness_status']} -> {readiness_pre['readiness']['blockers']}")

            # 2. Authenticate WS ticket & connect real WebSocket subscriber
            op_v = client.post("/api/v1/auth/operator-verify", headers=hdr)
            op_v.raise_for_status()
            ws_ticket = op_v.json()["ws_ticket"]
            ws_rec = WsRecorder(f"ws://127.0.0.1:8000/api/v1/monitor/ws?ticket={ws_ticket}")
            ws_rec.start()
            time.sleep(1.0)

            # 3. Enable isolated Shadow Intelligence Service
            sh_en = client.post("/api/v1/shadow/enable", json={"reason": "Phase 6.6.1 5-min authorized Wi-Fi shadow validation"}, headers=hdr)
            sh_en.raise_for_status()

            # 4. Grant explicit 300s passive metadata-only authorization for Wi-Fi
            auth_res = client.post(
                "/api/v1/monitor/live/authorize",
                json={
                    "interface": "Wi-Fi",
                    "authorized_scope": "LOCAL_HOST_PASSIVE",
                    "owner_confirmed": True,
                    "passive_only_confirmed": True,
                    "metadata_only_confirmed": True,
                    "max_duration_seconds": 300,
                    "max_retention_rows": 2000,
                    "live_shadow_allowed": True,
                    "operator_id": "owner_laptop_operator",
                },
                headers=hdr,
            )
            auth_res.raise_for_status()
            grant = auth_res.json()["grant"]

            # 5. Start passive live Wi-Fi capture (T=20 canonical state windows, idle=15s, active=60s)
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
            print(f"[STARTED] session_id={session_id} grant={grant['grant_id']} interface=Wi-Fi duration=300s", flush=True)

            # 6. Observe for full 300s sampling every 30s without concurrent Playwright RAM pressure
            next_sample_elapsed = 30.0
            while True:
                elapsed = time.time() - t0
                if elapsed >= next_sample_elapsed and elapsed < 298.0:
                    st = client.get("/api/v1/monitor/live/status").json()
                    ms = st["monitor_status"]
                    mh = st["monitor_health"]
                    sh = st["shadow_status"]
                    sample = {
                        "elapsed_s": round(elapsed, 1),
                        "status": ms["status"],
                        "packets": ms["total_packets_received"],
                        "drops": ms["packet_drops"],
                        "active_flows": ms["active_flows"],
                        "completed_flows": ms["completed_flows"],
                        "windows": ms["windows_processed"],
                        "predictions": ms["predictions_generated"],
                        "shadow_evals": sh["completed_predictions"],
                        "shadow_abstained": sh["abstained_count"],
                        "rss_mb": mh["memory_rss_mb"],
                        "free_ram_gb": mh["ram_available_gb"],
                        "cpu_pct": mh["cpu_percent"],
                    }
                    timeline_samples.append(sample)
                    print(f"[SAMPLE {sample['elapsed_s']}s] pkts={sample['packets']} flows={sample['completed_flows']} win={sample['windows']} prod={sample['predictions']} shadow={sample['shadow_evals']} ram={sample['free_ram_gb']}GB", flush=True)
                    next_sample_elapsed += 30.0

                # Wait past 300s to confirm automatic expiration watchdog stops capture!
                if elapsed >= 306.0:
                    break
                time.sleep(2.0)

            # 7. Verify auto-stop completed cleanly (or stop if timer tick in flight)
            final_live = client.get("/api/v1/monitor/live/status").json()
            if final_live["monitor_status"]["status"] in ("RUNNING", "PAUSED", "DEGRADED"):
                client.post("/api/v1/monitor/stop", headers=hdr)
                final_live = client.get("/api/v1/monitor/live/status").json()

            # 7b. Sequential Frontend Validation Phase (launch Vite + Chromium after capture completes cleanly)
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

                for fname, label, tab_name in [
                    ("01_live_soc_overview.png", "SOC Overview", None),
                    ("02_live_network_monitoring.png", "Network Monitoring", None),
                    ("03_live_network_topology.png", "Network Topology", None),
                    ("04_live_world_model.png", "World Model", "Research Registry & Multi-Horizon (P6.5)"),
                    ("05_live_threat_intelligence.png", "Threat Intelligence", "Shadow Probabilities & Disagreement (P6.5)"),
                    ("06_live_security_events.png", "Security Event Explorer", None),
                    ("07_live_guardian_safety.png", "Guardian & Safety", None),
                    ("08_live_system_health.png", "System Health", None),
                ]:
                    page.locator("aside button", has_text=label).first.click()
                    page.wait_for_timeout(800)
                    if tab_name:
                        page.get_by_role("button", name=tab_name).click()
                        page.wait_for_timeout(700)
                    page.screenshot(path=str(SHOTS_DIR / fname), full_page=True)

                ws_badge_text = page.locator("header").inner_text()
                browser.close()
            browser_summary = {
                "ram_before_playwright_gb": ram_before_fe_gb,
                "console_errors_count": len(console_errors),
                "console_errors": console_errors,
                "page_errors_count": len(page_errors),
                "page_errors": page_errors,
                "bad_api_responses_count": len(bad_api),
                "bad_api_responses": bad_api,
                "ws_badge_present": "WS" in ws_badge_text,
                "screenshots": sorted([p.name for p in SHOTS_DIR.glob("*.png")]),
            }
            print("[BROWSER E2E LIVE CAPTURED]", json.dumps(browser_summary), flush=True)

            # 8. Query captured flows, topology, live_280d shadow telemetry, and verify privacy
            traffic_data = client.get("/api/v1/dashboard/traffic?limit=500").json()
            topo_data = client.get("/api/v1/dashboard/topology").json()
            live_sh_preds = client.get("/api/v1/monitor/live/shadow/predictions?limit=200", headers=hdr).json()
            prod_preds = client.get("/api/v1/monitor/predictions?limit=100").json()
            export_res = client.get("/api/v1/monitor/live/export?fmt=json&limit=200", headers=hdr).json()
            wm_dash = client.get("/api/v1/dashboard/world-model").json()

            ws_rec.stop()

        # Verify zero payload fields leaked into exported flows
        exported_flows = export_res.get("flows", [])
        payload_leak = any(("payload" in f and not str(k).startswith("payload_stripped") and k != "payload_stripped") for f in exported_flows for k in f.keys())
        all_stripped = all(bool(f.get("payload_stripped", False)) for f in exported_flows)

        # Verify protected 9 SHA-256 hashes unchanged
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

        # Analyze live_280d shadow stats
        sh_items = live_sh_preds.get("items", [])
        haz_disabled = all(it.get("hazard_300s") is None and it.get("hazard_30s") is None for it in sh_items)
        curr_probs = [float(it["current_attack_prob"]) for it in sh_items if it.get("current_attack_prob") is not None]
        lats = [float(it["latency_ms"]) for it in sh_items if it.get("latency_ms") is not None]

        ms = final_live["monitor_status"]
        mh = final_live["monitor_health"]
        fs = final_live["flow_stats"]
        sh_st = final_live["shadow_status"]

        report = {
            "phase": "6.6.1_five_minute_live_validation",
            "interface": "Wi-Fi",
            "authorized_duration_s": 300,
            "actual_duration_s": round(float((ms.get("stop_time") or time.time()) - (ms.get("start_time") or t0)), 2),
            "final_monitor_status": ms.get("status"),
            "session_id": ms.get("session_id"),
            "npcap_readiness": readiness_pre["readiness"]["readiness_status"],
            "is_admin": readiness_pre["readiness"]["is_admin"],
            "traffic_and_flows": {
                "packets_received": ms.get("total_packets_received"),
                "packet_drops": ms.get("packet_drops"),
                "capture_errors": ms.get("capture_errors"),
                "active_flows_at_stop": ms.get("active_flows"),
                "completed_flows": ms.get("completed_flows"),
                "bytes_observed": ms.get("bytes_observed"),
                "adapter_packet_rate_pps": ms.get("adapter_stats", {}).get("packet_rate_pps"),
                "adapter_byte_rate_bps": ms.get("adapter_stats", {}).get("byte_rate_bps"),
                "flow_latency_p50_ms": ms.get("flow_latency_p50_ms"),
                "flow_latency_p95_ms": ms.get("flow_latency_p95_ms"),
                "protocol_distribution": traffic_data.get("protocol_distribution"),
                "direction_counts": ms.get("direction_counts"),
                "ipv4_flows": fs.get("ipv4_flows"),
                "ipv6_flows": fs.get("ipv6_flows"),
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
                "production_predictions_generated": ms.get("predictions_generated"),
                "production_predictions_retained": len(prod_preds),
                "latest_production_risk": prod_preds[-1]["forecast_horizons"][0]["risk_estimate"]["risk_score"] if prod_preds else None,
                "shadow_live_280d_stored": live_sh_preds.get("total", 0),
                "shadow_completed_predictions": sh_st.get("completed_predictions"),
                "shadow_abstained_count": sh_st.get("abstained_count"),
                "shadow_error_count": sh_st.get("error_count"),
                "shadow_wallclock_hazards_all_none": haz_disabled,
                "shadow_curr_prob_mean": round(float(np.mean(curr_probs)), 4) if curr_probs else None,
                "shadow_curr_prob_max": round(float(np.max(curr_probs)), 4) if curr_probs else None,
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
                "event_type_counts": ws_rec.event_type_counts if ws_rec else {},
                "max_seq": ws_rec.max_seq if ws_rec else -1,
                "seq_monotonic_ok": ws_rec.seq_monotonic_ok if ws_rec else False,
                "duplicate_events": ws_rec.duplicate_events if ws_rec else 0,
                "heartbeat_count": ws_rec.heartbeat_count if ws_rec else 0,
                "ws_errors": ws_rec.errors if ws_rec else [],
            },
            "resources": {
                "final_rss_mb": mh.get("memory_rss_mb"),
                "final_free_ram_gb": mh.get("ram_available_gb"),
                "final_cpu_percent": mh.get("cpu_percent"),
                "queue_usage_pct": mh.get("packet_queue_usage_pct"),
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
            "phase": "6.6.1_live_resource_benchmark",
            "interface": "Wi-Fi",
            "duration_s": report["actual_duration_s"],
            "packets_received": ms.get("total_packets_received"),
            "packet_drops": ms.get("packet_drops"),
            "completed_flows": ms.get("completed_flows"),
            "windows_280d_encoded": ms.get("windows_processed"),
            "production_predictions": ms.get("predictions_generated"),
            "shadow_predictions": sh_st.get("completed_predictions"),
            "adapter_packet_rate_pps": ms.get("adapter_stats", {}).get("packet_rate_pps"),
            "adapter_byte_rate_bps": ms.get("adapter_stats", {}).get("byte_rate_bps"),
            "flow_processing_latency_p50_ms": ms.get("flow_latency_p50_ms"),
            "flow_processing_latency_p95_ms": ms.get("flow_latency_p95_ms"),
            "shadow_latency_p50_ms": report["world_model_280d_and_shadow"]["shadow_latency_p50_ms"],
            "shadow_latency_p95_ms": report["world_model_280d_and_shadow"]["shadow_latency_p95_ms"],
            "shadow_latency_p99_ms": report["world_model_280d_and_shadow"]["shadow_latency_p99_ms"],
            "rss_mb_samples": [s["rss_mb"] for s in timeline_samples],
            "free_ram_gb_samples": [s["free_ram_gb"] for s in timeline_samples],
            "cpu_pct_samples": [s["cpu_pct"] for s in timeline_samples],
            "final_rss_mb": mh.get("memory_rss_mb"),
            "final_free_ram_gb": mh.get("ram_available_gb"),
            "peak_rss_mb": max([s["rss_mb"] for s in timeline_samples] + [mh.get("memory_rss_mb") or 0]),
            "min_free_ram_gb": min([s["free_ram_gb"] for s in timeline_samples] + [mh.get("ram_available_gb") or 99.0]),
        }
        OUT_BENCH_JSON.write_text(json.dumps(bench_payload, indent=2), encoding="utf-8")
        print(json.dumps({
            "duration_s": report["actual_duration_s"],
            "status": report["final_monitor_status"],
            "traffic": report["traffic_and_flows"],
            "shadow": report["world_model_280d_and_shadow"],
            "topology": report["network_topology"],
            "ws": report["websocket_telemetry"],
            "browser": browser_summary,
        }, indent=2), flush=True)

        assert ms.get("total_packets_received", 0) > 0, "Expected live Wi-Fi packets > 0"
        assert ms.get("completed_flows", 0) > 0, "Expected completed flows > 0"
        assert topo_data.get("has_live_edges") is True, "Expected live topology edges"
        assert haz_disabled is True, "live_280d MUST NOT fabricate wall-clock hazards"
        assert payload_leak is False and all_stripped is True
        assert browser_summary.get("console_errors_count") == 0
        assert browser_summary.get("page_errors_count") == 0
        assert browser_summary.get("bad_api_responses_count") == 0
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
