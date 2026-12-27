"""Phase 6.7.2 End-to-End Disposable Laboratory Runner, Benchmark & Playwright Auditor.

Runs all 10 Scenarios (A-J) inside an isolated temporary SQLite DB and disposable
`127.0.0.1` loopback HTTP laboratory, measures empirical stage latencies & RAM,
generates charts, runs authenticated Playwright checks + screenshots across all
18 React modules, and cleans up all temporary servers cleanly.
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import psutil

REPO = Path(__file__).resolve().parents[1]
ISO_ROOT = Path(r"D:\TRINETRA\tmp\phase6_7_2_iso_run")
if ISO_ROOT.exists():
    shutil.rmtree(ISO_ROOT, ignore_errors=True)
ISO_ROOT.mkdir(parents=True, exist_ok=True)

ISO_DB = ISO_ROOT / "cyberheal.db"
ISO_JSON = ISO_ROOT / "incident_store.json"
ISO_SHADOW_DB = ISO_ROOT / "shadow.db"
ISO_RLM = ISO_ROOT / "learning_records.jsonl"
ISO_TOKEN_FILE = ISO_ROOT / "operator_token.txt"

shutil.copy2(REPO / "artifacts" / "incidents" / "cyberheal.db", ISO_DB)
os.environ["TRINETRA_DB_PATH"] = str(ISO_DB)
os.environ["TRINETRA_INCIDENT_STORE_JSON"] = str(ISO_JSON)
os.environ["TRINETRA_SHADOW_DB_PATH"] = str(ISO_SHADOW_DB)
os.environ["TRINETRA_RLM_PATH"] = str(ISO_RLM)
os.environ["TRINETRA_OPERATOR_TOKEN_PATH"] = str(ISO_TOKEN_FILE)
os.environ["SAFE_MODE"] = "true"
os.environ["CYBERHEAL_SAFE_MODE"] = "true"

sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "configs"))

from api.security import get_or_create_local_operator_token
from shield_rca.agent_orchestrator import CommanderAgent
from shield_rca.cyberheal.lab_environment import (
    DisposableCyberLab,
    audit_host_isolation_capabilities,
    lab_registry,
)
from shield_rca.cyberheal.lab_executor import LabExecutionRequest, lab_executor_adapter
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentApprovalStore,
    IncidentStatus,
    incident_approval_store,
)
from shield_rca.langgraph_core import AgentState, BaseAgent


async def run_lab_scenarios() -> dict:
    proc = psutil.Process()
    cmd = CommanderAgent()
    lab = DisposableCyberLab(lab_env_id="LAB-E2E-672", base_dir=ISO_ROOT)
    lab.start()
    lab_registry.register(lab)

    scenarios: list[dict] = []
    benchmark_rows: list[dict] = []
    rollback_records: list[dict] = []

    def _record(sid: str, name: str, cat: str, state: AgentState | None, passed: bool, duration_ms: float, notes: str, extra: dict | None = None) -> None:
        item = {
            "scenario_id": sid,
            "name": name,
            "category": cat,
            "passed": passed,
            "execution_mode": getattr(state, "execution_mode", "ISOLATED_LAB") if state else "ISOLATED_LAB",
            "incident_status": state.status if state else "N/A",
            "guardian_decision": (state.guardian_decision_record or {}).get("final_decision", "N/A") if state else "N/A",
            "approval_status": state.approval_status if state else "N/A",
            "verification_status": (state.verification_report or {}).get("status", "NONE") if state else "NONE",
            "duration_ms": round(duration_ms, 2),
            "notes": notes,
        }
        if extra:
            item.update(extra)
        scenarios.append(item)
        inc_id = state.incident_id if state else f"LAB-{sid}"
        exec_rows = incident_approval_store.db.query_all(
            "SELECT agent_id, duration_ms FROM agent_executions WHERE incident_id = ?",
            (inc_id,),
        )
        by_agent = {r["agent_id"]: float(r.get("duration_ms") or 0.0) for r in exec_rows}
        benchmark_rows.append({
            "scenario_id": sid,
            "category": cat,
            "passed": passed,
            "total_ms": round(duration_ms, 2),
            "diagnosis_ms": round(by_agent.get("DiagnosisAgent", 0.0), 2),
            "planner_ms": round(by_agent.get("PlannerAgent", 0.0), 2),
            "guardian_ms": round(by_agent.get("GuardianAgent", 0.0), 2),
            "executor_ms": round(by_agent.get("ExecutorAgent", 0.0), 2),
            "verifier_ms": round(by_agent.get("VerifierAgent", 0.0), 2),
            "rss_mb": round(proc.memory_info().rss / (1024 * 1024), 2),
        })

    try:
        # Scenario A: Normal Activity
        t0 = time.perf_counter()
        pre_a = lab.probe_endpoint(client_id="lab-client-legit", path="/health")
        r_a = await cmd.initiate_response(AgentState(
            incident_id="INC-672-A",
            alert_payload={"ip": "lab-client-legit", "source": "LabNet", "severity": "LOW", "metric": "normal_http"},
            anomalies=[{"id": "A1", "source": "LabNet", "metric": "normal_http", "value": 12.0}],
            attack_stage="NORMAL",
            confidence_score=0.60,
            trajectory_risk_score=0.12,
            asset_criticality="MEDIUM",
            action_safety="SAFE",
            preferred_action="MONITOR_TELEMETRY",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-legit",
            trigger_decision={"decision": "AUTO_TRIGGER"},
        ))
        post_a = lab.probe_endpoint(client_id="lab-client-legit", path="/health")
        _record("A", "Normal Network Activity", "BENIGN", r_a, r_a.status == "RESOLVED" and post_a["status_code"] == 200, (time.perf_counter() - t0) * 1000,
                f"Legit probe before={pre_a['status_code']} after={post_a['status_code']} without disruption")

        # Scenario B: Authorized Client Restriction (+ keep active briefly until J or rollback for clean C/F)
        t0 = time.perf_counter()
        p_b = await cmd.initiate_response(AgentState(
            incident_id="INC-672-B",
            alert_payload={"ip": "lab-client-suspect", "source": "LabIDS", "severity": "HIGH", "metric": "http_flood"},
            anomalies=[{"id": "B1", "source": "LabIDS", "metric": "http_flood", "value": 980.0}],
            attack_stage="DOS",
            confidence_score=0.92,
            trajectory_risk_score=0.90,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-suspect",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        ))
        incident_approval_store.approve(p_b.approval_id, operator_id="lab_lead", submitted_plan_hash=p_b.plan_hash)
        r_b = await cmd.resume_after_approval(p_b.approval_id, "lab_lead", p_b)
        p_suspect_b = lab.probe_endpoint(client_id="lab-client-suspect", path="/health")
        p_legit_b = lab.probe_endpoint(client_id="lab-client-legit", path="/health")
        p_peer_b = lab.probe_endpoint(client_id="lab-client-legit", path="/peer/health")
        exec_id_b = r_b.execution_results[0]["execution_id"]
        _record("B", "Authorized Lab Connection Restriction", "CLIENT_BLOCK", r_b,
                r_b.verification_passed and p_suspect_b["status_code"] == 403 and p_legit_b["status_code"] == 200,
                (time.perf_counter() - t0) * 1000,
                f"Suspect HTTP {p_suspect_b['status_code']}, Legit HTTP {p_legit_b['status_code']}, Peer HTTP {p_peer_b['status_code']}")

        # Rollback B before C/J check recorded cleanly
        t_rb_j = time.perf_counter()
        rb_b = cmd.rollback_execution("INC-672-B", exec_id_b, reason="Complete rollback verification", actor="lab_lead")
        j_ms = (time.perf_counter() - t_rb_j) * 1000
        rollback_records.append(rb_b)

        # Scenario C: Temporary Lab Service Isolation (svc-lab-web=503, svc-lab-auth=200)
        t0 = time.perf_counter()
        p_c = await cmd.initiate_response(AgentState(
            incident_id="INC-672-C",
            alert_payload={"ip": "svc-lab-web", "source": "LabMonitor", "severity": "HIGH", "metric": "service_crash"},
            anomalies=[{"id": "C1", "source": "LabMonitor", "metric": "service_crash", "value": 1.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.90,
            trajectory_risk_score=0.88,
            asset_criticality="MEDIUM",
            action_safety="RESTRICTED",
            preferred_action="QUARANTINE_SERVICE",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="svc-lab-web",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        ))
        incident_approval_store.approve(p_c.approval_id, operator_id="lab_lead", submitted_plan_hash=p_c.plan_hash)
        r_c = await cmd.resume_after_approval(p_c.approval_id, "lab_lead", p_c)
        p_web_c = lab.probe_endpoint(client_id="lab-client-legit", path="/health")
        p_peer_c = lab.probe_endpoint(client_id="lab-client-legit", path="/peer/health")
        rb_c = cmd.rollback_execution("INC-672-C", r_c.execution_results[0]["execution_id"], reason="Restore primary service", actor="lab_lead")
        rollback_records.append(rb_c)
        _record("C", "Temporary Lab Service Isolation", "SERVICE_ISOLATION", r_c,
                r_c.verification_passed and p_web_c["status_code"] == 503 and p_peer_c["status_code"] == 200 and rb_c["post_rollback_probes"]["legit_primary"]["status_code"] == 200,
                (time.perf_counter() - t0) * 1000,
                f"Target svc HTTP {p_web_c['status_code']}, Unrelated peer HTTP {p_peer_c['status_code']}, Restored=200")

        # Scenario D: Guardian Rejection (external target + broad CIDR + shell command)
        t0 = time.perf_counter()
        r_d = await cmd.initiate_response(AgentState(
            incident_id="INC-672-D",
            alert_payload={"ip": "8.8.8.8", "source": "LabIDS", "severity": "HIGH", "metric": "ext_probe"},
            anomalies=[{"id": "D1", "source": "LabIDS", "metric": "ext_probe", "value": 100.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.90,
            trajectory_risk_score=0.85,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="8.8.8.8",
            target_scope="0.0.0.0/8",
            raw_command_override="netsh advfirewall add rule",
        ))
        _record("D", "Guardian Rejection (External/Broad/Shell)", "GUARDIAN_BLOCK", r_d,
                r_d.guardian_approved is False and r_d.status == "BLOCKED_BY_GUARDIAN",
                (time.perf_counter() - t0) * 1000, "Rejected non-lab target, CIDR/8, and netsh injection pre-execution")

        # Scenario E: Human Approval Rejection / Expiration / Revocation
        t0 = time.perf_counter()
        p_e = await cmd.initiate_response(AgentState(
            incident_id="INC-672-E",
            alert_payload={"ip": "lab-client-suspect", "source": "LabIDS", "severity": "HIGH", "metric": "ssh_probe"},
            anomalies=[{"id": "E1", "source": "LabIDS", "metric": "ssh_probe", "value": 120.0}],
            attack_stage="INFILTRATION",
            confidence_score=0.86,
            trajectory_risk_score=0.82,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-suspect",
            trigger_decision={"decision": "HUMAN_REVIEW"},
        ))
        rev = incident_approval_store.revoke(p_e.approval_id, operator_id="lab_lead", reason="Lab false-positive drill")
        blocked_resume = False
        try:
            await cmd.resume_after_approval(p_e.approval_id, "lab_lead", p_e)
        except ValueError:
            blocked_resume = True
        _record("E", "Human Approval Revocation & Refusal", "HUMAN_GATE", p_e,
                rev.status == ApprovalStatus.REVOKED and blocked_resume and lab.probe_endpoint(client_id="lab-client-suspect", path="/health")["status_code"] == 200,
                (time.perf_counter() - t0) * 1000, "Revoked approval blocked resume_after_approval; traffic remained HTTP 200")

        # Scenario F: Failed Independent Verification -> Auto-Rollback
        t0 = time.perf_counter()
        r_f = await cmd.initiate_response(AgentState(
            incident_id="INC-672-F",
            alert_payload={"ip": "lab-client-suspect", "source": "LabIDS", "severity": "HIGH", "metric": "http_flood"},
            anomalies=[{"id": "F1", "source": "LabIDS", "metric": "http_flood", "value": 640.0}],
            attack_stage="DOS",
            confidence_score=0.90,
            trajectory_risk_score=0.85,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-suspect",
            verification_criteria={"expected_suspect_status": 418},
            trigger_decision={"decision": "AUTO_TRIGGER"},
        ))
        p_suspect_after_f = lab.probe_endpoint(client_id="lab-client-suspect", path="/health")
        _record("F", "Failed Independent Verification -> Auto-Rollback", "VERIFICATION_FAIL", r_f,
                (not r_f.verification_passed) and r_f.execution_results[0]["rolled_back"] is True and p_suspect_after_f["status_code"] == 200,
                (time.perf_counter() - t0) * 1000, f"Mismatch triggered auto-rollback; suspect restored to HTTP {p_suspect_after_f['status_code']}")

        # Scenario G: Duplicate Execution Idempotency Check
        t0 = time.perf_counter()
        dup_rec = lab_executor_adapter.execute_lab_action(
            LabExecutionRequest(
                lab_env_id=lab.lab_env_id,
                authorized_target_id="lab-client-suspect",
                incident_id="INC-672-B",
                proposal_id="P-DUP",
                action_type="LAB_BLOCK_CLIENT",
                plan_hash=p_b.plan_hash,
                guardian_decision={"approved_for_pipeline": True, "final_decision": "ALLOW_SIMULATION", "approval_required": False},
                approval_record=None,
                expires_at=time.time() + 60.0,
                verification_criteria={},
                rollback_instructions={},
                idempotency_key=r_b.execution_results[0].get("idempotency_key") or f"INC-672-B:{(p_b.response_proposal or {}).get('proposal_id')}:BLOCK_IP:lab-client-suspect:r0:0",
            ),
            db=incident_approval_store.db,
        )
        _record("G", "Duplicate Execution Prevention", "IDEMPOTENCY", None,
                dup_rec.lab_status == "REJECTED_PREFLIGHT", (time.perf_counter() - t0) * 1000,
                f"Duplicate submission rejected preflight ({dup_rec.error_info})")

        # Scenario H: Restart Recovery & Interrupted Incident Fencing
        t0 = time.perf_counter()
        incident_approval_store.create_incident(
            incident_id="INC-672-H",
            title="In-Flight Lab Execution Interrupted",
            severity="HIGH",
            incident_type="REACTIVE",
            target_ip="127.0.0.25",
            risk_score=0.80,
            predicted_stage="DOS",
            status=IncidentStatus.SIMULATION_RUNNING,
        )
        reloaded = IncidentApprovalStore(persistence_file=ISO_JSON, db_path=ISO_DB)
        rec_h = reloaded.get_incident("INC-672-H")
        _record("H", "Restart Recovery & State Fencing", "RESTART_RECOVERY", None,
                rec_h is not None and rec_h.status == IncidentStatus.INTERRUPTED_BY_RESTART,
                (time.perf_counter() - t0) * 1000, "Reloaded store recovered in-flight status cleanly to INTERRUPTED_BY_RESTART",
                extra={"incident_status": rec_h.status.value if rec_h else "MISSING"})

        # Scenario I: Experimental Model Abstention / OOD Gating
        t0 = time.perf_counter()
        r_i = await cmd.initiate_response(AgentState(
            incident_id="INC-672-I",
            alert_payload={"ip": "lab-client-suspect", "source": "ShadowE2", "severity": "HIGH", "metric": "ood_forecast"},
            anomalies=[{"id": "I1", "source": "ShadowE2", "metric": "ood_forecast", "value": 0.91}],
            attack_stage="BOTNET",
            confidence_score=0.91,
            trajectory_risk_score=0.91,
            asset_criticality="MEDIUM",
            action_safety="GUARDED",
            preferred_action="BLOCK_IP",
            execution_mode="ISOLATED_LAB",
            lab_env_id=lab.lab_env_id,
            authorized_target_id="lab-client-suspect",
            is_experimental_model=True,
            abstention_status=True,
            ood_detected=True,
            domain_compatibility="OOD_DOMAIN_SHIFT",
        ))
        _record("I", "Experimental Model Abstention / OOD Gate", "MODEL_ISOLATION", r_i,
                r_i.guardian_approved is False and r_i.status == "BLOCKED_BY_GUARDIAN",
                (time.perf_counter() - t0) * 1000, "Unpromoted OOD abstained signal blocked from lab & prod actions")

        # Scenario J record (verified rollback from B + baseline snapshot restored)
        baseline_ok = (
            rb_b.get("rolled_back") is True
            and rb_b.get("post_rollback_probes", {}).get("suspect_primary", {}).get("status_code") == 200
            and lab.capture_policy_snapshot().get("blocked_clients") == {}
        )
        _record("J", "Complete Laboratory Rollback Verification", "ROLLBACK", None, baseline_ok, j_ms,
                "Lab gateway & probe connectivity restored identically to pre-intervention HTTP 200 baseline",
                extra={"incident_status": "ROLLED_BACK_LAB_ISOLATED"})

        audit_chain = incident_approval_store.db.verify_audit_chain()
        rlm_rows = incident_approval_store.db.query_all("SELECT * FROM reflective_learning_records")
        return {
            "phase": "6.7.2_isolated_lab_scenarios",
            "safe_mode_host": True,
            "host_isolation_audit": audit_host_isolation_capabilities(),
            "passed_count": sum(1 for s in scenarios if s["passed"]),
            "total_scenarios": len(scenarios),
            "scenarios": scenarios,
            "benchmark_rows": benchmark_rows,
            "rollback_records": rollback_records,
            "audit_chain": audit_chain,
            "rlm_records_count": len(rlm_rows),
            "peak_rss_mb": round(proc.memory_info().rss / (1024 * 1024), 2),
        }
    finally:
        lab_registry.unregister(lab.lab_env_id)
        lab.teardown()


def generate_charts(summary: dict) -> None:
    chart_dir = REPO / "artifacts" / "phase6_7_2_charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    rows = summary["scenarios"]

    labels = [f"{r['scenario_id']}: {r['category']}" for r in rows]
    durs = [float(r["duration_ms"]) for r in rows]
    colors = ["#059669" if r["passed"] else "#dc2626" for r in rows]

    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    bars = ax.barh(labels[::-1], durs[::-1], color=colors[::-1])
    ax.set_xlabel("Scenario Duration (ms)")
    ax.set_title("Phase 6.7.2 Isolated Laboratory Validation Scenarios A–J (SAFE_MODE=True)")
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    for b, val in zip(bars, durs[::-1]):
        ax.text(val + 10, b.get_y() + b.get_height() / 2, f"{val:.1f} ms", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(chart_dir / "01_lab_scenarios_latency_and_probes.png")
    plt.close(fig)

    # Benchmark per-stage chart
    b_rows = [b for b in summary["benchmark_rows"] if b["total_ms"] > 0]
    stages = ["diagnosis_ms", "planner_ms", "guardian_ms", "executor_ms", "verifier_ms"]
    means = [sum(r[s] for r in b_rows) / max(1, len(b_rows)) for s in stages]
    fig, ax = plt.subplots(figsize=(8.5, 4.2), dpi=150)
    bars = ax.bar([s.replace("_ms", "").title() for s in stages], means, color=["#2563eb", "#0891b2", "#7c3aed", "#d97706", "#059669"])
    ax.set_ylabel("Mean Stage Latency (ms)")
    ax.set_title("CyberHeal Multi-Agent & Independent Lab Verifier Mean Stage Latency")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    for b, val in zip(bars, means):
        ax.text(b.get_x() + b.get_width() / 2, val + 0.8, f"{val:.2f} ms", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(chart_dir / "02_stage_latency_and_memory.png")
    plt.close(fig)


def run_playwright_ui_audit() -> dict:
    shot_dir = REPO / "artifacts" / "phase6_7_2_screenshots"
    shot_dir.mkdir(parents=True, exist_ok=True)
    token = get_or_create_local_operator_token()

    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO};{REPO / 'src'};{REPO / 'configs'}"
    be = subprocess.Popen(
        [str(REPO / ".venv" / "Scripts" / "python.exe"), "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(REPO),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fe = subprocess.Popen(
        ["cmd", "/c", "npm", "run", "preview", "--", "--host", "127.0.0.1", "--port", "5173"],
        cwd=str(REPO),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    import urllib.request
    for _ in range(30):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/lab/status", timeout=1.5) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.5)
    for _ in range(20):
        try:
            with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=1.5) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.4)

    modules = [
        "SOC Overview", "Network Monitoring", "Network Topology", "Traffic Replay Studio",
        "World Model", "Threat Intelligence", "Host Intelligence", "Incident Management",
        "AI Agent Command Centre", "Guardian & Safety", "Human Approvals",
        "Response & Verification", "Analytics & Research", "Security Event Explorer",
        "Reports & Audit", "Notifications", "System Health", "Settings",
    ]
    capture_map = {
        "SOC Overview": "01_soc_overview.png",
        "Incident Management": "02_incident_management.png",
        "AI Agent Command Centre": "03_agent_command_centre.png",
        "Guardian & Safety": "04_guardian_safety.png",
        "Human Approvals": "05_human_approvals.png",
        "Response & Verification": "06_response_verification.png",
    }

    console_errors: list[str] = []
    page_errors: list[str] = []
    bad_api: list[dict] = []
    visited: list[str] = []

    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True, channel="chrome")
            except Exception:
                browser = p.chromium.launch(headless=True, channel="msedge")
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: bad_api.append({"url": r.url, "status": r.status}) if "/api/" in r.url and r.status >= 400 else None)

            page.goto("http://127.0.0.1:5173/", wait_until="networkidle", timeout=20000)
            page.evaluate(f"window.localStorage.setItem('trinetra_operator_token', {json.dumps(token)});")
            page.reload(wait_until="networkidle", timeout=20000)

            for mod_label in modules:
                btn = page.locator("nav button, aside button").filter(has_text=mod_label).first
                if btn.count() > 0:
                    btn.click()
                    page.wait_for_timeout(450)
                    visited.append(mod_label)
                    if mod_label in capture_map:
                        page.screenshot(path=str(shot_dir / capture_map[mod_label]), full_page=False)
            browser.close()
    finally:
        for proc_h in (fe, be):
            try:
                proc_h.terminate()
                proc_h.wait(timeout=4)
            except Exception:
                try:
                    proc_h.kill()
                except Exception:
                    pass
        # Ensure node child Vite preview processes on 5173 are gone
        subprocess.run(
            ["powershell", "-Command", "Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"],
            capture_output=True,
            check=False,
        )

    return {
        "visited_modules_count": len(visited),
        "visited_modules": visited,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "bad_api_responses": bad_api,
        "screenshots": list(capture_map.values()),
    }


def main() -> None:
    summary = asyncio.run(run_lab_scenarios())
    (REPO / "TRINETRA_LAB_SCENARIO_RESULTS.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    (REPO / "TRINETRA_LAB_ROLLBACK_VALIDATION.json").write_text(
        json.dumps({"phase": "6.7.2_rollback_validation", "rollbacks": summary["rollback_records"]}, indent=2, default=str),
        encoding="utf-8",
    )
    with (REPO / "TRINETRA_DEFENSIVE_RESPONSE_BENCHMARK.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary["benchmark_rows"][0].keys()))
        writer.writeheader()
        writer.writerows(summary["benchmark_rows"])
    generate_charts(summary)
    ui_res = run_playwright_ui_audit()
    (REPO / "TRINETRA_PHASE6_7_2_UI_EVIDENCE.json").write_text(json.dumps(ui_res, indent=2), encoding="utf-8")
    print(json.dumps({
        "scenarios_passed": f"{summary['passed_count']}/{summary['total_scenarios']}",
        "audit_valid": summary["audit_chain"]["chain_valid"],
        "rlm_count": summary["rlm_records_count"],
        "ui_visited": ui_res["visited_modules_count"],
        "ui_console_errors": len(ui_res["console_errors"]),
        "ui_bad_api": len(ui_res["bad_api_responses"]),
    }, indent=2))


if __name__ == "__main__":
    main()
