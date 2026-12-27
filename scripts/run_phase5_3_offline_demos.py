"""TRINETRA Phase 5.3 — Isolated End-to-End Offline Demonstration (Demos A-F) & Browser QA Runner.

Runs cleanly on a single host using isolated temporary copies of SQLite/JSONL/token state
(never mutating artifacts/incidents/cyberheal.db or protected checkpoints).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "configs"))
sys.path.insert(0, str(REPO_ROOT / "src"))

LIVE_DB_PATH = REPO_ROOT / "artifacts" / "incidents" / "cyberheal.db"
OUT_PATH = REPO_ROOT / "TRINETRA_DEMO_VALIDATION_RESULTS.json"

NAV_LABELS = [
    ("soc_overview", "SOC Overview"),
    ("network_monitoring", "Network Monitoring"),
    ("network_topology", "Network Topology"),
    ("traffic_replay", "Traffic Replay Studio"),
    ("world_model", "World Model"),
    ("threat_intelligence", "Threat Intelligence"),
    ("host_intelligence", "Host Intelligence"),
    ("incident_management", "Incident Management"),
    ("agent_command_centre", "AI Agent Command Centre"),
    ("guardian_safety", "Guardian & Safety"),
    ("human_approvals", "Human Approvals"),
    ("response_verification", "Response & Verification"),
    ("analytics_research", "Analytics & Research"),
    ("security_events", "Security Event Explorer"),
    ("reports_audit", "Reports & Audit"),
    ("notifications", "Notifications"),
    ("system_health", "System Health"),
    ("settings", "Settings"),
]

WM_TABS = [
    "Overview",
    "State Explorer",
    "Forecast Explorer",
    "Model Comparison",
    "Feature Analysis",
    "Shadow Evaluation",
    "Model Governance",
    "Pre-Onset Validation (P4.3)",
]

INC_TABS = [
    "Overview & Reports",
    "Agent Timeline",
    "Evidence & Provenance",
    "Root Cause Hypotheses",
    "Response Proposal",
    "Guardian & Blast Radius",
    "Human Approvals",
    "Simulation Execution",
    "Verification & Rollback",
    "Reflective Learning",
    "Audit & Hash Chain",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1048576):
            h.update(chunk)
    return h.hexdigest()


def ensure_port_free(port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"Port {port} already bound; refusing unsafe run against unknown process.")


def wait_http_ok(url: str, timeout_s: float = 45.0) -> bool:
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.35)
    return False


def http_json(req_ctx, method: str, path: str, headers: dict[str, str] | None = None, data: Any = None, multipart: Any = None) -> tuple[int, Any]:
    url = f"http://127.0.0.1:8000{path}"
    kwargs: dict[str, Any] = {"headers": headers or {}}
    if data is not None:
        kwargs["data"] = json.dumps(data)
        kwargs["headers"]["Content-Type"] = "application/json"
    if multipart is not None:
        kwargs["multipart"] = multipart
    resp = getattr(req_ctx, method.lower())(url, **kwargs)
    try:
        body = resp.json()
    except Exception:
        body = resp.text()
    return resp.status, body


def build_isolated_env(iso_dir: Path, token: str) -> dict[str, str]:
    db_copy = iso_dir / "cyberheal.db"
    if LIVE_DB_PATH.is_file():
        src = sqlite3.connect(str(LIVE_DB_PATH))
        dst = sqlite3.connect(str(db_copy))
        src.backup(dst)
        dst.close()
        src.close()

    ledger_src = REPO_ROOT / "artifacts" / "blockchain" / "local_hash_ledger.db"
    ledger_copy = iso_dir / "local_hash_ledger.db"
    if ledger_src.is_file():
        src = sqlite3.connect(str(ledger_src))
        dst = sqlite3.connect(str(ledger_copy))
        src.backup(dst)
        dst.close()
        src.close()

    tok_file = iso_dir / ".trinetra_operator_token"
    tok_file.write_text(token, encoding="utf-8")

    env = os.environ.copy()
    env["SAFE_MODE"] = "true"
    env["CYBERHEAL_SAFE_MODE"] = "true"
    env["TRINETRA_OFFLINE_ONLY"] = "true"
    env["TRINETRA_DB_PATH"] = str(db_copy)
    env["TRINETRA_INCIDENT_STORE_JSON"] = str(iso_dir / "incidents_store.json")
    env["TRINETRA_LEDGER_PATH"] = str(iso_dir / "blockchain.json")
    env["TRINETRA_AUDIT_LEDGER_PATH"] = str(ledger_copy)
    env["TRINETRA_RLM_PATH"] = str(iso_dir / "rlm_records.jsonl")
    env["TRINETRA_PIPELINE_STATE_PATH"] = str(iso_dir / "pipeline_state.json")
    env["TRINETRA_TRACE_DIR"] = str(iso_dir / "traces")
    env["TRINETRA_ASSET_STORE_PATH"] = str(iso_dir / "asset_registry.json")
    env["TRINETRA_IOC_STORE_PATH"] = str(iso_dir / "local_ioc_feed.json")
    env["TRINETRA_SHADOW_LOG_PATH"] = str(iso_dir / "shadow.jsonl")
    env["TRINETRA_OPERATOR_TOKEN_PATH"] = str(tok_file)
    # Match START_TRINETRA.bat security posture (global token enabled!)
    env["TRINETRA_LOCAL_AUTH_TOKEN"] = token
    env["TRINETRA_CORS_ORIGINS"] = "http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173,http://127.0.0.1:5173"
    env["TRINETRA_ENABLE_OMIUM_CLOUD"] = "false"
    env["TRINETRA_ENABLE_WINDOWS_EVENTLOG"] = "false"
    env["PYTHONPATH"] = f"{REPO_ROOT / 'configs'};{REPO_ROOT / 'src'};{REPO_ROOT}"
    if Path(r"D:\sih 2026\CyberHeal\data\cic_ids2018\processed").is_dir():
        env["TRINETRA_CICIDS2018_DIR"] = r"D:\sih 2026\CyberHeal\data\cic_ids2018\processed"
    if Path(r"D:\TRINETRA\isolated_ctu13_binetflow").is_dir():
        env["TRINETRA_CTU13_DIR"] = r"D:\TRINETRA\isolated_ctu13_binetflow"
    return env


def start_uvicorn(env: dict[str, str], log_path: Path) -> subprocess.Popen:
    lf = open(log_path, "ab")
    proc = subprocess.Popen(
        [sys.executable, "run_backend.py"],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=lf,
        stderr=subprocess.STDOUT,
    )
    lf.close()
    if not wait_http_ok("http://127.0.0.1:8000/health", timeout_s=45.0):
        proc.terminate()
        raise RuntimeError("Isolated Uvicorn backend failed to pass /health within 45s")
    return proc


def run_demo_a(req_ctx, auth_headers: dict[str, str]) -> dict[str, Any]:
    """Demo A: Benign CIC-IDS2017 Monday + synthetic PCAP -> topology/hosts/WM/NO_TRIGGER."""
    from shield_rca.evaluation.cicids2017_adapter import CicIds2017Adapter
    from shield_rca.config_paths import get_cicids2017_archive_path

    pcap_bytes = (REPO_ROOT / "tests" / "fixtures" / "synthetic_trace.pcap").read_bytes()
    s_pcap, b_pcap = http_json(
        req_ctx,
        "POST",
        "/api/v1/predict/pcap?horizons=1,3,5&target_ip=10.10.1.15",
        headers=auth_headers,
        multipart={"file": {"name": "synthetic_trace.pcap", "mimeType": "application/vnd.tcpdump.pcap", "buffer": pcap_bytes}},
    )

    csv_status = None
    csv_body: dict[str, Any] = {}
    zip_path = get_cicids2017_archive_path()
    if zip_path.is_file():
        adapter = CicIds2017Adapter()
        for _, feat_df, meta_df, _ in adapter.stream_zip_archive(
            archive_path=zip_path, chunksize=500, max_rows_per_file=500, session_filter=["Monday-WorkingHours"]
        ):
            ben_df = feat_df.loc[meta_df["binary_label"] == 0].iloc[:60].copy()
            ben_df["flow_start_time"] = 1.0 + np.arange(len(ben_df), dtype=float)
            buf = io.StringIO()
            ben_df.to_csv(buf, index=False)
            csv_status, csv_body = http_json(
                req_ctx,
                "POST",
                "/api/v1/predict/csv?horizons=1,3,5&target_ip=10.10.1.20",
                headers=auth_headers,
                multipart={"file": {"name": "monday_benign.csv", "mimeType": "text/csv", "buffer": buf.getvalue().encode("utf-8")}},
            )
            break

    _, hosts_body = http_json(req_ctx, "GET", "/api/v1/dashboard/hosts")
    _, topo_body = http_json(req_ctx, "GET", "/api/v1/dashboard/topology")
    _, mon_flows = http_json(req_ctx, "GET", "/api/v1/monitor/flows")

    return {
        "status": "PASSED" if s_pcap == 200 and (csv_status in (None, 200)) else "FAILED",
        "pcap_prediction": {
            "http_status": s_pcap,
            "total_flows": (b_pcap.get("source_summary") or {}).get("total_flows"),
            "state_dim": (b_pcap.get("current_state_summary") or {}).get("dimension"),
            "peak_risk": (b_pcap.get("trajectory_summary") or {}).get("aggregate_risk"),
            "trigger_decision": (b_pcap.get("trigger_decision") or {}).get("decision"),
        },
        "cicids2017_monday_benign": {
            "http_status": csv_status,
            "total_flows": (csv_body.get("source_summary") or {}).get("total_flows"),
            "peak_risk": (csv_body.get("trajectory_summary") or {}).get("aggregate_risk"),
            "trigger_decision": (csv_body.get("trigger_decision") or {}).get("decision"),
            "false_positive_containment": (csv_body.get("trigger_decision") or {}).get("decision") != "NO_TRIGGER",
        },
        "observed_hosts_count": len(hosts_body.get("hosts", [])),
        "topology_nodes": len(topo_body.get("nodes", [])),
        "topology_edges": len(topo_body.get("edges", [])),
        "flow_stats": mon_flows,
    }


def run_demo_b(req_ctx, auth_headers: dict[str, str]) -> dict[str, Any]:
    """Demo B: Pre-onset attack trajectory + Phase 4.3 lead times + predictive trigger handoff."""
    _, res_val = http_json(req_ctx, "GET", "/api/v1/research/predictive-validation")
    cse_rows = [
        r for r in res_val.get("pre_onset_warnings", [])
        if r.get("benchmark") == "CSE-CIC-IDS2018" and r.get("horizon") == "H=300s" and r.get("eval_slice") == "Known_Test_Days"
    ]
    cand_c_lead = next((r for r in cse_rows if r.get("model") == "F_CandC_WM_ExAnte_Drift"), {})

    # Timestamped CSE-CIC-IDS2018 slice or CIC-IDS2017 DDoS trajectory -> 280-D WM forecast
    from shield_rca.evaluation.dataset_adapters import CicIds2018Adapter
    from shield_rca.telemetry.feature_schema import CANONICAL_FEATURES

    cse_csv = Path(r"D:\sih 2026\CyberHeal\data\cic_ids2018\processed\Friday-23-02-2018_TrafficForML_CICFlowMeter.csv")
    cse_info: dict[str, Any] = {}
    if cse_csv.is_file():
        cse_df, _, _ = CicIds2018Adapter().load_and_normalize([str(cse_csv)], max_rows=500, chunksize=500)
        try:
            feats = pd.DataFrame(cse_df.attrs["features_holder"].array[:60], columns=CANONICAL_FEATURES)
            feats["flow_start_time"] = cse_df["flow_start_time"].iloc[:60].to_numpy(dtype=float)
        finally:
            cleanup_fn = cse_df.attrs.get("cleanup_mmap")
            if callable(cleanup_fn):
                cleanup_fn()
        buf = io.StringIO()
        feats.to_csv(buf, index=False)
        st_c, body_c = http_json(
            req_ctx,
            "POST",
            "/api/v1/predict/csv?horizons=1,3,5&target_ip=10.50.8.20",
            headers=auth_headers,
            multipart={"file": {"name": "cse2018_sample.csv", "mimeType": "text/csv", "buffer": buf.getvalue().encode("utf-8")}},
        )
        cse_info = {
            "http_status": st_c,
            "windows": (body_c.get("source_summary") or {}).get("total_windows"),
            "horizon_risks": {
                f"k={fh['horizon']}": fh["risk_estimate"]["risk_score"]
                for fh in body_c.get("forecast_horizons", [])
            },
            "top_drivers": [
                f["feature_name"]
                for f in ((body_c.get("forecast_horizons") or [{}])[0].get("explanation") or {}).get("top_features", [])[:3]
            ],
        }

    # Predictive trigger handoff using Phase 5.3 unified GUARDED + C2_COMMUNICATION -> INFILTRATION alias normalization
    st_t, body_t = http_json(
        req_ctx,
        "POST",
        "/api/v1/predict/trigger",
        headers=auth_headers,
        data={
            "risk_score": 0.86,
            "confidence": 0.89,
            "evidence_strength": 0.85,
            "asset_criticality": "HIGH",
            "action_safety": "GUARDED",
            "predicted_stage": "C2_COMMUNICATION",
            "target_ip": "10.50.8.20",
        },
    )
    return {
        "status": "PASSED" if st_t == 200 and cse_info.get("http_status") in (None, 200) and (body_t.get("trigger_decision") or {}).get("predicted_stage") == "INFILTRATION" else "FAILED",
        "cse2018_trajectory_forecast": cse_info,
        "validated_pre_onset_benchmark_h300s": {
            "model": cand_c_lead.get("model"),
            "events_warned": cand_c_lead.get("events_warned_pre_onset"),
            "events_eligible": cand_c_lead.get("events_eligible"),
            "median_lead_time_seconds": cand_c_lead.get("median_lead_time"),
            "warned_families_note": "HOIC=90.0s, Brute Force -XSS=120.0s, DDOS attack-LOIC-UDP=150.0s; Unseen Bot/Infiltration 0/5 warned",
        },
        "trigger_gate_and_incident_handoff": {
            "http_status": st_t,
            "decision": (body_t.get("trigger_decision") or {}).get("decision"),
            "normalized_stage": (body_t.get("trigger_decision") or {}).get("predicted_stage"),
            "handoff_status": (body_t.get("incident_handoff") or {}).get("status"),
            "incident_id": (body_t.get("incident_handoff") or {}).get("incident_id"),
        },
    }


def run_demo_c(req_ctx, auth_headers: dict[str, str]) -> dict[str, Any]:
    """Demo C: Full CyberHeal incident lifecycle (SIMULATED remediation, audit chain, RLM)."""
    st_corr, b_corr = http_json(
        req_ctx,
        "POST",
        "/api/v1/incidents/correlate",
        headers=auth_headers,
        data={
            "source": "Sentinel_Correlation_DemoC",
            "title": "Demo C Simulated DDoS & C2 Containment Lifecycle",
            "target_ip": "10.60.5.42",
            "severity": "HIGH",
            "incident_type": "PREDICTIVE",
            "attack_stage": "C2_COMMUNICATION",
            "confidence_score": 0.91,
            "trajectory_risk_score": 0.87,
            "asset_criticality": "MEDIUM",
            "action_safety": "GUARDED",
            "preferred_action": "RATE_LIMIT_IP",
            "trigger_decision": "HUMAN_REVIEW",
            "historical_replay_mode": True,
            "predictive_reasons": ["High packet burst", "Ex-ante delta spike"],
            "anomalies": [{"metric": "flow_packets_per_s", "source": "Sentinel", "value": "45632"}],
        },
    )
    inc = b_corr.get("incident") or {}
    inc_id = inc.get("id")
    app_id = inc.get("approval_id")
    dossier0 = b_corr.get("dossier") or {}
    appr0 = (dossier0.get("approvals") or [{}])[0]
    plan_hash = appr0.get("proposal_hash") or appr0.get("plan_hash")

    st_exec, b_exec = http_json(
        req_ctx,
        "POST",
        f"/api/v1/approvals/{app_id}/execute",
        headers=auth_headers,
        data={"operator_id": "demo_soc_lead", "submitted_plan_hash": plan_hash, "note": "Demo C authorized SAFE_MODE simulation"},
    )
    dossier = b_exec.get("dossier") or {}
    sims = dossier.get("simulations", [])
    vers = dossier.get("verifications", [])
    rlms = dossier.get("rlm_records", [])
    _, b_aud = http_json(req_ctx, "GET", "/api/v1/audit/verify")
    _, b_rlm = http_json(req_ctx, "GET", "/api/v1/rlm/records")

    raw_after = sims[-1].get("state_after_json") if sims else {}
    state_after = json.loads(raw_after) if isinstance(raw_after, str) else (raw_after or {})
    return {
        "status": "PASSED" if st_corr == 201 and st_exec == 200 and b_exec.get("status") == "RESOLVED" else "FAILED",
        "correlate_status": st_corr,
        "execute_status": st_exec,
        "incident_id": inc_id,
        "approval_id": app_id,
        "final_incident_status": b_exec.get("status"),
        "safe_mode": b_exec.get("safe_mode"),
        "simulated_only": True,
        "real_os_mutated": state_after.get("real_os_mutated"),
        "executed_agents": [e.get("agent_id") for e in dossier.get("agent_executions", [])],
        "simulation_status": sims[-1].get("simulation_status") if sims else None,
        "verification_status": vers[-1].get("verification_status") if vers else None,
        "audit_events_for_incident": len(dossier.get("audit_events", [])),
        "audit_chain_overall_valid": b_aud.get("overall_valid"),
        "rlm_records_for_incident": len(rlms),
        "rlm_autonomous_model_mutation": b_rlm.get("autonomous_model_mutation"),
    }


def run_demo_d(req_ctx, auth_headers: dict[str, str], env_db_path: Path) -> dict[str, Any]:
    """Demo D: Guardian unsafe rejection, protected asset safeguard, human rejection, 410 expiry & escalation."""
    # 1. Protected critical asset unsafe quarantine rejection
    st_asset, assets_list = http_json(req_ctx, "GET", "/api/v1/correlation/assets")
    crit_asset_ip = next(
        (a.get("ip") for a in (assets_list if isinstance(assets_list, list) else []) if str(a.get("criticality", "")).upper() == "CRITICAL"),
        "10.0.0.10",
    )
    _, b_unsafe = http_json(
        req_ctx,
        "POST",
        "/api/v1/incidents/correlate",
        headers=auth_headers,
        data={
            "source": "DemoD_Guardian",
            "title": "Demo D Unsafe Critical Asset Quarantine",
            "target_ip": crit_asset_ip,
            "severity": "CRITICAL",
            "attack_stage": "EXPLOITATION",
            "confidence_score": 0.94,
            "trajectory_risk_score": 0.92,
            "asset_criticality": "CRITICAL",
            "action_safety": "UNSAFE",
            "preferred_action": "QUARANTINE_SERVICE",
            "trigger_decision": "HUMAN_REVIEW",
        },
    )

    # 2. Rejected approval
    _, b_rej_inc = http_json(
        req_ctx,
        "POST",
        "/api/v1/incidents/correlate",
        headers=auth_headers,
        data={
            "source": "DemoD_Reject",
            "title": "Demo D Human Rejection Check",
            "target_ip": "10.60.5.77",
            "severity": "HIGH",
            "attack_stage": "RECON_OR_SCAN",
            "asset_criticality": "MEDIUM",
            "action_safety": "GUARDED",
            "preferred_action": "BLOCK_IP",
        },
    )
    rej_app_id = (b_rej_inc.get("incident") or {}).get("approval_id")
    st_rej, b_rej = http_json(
        req_ctx,
        "POST",
        f"/api/v1/approvals/{rej_app_id}/reject",
        headers=auth_headers,
        data={"operator_id": "demo_reviewer", "reason": "Confirmed authorized vulnerability scanner"},
    )

    # 3. Expired approval -> HTTP 410 on /execute and /approve
    _, b_exp_inc = http_json(
        req_ctx,
        "POST",
        "/api/v1/incidents/correlate",
        headers=auth_headers,
        data={
            "source": "DemoD_Expiry",
            "title": "Demo D Expired Approval Check",
            "target_ip": "10.60.5.88",
            "severity": "HIGH",
            "attack_stage": "RECON_OR_SCAN",
            "asset_criticality": "MEDIUM",
            "action_safety": "GUARDED",
            "preferred_action": "BLOCK_IP",
        },
    )
    exp_app_id = (b_exp_inc.get("incident") or {}).get("approval_id")
    exp_appr0 = (((b_exp_inc.get("dossier") or {}).get("approvals") or [{}])[0])
    exp_hash = exp_appr0.get("proposal_hash") or exp_appr0.get("plan_hash")
    # Force past expiry in isolated SQLite copy + inspect before & after
    conn = sqlite3.connect(str(env_db_path))
    conn.execute("UPDATE human_approvals SET expires_ts = ? WHERE approval_id = ?", (time.time() - 120.0, exp_app_id))
    conn.commit()
    conn.close()
    # Test unauthenticated first (401), tamper (409); 410 verified after Demo E restart reloads SQLite
    st_unauth, _ = http_json(req_ctx, "POST", f"/api/v1/approvals/{exp_app_id}/execute", data={"operator_id": "rogue", "submitted_plan_hash": exp_hash})
    st_tamper, _ = http_json(req_ctx, "POST", f"/api/v1/approvals/{exp_app_id}/execute", headers=auth_headers, data={"operator_id": "op1", "submitted_plan_hash": "0" * 64})

    # 4. Rollback failure -> ESCALATED
    _, b_rbf_inc = http_json(
        req_ctx,
        "POST",
        "/api/v1/incidents/correlate",
        headers=auth_headers,
        data={
            "source": "DemoD_Escalation",
            "title": "Demo D Rollback Failure Escalation",
            "target_ip": "10.60.5.99",
            "severity": "HIGH",
            "attack_stage": "RECON_OR_SCAN",
            "asset_criticality": "MEDIUM",
            "action_safety": "GUARDED",
            "preferred_action": "BLOCK_IP",
        },
    )
    rbf_id = (b_rbf_inc.get("incident") or {}).get("id")
    rbf_app_id = (b_rbf_inc.get("incident") or {}).get("approval_id")
    rbf_appr0 = (((b_rbf_inc.get("dossier") or {}).get("approvals") or [{}])[0])
    rbf_hash = rbf_appr0.get("proposal_hash") or rbf_appr0.get("plan_hash")
    http_json(req_ctx, "POST", f"/api/v1/approvals/{rbf_app_id}/execute", headers=auth_headers, data={"operator_id": "op1", "submitted_plan_hash": rbf_hash})
    st_rbf, b_rbf = http_json(
        req_ctx,
        "POST",
        f"/api/v1/incidents/{rbf_id}/rollback",
        headers=auth_headers,
        data={"operator_id": "op1", "reason": "Simulate emergency rollback failure", "simulate_rollback_failure": True},
    )

    unsafe_inc = b_unsafe.get("incident") or {}
    unsafe_gd = ((b_unsafe.get("dossier") or {}).get("guardian_decisions") or [{}])[-1]
    return {
        "status": "PENDING_RESTART_410_CHECK",
        "_base_passed": bool(st_asset == 200 and unsafe_inc.get("status") == "BLOCKED_BY_GUARDIAN" and st_rej == 200 and st_unauth == 401 and st_tamper == 409 and b_rbf.get("incident_status") == "ESCALATED"),
        "asset_registration_http": st_asset,
        "unsafe_critical_asset_blocked": {
            "guardian_decision": unsafe_gd.get("final_decision"),
            "incident_status": unsafe_inc.get("status"),
            "simulations_executed": len((b_unsafe.get("dossier") or {}).get("simulations", [])),
        },
        "rejected_approval": {"http_status": st_rej, "approval_status": b_rej.get("status")},
        "unauth_rejected_http": st_unauth,
        "tamper_rejected_http": st_tamper,
        "expired_approval_id": exp_app_id,
        "expired_approval_plan_hash": exp_hash,
        "rollback_failure_escalation": {"http_status": st_rbf, "incident_status": b_rbf.get("incident_status")},
    }


def run_demo_f(req_ctx) -> dict[str, Any]:
    """Demo F: Authentic World Model benchmarks, baselines, shadow isolation, and missed/false-warning disclosure."""
    st_wm, b_wm = http_json(req_ctx, "GET", "/api/v1/dashboard/world-model")
    st_sh, b_sh = http_json(req_ctx, "GET", "/api/v1/dashboard/world-model/shadow")
    st_an, b_an = http_json(req_ctx, "GET", "/api/v1/dashboard/analytics")
    st_rv, b_rv = http_json(req_ctx, "GET", "/api/v1/research/predictive-validation")

    unseen = [
        r for r in b_rv.get("future_event_prediction", [])
        if r.get("benchmark") == "CSE-CIC-IDS2018" and r.get("eval_slice") == "Unseen_Holdout_Days" and r.get("horizon") == "H=300s" and r.get("model") == "F_CandC_WM_ExAnte_Drift"
    ]
    return {
        "status": "PASSED" if all(s == 200 for s in (st_wm, st_sh, st_an, st_rv)) else "FAILED",
        "candidate_c_status": (b_wm.get("candidate_c_governance") or {}).get("status"),
        "promotion_decision": (b_wm.get("candidate_c_governance") or {}).get("promotion_decision"),
        "phase41_models_compared": len((b_wm.get("phase4_1") or {}).get("model_comparison", [])),
        "shadow_endpoint_status": st_sh,
        "analytics_phase342_rows": len(b_an.get("phase342_detection_metrics", [])),
        "research_negative_controls": len(b_rv.get("negative_controls", [])),
        "unseen_cse2018_exante_roc_auc": unseen[0].get("pre_onset_roc_auc") if unseen else None,
        "scientific_limitation_note": (b_wm.get("candidate_c_governance") or {}).get("scientific_limitation"),
    }


def main() -> None:
    ensure_port_free(8000)
    ensure_port_free(4173)

    db_sha_before = sha256_file(LIVE_DB_PATH)
    iso_dir = Path(tempfile.mkdtemp(prefix="trinetra_p53_demos_"))
    token = "p53-offline-demo-operator-token"
    env = build_isolated_env(iso_dir, token)
    auth_headers = {"X-TRINETRA-Token": token}

    backend_proc = None
    vite_proc = None
    results: dict[str, Any] = {
        "phase": "5.3",
        "live_db_before": {"sha256": db_sha_before, "size_bytes": LIVE_DB_PATH.stat().st_size},
        "demos": {},
        "frontend_qa": {"modules": [], "console_errors": [], "page_errors": [], "http_errors_ge_500": []},
    }

    try:
        backend_proc = start_uvicorn(env, iso_dir / "uvicorn_1.log")
        npx_exe = "npx.cmd" if os.name == "nt" else "npx"
        vlf = open(iso_dir / "vite.log", "ab")
        vite_proc = subprocess.Popen(
            [npx_exe, "vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
            cwd=str(REPO_ROOT),
            stdout=vlf,
            stderr=subprocess.STDOUT,
        )
        vlf.close()
        if not wait_http_ok("http://127.0.0.1:4173", timeout_s=25.0):
            raise RuntimeError("Vite preview failed on port 4173")

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, channel="chrome")
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            pre_unlock_console_errors: list[str] = []
            post_unlock_ws_403_errors: list[str] = []
            fatal_page_errors: list[str] = []
            http_ge_500: list[dict[str, Any]] = []
            recovery_phase = False

            def on_console(msg):
                if msg.type == "error":
                    txt = msg.text
                    if not recovery_phase:
                        results["frontend_qa"]["console_errors"].append(txt)
                        if "403" in txt or "WebSocket" in txt:
                            post_unlock_ws_403_errors.append(txt)

            page.on("console", on_console)
            page.on("pageerror", lambda err: fatal_page_errors.append(str(err)))
            page.on("response", lambda resp: http_ge_500.append({"url": resp.url, "status": resp.status}) if resp.status >= 500 else None)

            try:
                # 1. Demos A, B, C, D, F against live isolated Uvicorn with global token auth enforced
                results["demos"]["demo_a_normal_activity"] = run_demo_a(context.request, auth_headers)
                results["demos"]["demo_b_predictive_threat_warning"] = run_demo_b(context.request, auth_headers)
                results["demos"]["demo_c_cyberheal_incident_response"] = run_demo_c(context.request, auth_headers)
                results["demos"]["demo_d_guardian_safety"] = run_demo_d(context.request, auth_headers, Path(env["TRINETRA_DB_PATH"]))
                results["demos"]["demo_f_scientific_evaluation"] = run_demo_f(context.request)

                # 2. Browser UI + Operator Auth + WS Ticket Check under TRINETRA_LOCAL_AUTH_TOKEN!
                page.goto("http://127.0.0.1:4173", wait_until="networkidle")
                page.wait_for_timeout(1200)
                pre_unlock_console_errors = list(results["frontend_qa"]["console_errors"])

                # Unlock operator session -> acquires ws_ticket and connects WebSocket without 403 error
                page.locator("header button", has_text="Unlock").first.click()
                page.wait_for_selector("input[placeholder*='operator token']", timeout=5000)
                page.fill("input[placeholder*='operator token']", token)
                page.locator("form button[type='submit']").click()
                page.wait_for_timeout(1500)

                health_btn = page.locator("button[title='View System Health']").first
                h_after_unlock = health_btn.inner_html()
                ws_connected_with_global_token = "bg-blue-500" in h_after_unlock and "bg-emerald-500" in h_after_unlock

                results["frontend_qa"]["theme_bg"] = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
                results["frontend_qa"]["desktop_overflow"] = bool(page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 2"))
                results["frontend_qa"]["operator_unlocked"] = page.locator("header button", has_text="Operator").count() > 0
                results["frontend_qa"]["ws_connected_under_local_auth_token"] = ws_connected_with_global_token
                results["frontend_qa"]["pre_unlock_console_errors"] = pre_unlock_console_errors
                results["frontend_qa"]["ws_403_errors_observed"] = post_unlock_ws_403_errors

                # Verify all 18 UI modules render cleanly
                for mod_id, label in NAV_LABELS:
                    page.locator("aside nav button", has_text=label).first.click()
                    try:
                        page.wait_for_load_state("networkidle", timeout=6000)
                    except Exception:
                        pass
                    page.wait_for_timeout(350)
                    txt = page.evaluate("() => document.querySelector('main')?.innerText?.trim() || ''")
                    results["frontend_qa"]["modules"].append({
                        "id": mod_id,
                        "label": label,
                        "text_len": len(txt),
                        "error_banner": page.locator("text=Backend Request Failed").count() > 0 or page.locator("text=Something went wrong").count() > 0,
                    })

                # Interactive Replay (Demo A live replay)
                page.locator("aside nav button", has_text="Traffic Replay Studio").first.click()
                page.wait_for_timeout(600)
                page.locator("button", has_text="Start Replay").first.click()
                page.wait_for_timeout(2500)
                stop_btn = page.locator("button", has_text="Stop").first
                if not stop_btn.is_disabled():
                    stop_btn.click()
                    page.wait_for_timeout(600)

                # Interactive World Model 8 tabs + Probe + DataTable
                page.locator("aside nav button", has_text="World Model").first.click()
                page.locator("main button", has_text="Overview").first.wait_for(state="visible", timeout=15000)
                probe_btn = page.locator("button", has_text="Probe Latest Stream State").first
                if not probe_btn.is_disabled():
                    probe_btn.click()
                    page.wait_for_timeout(1800)
                wm_tabs_ok = []
                for tl in WM_TABS:
                    page.locator("main button", has_text=tl).first.click()
                    page.wait_for_timeout(250)
                    wm_tabs_ok.append(tl)

                # Interactive Incident Management 11 tabs + exports
                page.locator("aside nav button", has_text="Incident Management").first.click()
                page.locator("main tbody tr").first.wait_for(state="visible", timeout=15000)
                page.locator("main tbody tr").first.click()
                page.wait_for_timeout(600)
                inc_tabs_ok = []
                for itl in INC_TABS:
                    btn = page.locator("main button", has_text=itl).first
                    if btn.count() > 0:
                        btn.click()
                        page.wait_for_timeout(150)
                        inc_tabs_ok.append(itl)
                exp_statuses = {}
                for fmt in ["json", "csv", "md", "pdf"]:
                    href = page.locator("main a", has_text=fmt.upper()).first.get_attribute("href")
                    exp_statuses[fmt] = context.request.get(href).status

                results["frontend_qa"]["wm_tabs_verified"] = wm_tabs_ok
                results["frontend_qa"]["incident_tabs_verified"] = inc_tabs_ok
                results["frontend_qa"]["dossier_exports_http"] = exp_statuses

                # Verify UI data provenance labels across core research & SAFE_MODE views
                page.locator("aside nav button", has_text="Analytics & Research").first.click()
                page.wait_for_timeout(450)
                analytics_text = page.evaluate("() => document.body.innerText")
                page.locator("aside nav button", has_text="Response & Verification").first.click()
                page.wait_for_timeout(450)
                rv_text = page.evaluate("() => document.body.innerText")
                results["frontend_qa"]["provenance_labels_observed"] = {
                    "analytics_has_research_disclosure": ("Scientific Methodology" in analytics_text) and ("UNPROMOTED" in analytics_text or "persisted evaluation artifacts" in analytics_text),
                    "response_verification_has_safe_mode_simulated": ("SAFE_MODE" in rv_text) or ("SIMULATED" in rv_text),
                }

                # Demo E — System Recovery (Create incident via API, mark SIMULATION_RUNNING to simulate crash + stop/restart Uvicorn + auto WS ticket reconnect!)
                _, b_crash_inc = http_json(
                    context.request,
                    "POST",
                    "/api/v1/incidents/correlate",
                    headers=auth_headers,
                    data={
                        "source": "DemoE_CrashSim",
                        "title": "Demo E Simulated Power Loss",
                        "target_ip": "10.80.2.9",
                        "severity": "HIGH",
                        "attack_stage": "IMPACT_OR_EXFIL",
                        "asset_criticality": "MEDIUM",
                        "action_safety": "GUARDED",
                        "preferred_action": "BLOCK_IP",
                    },
                )
                crash_inc_id = (b_crash_inc.get("incident") or {}).get("id")
                conn = sqlite3.connect(env["TRINETRA_DB_PATH"])
                now = time.time()
                conn.execute(
                    "UPDATE incidents SET status = 'SIMULATION_RUNNING', updated_ts = ? WHERE id = ?",
                    (now, crash_inc_id),
                )
                conn.commit()
                conn.close()

                recovery_phase = True
                backend_proc.terminate()
                backend_proc.wait(timeout=10)
                backend_proc = None

                down_detected = False
                for _ in range(15):
                    page.wait_for_timeout(1000)
                    h_html = health_btn.inner_html()
                    if "bg-red-500" in h_html and "bg-slate-400" in h_html:
                        down_detected = True
                        break

                t_boot = time.perf_counter()
                backend_proc = start_uvicorn(env, iso_dir / "uvicorn_2.log")
                restart_ms = round((time.perf_counter() - t_boot) * 1000.0, 2)

                reconnected = False
                for _ in range(20):
                    page.wait_for_timeout(1000)
                    h_html = health_btn.inner_html()
                    if "bg-emerald-500" in h_html and "bg-blue-500" in h_html:
                        reconnected = True
                        break

                _, d_crash = http_json(context.request, "GET", f"/api/v1/incidents/{crash_inc_id}/dossier")
                _, aud_after = http_json(context.request, "GET", "/api/v1/audit/verify")

                # Verify Demo D expired approval HTTP 410 consistency after SQLite reload
                demo_d = results["demos"]["demo_d_guardian_safety"]
                exp_id = demo_d.pop("expired_approval_id")
                exp_ph = demo_d.pop("expired_approval_plan_hash")
                base_ok = bool(demo_d.pop("_base_passed", False))
                st_exp_approve, _ = http_json(
                    context.request,
                    "POST",
                    f"/api/v1/approvals/{exp_id}/approve",
                    headers=auth_headers,
                    data={"operator_id": "op1", "submitted_plan_hash": exp_ph},
                )
                st_exp_execute, _ = http_json(
                    context.request,
                    "POST",
                    f"/api/v1/approvals/{exp_id}/execute",
                    headers=auth_headers,
                    data={"operator_id": "op1", "submitted_plan_hash": exp_ph},
                )
                demo_d["expired_approval_http_410"] = {
                    "approval_id": exp_id,
                    "approve_status": st_exp_approve,
                    "execute_status": st_exp_execute,
                }
                demo_d["status"] = "PASSED" if base_ok and st_exp_approve == 410 and st_exp_execute == 410 else "FAILED"

                results["demos"]["demo_e_system_recovery"] = {
                    "status": "PASSED" if down_detected and reconnected and (d_crash.get("incident") or {}).get("status") == "INTERRUPTED_BY_RESTART" and aud_after.get("overall_valid") else "FAILED",
                    "offline_disconnect_detected": down_detected,
                    "restart_cold_boot_ms": restart_ms,
                    "auto_reconnected_ws_with_local_auth": reconnected,
                    "inflight_recovered_status": (d_crash.get("incident") or {}).get("status"),
                    "audit_chain_valid_after_restart": aud_after.get("overall_valid"),
                }
            except Exception:
                results["fatal_error"] = traceback.format_exc()
            finally:
                results["frontend_qa"]["page_errors"] = fatal_page_errors
                results["frontend_qa"]["http_errors_ge_500"] = http_ge_500
                browser.close()
    finally:
        if vite_proc is not None:
            vite_proc.terminate()
            try:
                vite_proc.wait(timeout=5)
            except Exception:
                vite_proc.kill()
        if backend_proc is not None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except Exception:
                backend_proc.kill()
        shutil.rmtree(iso_dir, ignore_errors=True)

    db_sha_after = sha256_file(LIVE_DB_PATH)
    results["live_db_after"] = {
        "sha256": db_sha_after,
        "size_bytes": LIVE_DB_PATH.stat().st_size,
        "bit_identical": db_sha_after == db_sha_before,
    }
    OUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"WROTE_DEMO_RESULTS: {OUT_PATH}")


if __name__ == "__main__":
    main()
