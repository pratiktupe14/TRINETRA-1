# TRINETRA — Offline Demonstration Guide (SIH26153)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Scope:** Authorized Offline Research & Hackathon Demonstration (`SAFE_MODE=True`, Zero External Network Calls, Zero Real OS Mutation)  
**Verified Platform:** Windows (`PowerShell 5.1+`, `.venv` Python `3.12.10`, Node `v24.15.0`)  

---

## 1. Pre-Flight Verification & Starting TRINETRA Offline

1. Open PowerShell in `D:\TRINETRA\TRINETRA-main` and run the pre-flight check first (verifies Python deps, Node/Vite deps, all 4 protected model/scaler SHA-256 checksums, SQLite schema/audit chain, offline datasets, and port availability without starting servers):
   ```powershell
   .\START_TRINETRA.bat -CheckOnly
   ```
   Expected result: `EXIT_CODE=0`, `[OK] All 4 protected model/scaler checkpoints SHA-256 verified bit-identical`, `[OK] Database verified: DB_OK version=2 incidents=257 tables=12 chain_valid=True`, `synthetic_pcap=True cicids2017_zip=True cicids2018_dir=True ctu13_dir=True`.

2. Start the unified offline stack (FastAPI backend on `http://127.0.0.1:8000` and built Vite preview UI on `http://127.0.0.1:5173`):
   ```powershell
   .\START_TRINETRA.bat
   ```
   *(Note: Use `-UiMode dev` only if actively developing React components; default `-UiMode preview` serves the hardened `dist/` production bundle.)*

3. Retrieve the auto-generated local Operator Authorization Token for UI unlock and authenticated API calls:
   ```powershell
   Get-Content artifacts\runtime_logs\.trinetra_operator_token
   ```
   In the web console (`http://127.0.0.1:5173`), click **Unlock** in the top header, paste the token, and verify the status indicator transitions cleanly to connected (`ws_ticket` handshake with zero `403` errors).

4. When finished, cleanly stop both processes:
   ```powershell
   .\STOP_TRINETRA.bat
   ```

> [!NOTE]
> **Reproducing Demos A–F Without Touching Operational `cyberheal.db`**
> To run the automated isolated validation harness (temp SQLite DB + headless Chrome UI QA across all 18 modules + Demos A–F) while keeping `artifacts/incidents/cyberheal.db` (`257` incidents, `801` audit events) bit-identical:
> ```powershell
> .\.venv\Scripts\python.exe scripts\run_phase5_3_offline_demos.py
> ```
> Results are written to `TRINETRA_DEMO_VALIDATION_RESULTS.json`.

---

## 2. Live Offline Console Walkthrough (Demos A–F)

### Demo A — Normal / Benign Activity (False Positive Guard)
- **What to show:** Navigate to **Traffic Replay Studio** and start offline replay (or upload `tests/fixtures/synthetic_trace.pcap` / CIC-IDS2017 `Monday-WorkingHours` benign CSV via `POST /api/v1/predict/pcap` or `/csv`), then inspect **SOC Overview**, **Network Topology**, and **Host Intelligence**.
- **What happens & why:** Benign 280-D state trajectories yield low risk (`~0.068–0.098`), `trigger_decision = "NO_TRIGGER"`, zero unnecessary containment actions (`false_positive_containment = false`), while updating observed hosts and topology nodes (`80` hosts / `70` topology nodes in Demo A verification).

### Demo B — Pre-Onset Threat Trajectory, Stage Normalization & Trigger Handoff
- **What to show:** Open **World Model** (`State Explorer`, `Forecast Explorer`, `Pre-Onset Validation (P4.3)` tabs) or invoke `POST /api/v1/predict/csv` on `Friday-23-02-2018_TrafficForML_CICFlowMeter.csv` + `POST /api/v1/predict/trigger` (`action_safety: "GUARDED"`, `predicted_stage: "C2_COMMUNICATION"`).
- **What happens & why:**
  - Raw CSE-CIC-IDS2018 slices produce 280-D windows + top explainability feature drivers (`active_mean_last`, `fwd_avg_pkts_per_bulk_mean`, `fwd_header_length_mean`) — while honestly showing frozen primary `best_model.pt` outputs low raw risk (`~0.0728`) due to unscaled physical scale (`state_scaler.joblib` diff `1.181e8`).
  - **Pre-Onset Validation (P4.3)** displays authentic validated Phase 4.3 `H=300s` benchmark evidence (`F_CandC_WM_ExAnte_Drift`: `3/7` warned pre-onset, median `120.0s`: `HOIC = 90.0s`, `Brute Force -XSS = 120.0s`, `LOIC-UDP = 150.0s`).
  - `TriggerGate` normalizes `C2_COMMUNICATION` -> `INFILTRATION`, enforces `ActionSafety.GUARDED` (`HUMAN_REVIEW`), and creates predictive incident `INC-PRED-*` (`ESCALATED_HUMAN_REVIEW`).

