"""TRINETRA Phase 6.9.2 Mandatory Security & Local Deployment Acceptance Gate Runner."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ISO_ROOT = Path(r"D:\TRINETRA\tmp\phase6_9_2_gate_iso")
if ISO_ROOT.exists():
    shutil.rmtree(ISO_ROOT, ignore_errors=True)
ISO_ROOT.mkdir(parents=True, exist_ok=True)


def run_gates() -> dict:
    gates: list[dict] = []

    def add_gate(gid: str, name: str, passed: bool, evidence: dict) -> None:
        gates.append({"gate_id": gid, "name": name, "passed": bool(passed), "evidence": evidence})

    # 1. Protected Artifact & Operational DB SHA-256 + PRAGMA Integrity Gate
    expected_hashes = {
        "artifacts/world_model/best_model.pt": "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4",
        "artifacts/world_model/state_scaler.joblib": "05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952",
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt": "77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592",
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib": "91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e",
        "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt": "e86c909aabb313e097580767a7f4bb48947c0f8b03d721d112de49ca48c2a55b",
        "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt": "cd83af8f335aae154364e1df7b7fc5480e6ca4b01d1afce23a3d9e8b05f3c34f",
        "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt": "4bc157842aaeb181b2d5e2f19f7447ae5c77e7b19045b2552f29cae89efcbcfc",
        "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt": "5ee6bdc4334e64a445660d16b321d4cb35ee0240eb992f30e78b36a9bfdb6c05",
        "artifacts/incidents/cyberheal.db": "ee647d7e68ed373d4cf88b5b9531346401282c95e66fe6b71ddec7bd9753d288",
    }
    hash_mismatches = []
    for rel, exp in expected_hashes.items():
        actual = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        if actual != exp:
            hash_mismatches.append({"path": rel, "expected": exp, "actual": actual})
    con = sqlite3.connect(str(REPO / "artifacts" / "incidents" / "cyberheal.db"))
    inc_cnt = con.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
    pragma_ok = con.execute("PRAGMA integrity_check").fetchone()[0]
    con.close()
    add_gate("G01", "Protected Checkpoints & Operational SQLite Integrity", len(hash_mismatches) == 0 and pragma_ok == "ok" and inc_cnt == 257, {"mismatches": hash_mismatches, "incidents": inc_cnt, "pragma": pragma_ok})

    # 2. Automated Security & Hardening Pytest Gates
    t_env = dict(os.environ)
    t_env["TRINETRA_DB_PATH"] = str(ISO_ROOT / "test_db.sqlite")
    t_env["TRINETRA_INCIDENT_STORE_JSON"] = str(ISO_ROOT / "test_store.json")
    t_env["TRINETRA_RLM_PATH"] = str(ISO_ROOT / "test_rlm.jsonl")
    t_env["TRINETRA_EXPERIENCE_STORE_PATH"] = str(ISO_ROOT / "test_exp.json")
    t_env["TRINETRA_RECOMMENDATION_REGISTRY_PATH"] = str(ISO_ROOT / "test_rec.json")
    t_env["TRINETRA_SHADOW_DB_PATH"] = str(ISO_ROOT / "test_shadow.db")
    t_env["TRINETRA_OPERATOR_TOKEN_PATH"] = str(ISO_ROOT / "test_tok.txt")
    t_env["SAFE_MODE"] = "true"
    t_env["CYBERHEAL_SAFE_MODE"] = "true"
    py_exe = str(REPO / ".venv" / "Scripts" / "python.exe")
    p_sec = subprocess.run(
        [py_exe, "-m", "pytest", "tests/test_hardening_phase4_4.py", "tests/test_phase5_0_closeout.py", "tests/test_phase5_1_corrections.py", "tests/test_phase5_3_corrections.py", "tests/test_phase6_9_2_security_and_deploy_gates.py", "-q"],
        cwd=str(REPO), env=t_env, capture_output=True, text=True, timeout=180, check=False,
    )
    add_gate("G02", "Security, Auth, RBAC, WS Ticket, Hardening & Tamper Pytest Suite", p_sec.returncode == 0, {"returncode": p_sec.returncode, "summary": p_sec.stdout.strip().splitlines()[-1] if p_sec.stdout.strip() else ""})

    # 3. Launcher Preflight (-CheckOnly) Gate
    p_chk = subprocess.run(["cmd", "/c", "START_TRINETRA.bat", "-CheckOnly"], cwd=str(REPO), capture_output=True, text=True, timeout=90, check=False)
    add_gate("G03", "Unified Windows Launcher Preflight (START_TRINETRA.bat -CheckOnly)", p_chk.returncode == 0, {"returncode": p_chk.returncode})

    # 4. Isolated Local Backend Startup + /health + /api/v1/health + Clean Shutdown on ephemeral port 8012
    shutil.copy2(REPO / "artifacts" / "incidents" / "cyberheal.db", ISO_ROOT / "live_boot.db")
    b_env = dict(t_env)
    b_env["TRINETRA_DB_PATH"] = str(ISO_ROOT / "live_boot.db")
    b_env["TRINETRA_HOST"] = "127.0.0.1"
    b_env["TRINETRA_PORT"] = "8012"
    b_env["TRINETRA_OFFLINE_ONLY"] = "true"
    b_env["PYTHONPATH"] = f"{REPO};{REPO / 'configs'};{REPO / 'src'}"
    proc = subprocess.Popen([py_exe, "run_backend.py"], cwd=str(REPO), env=b_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    boot_ok = False
    h_body = {}
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen("http://127.0.0.1:8012/api/v1/health", timeout=2.0) as r:
                    if r.status == 200:
                        h_body = json.loads(r.read().decode("utf-8"))
                        if h_body.get("safe_mode") is True and h_body.get("sensitive_auth_enforced") is True:
                            boot_ok = True
                            break
            except Exception:
                time.sleep(0.5)
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=5)
    add_gate("G04", "Isolated Local Backend Boot, Health Probe & Clean Shutdown", boot_ok, {"port": 8012, "health": h_body})

    shutil.rmtree(ISO_ROOT, ignore_errors=True)
    summary = {
        "phase": "6.9.2",
        "safe_mode_enforced": True,
        "total_gates": len(gates),
        "gates_passed": sum(1 for g in gates if g["passed"]),
        "gates_failed": sum(1 for g in gates if not g["passed"]),
        "acceptance_status": "PASSED_ALL_GATES" if all(g["passed"] for g in gates) else "FAILED",
        "gates": gates,
    }
    (REPO / "TRINETRA_PHASE6_9_2_ACCEPTANCE_GATES.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = run_gates()
    print(json.dumps({"phase": res["phase"], "acceptance_status": res["acceptance_status"], "passed": res["gates_passed"], "total": res["total_gates"]}, indent=2))