### Demo C — End-to-End CyberHeal Incident Response (`SAFE_MODE=True`)
- **What to show:** Open **Incident Management**, select the active correlated incident (`POST /api/v1/incidents/correlate`), review **Agent Timeline**, **Response Proposal**, **Guardian & Blast Radius**, and **Human Approvals**, then execute approval (`POST /api/v1/approvals/{approval_id}/execute` submitting exact `proposal_hash`).
- **What happens & why:** Runs deterministic LangGraph pipeline (`DiagnosisAgent` -> `ThreatIntelAgent` -> `CausorAgent` -> `PlannerAgent` -> `GuardianAgent` -> human gate -> `ExecutorAgent` -> `VerifierAgent` -> `FinalStatusAgent` -> `ScribeAgent`). Marks `simulation_status = COMPLETED_SIMULATED`, `verification_status = VERIFIED_SIMULATED`, `final_incident_status = RESOLVED`, `real_os_mutated = false`, records SHA-256 hash-chained audit events (`chain_valid = True`) and RLM advisory (`rlm_autonomous_model_mutation = false`), and exports all 4 dossier formats (`JSON`, `CSV`, `MD`, `PDF` -> `HTTP 200`).

### Demo D — Guardian Safety Controls, Plan Hash Integrity & `HTTP 410` Expiry
- **What to show:** Open **Guardian & Safety** and **Human Approvals**:
  1. Target a `CRITICAL` asset (`GET /api/v1/correlation/assets`) with `action_safety: "UNSAFE"` + `QUARANTINE_SERVICE` -> blocked (`PROTECTED_ASSET`, `BLOCKED_BY_GUARDIAN`, `0` simulations).
  2. Reject an approval (`POST /api/v1/approvals/{id}/reject`) -> cleanly transitions to `REJECTED`.
  3. Attempt mutation without `X-TRINETRA-Token` -> rejected (`HTTP 401`); attempt `/execute` with mismatched `submitted_plan_hash` -> tamper rejected (`HTTP 409`).
  4. Force rollback failure (`simulate_rollback_failure: true`) -> transitions safely to `ESCALATED`.
  5. Exercise an expired approval across both `/approve` and `/execute` -> consistently returns **`HTTP 410 Gone`**.

### Demo E — System Crash / Restart Recovery & Auto WebSocket Reconnect
- **What to show:** While authenticated in the browser console (`Unlock` completed), stop Uvicorn (`STOP_TRINETRA.bat` or backend process stop) and restart it.
- **What happens & why:** Frontend detects disconnect cleanly without crash/page errors; on backend cold boot (`~19.9s`), FastAPI lifespan recovery transitions interrupted `SIMULATION_RUNNING` records to **`INTERRUPTED_BY_RESTART`**, audit hash chain stays valid (`chain_valid = True`), and frontend automatically exchanges its stored operator token for a fresh single-use `ws_ticket` to reconnect `/api/v1/monitor/ws` cleanly.

### Demo F — Scientific Evaluation, Shadow Isolation & Honest Disclosure
- **What to show:** Open **World Model** (`Model Comparison`, `Shadow Evaluation`, `Model Governance` tabs) and **Analytics & Research**.
- **What happens & why:** Displays `Candidate C` status as **`UNPROMOTED (ISOLATED SHADOW ONLY)`** and `promotion_decision = "DO NOT PROMOTE"` (noting `Botnet ROC-AUC = 0.5604 < 0.70`, `CSE-CIC-IDS2018_30sBins` `-3.04%` vs persistence, `Unseen Holdout ROC-AUC = 0.556715`, `13` negative permutation controls, and explicit `Pre-attack advance warning (TTD < 0) is NOT ESTABLISHED in passive traffic` disclosure).
