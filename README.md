# TRINETRA
### Predictive Cyber Defence & Governed Self-Healing Intelligence

![Version](https://img.shields.io/badge/release-v1.0.0-blue.svg)
![Tests](https://img.shields.io/badge/pytest-568%20passed%20%7C%200%20skipped-brightgreen.svg)
![Frontend](https://img.shields.io/badge/React%2018%20%2B%20Vite%206-18%20Modules-0ea5e9.svg)
![Safety](https://img.shields.io/badge/SAFE__MODE-True%20(Simulation%20%26%20Lab%20Only)-success.svg)
![Research Status](https://img.shields.io/badge/Classification-Ready%20With%20Documented%20Limitations-amber.svg)
![Models](https://img.shields.io/badge/Registry-26%20Models%20%7C%200%20Promoted%20Experimental-slate.svg)

> **Smart India Hackathon (`SIH26153`) — AI Based Network Attack Forecasting from Network Traffic Data**  
> **Important Operational Disclosure:** `SAFE_MODE=True` is actively enforced. All `25` experimental research models remain **unpromoted (`SHADOW_ONLY`)**, and remediation is strictly restricted to **controlled simulation and isolated `127.0.0.1` loopback laboratory workflows** (`0` host OS/firewall modifications). TRINETRA v1.0 does **not** claim enterprise production readiness or guaranteed zero-day attack prediction.

---

## 1. Project Overview

**TRINETRA** combines causal latent network-state trajectory forecasting, multi-domain uncertainty-aware threat intelligence, fail-closed out-of-distribution (OOD) abstention, and deterministic multi-agent cyber remediation inside an offline-first SOC platform.

Core verified v1.0 baseline:
- **568** automated tests passed (`0` failed, `0` skipped with `TRINETRA_CTU13_DIR` configured)
- **20** controlled defensive security scenarios passed (`0` host firewall changes)
- **18** enterprise light-theme React frontend modules
- **26** registered model entries (`25` unpromoted shadow/research + `1` frozen production reference)
- **39,040,445** raw network flows audited across `CIC-IDS2017`, `CSE-CIC-IDS2018`, and `CTU-13`
- **15** deterministic CyberHeal agent and orchestration roles (`11` LangGraph `BaseAgent` nodes + `4` orchestration helpers)
- **126** FastAPI HTTP method-path pairs (`125` unique paths) + **1** ticket-authenticated WebSocket (`/api/v1/monitor/ws`)
- **6** controlled end-to-end demonstrations passed

---

## 2. Problem Statement (`SIH26153`)

Modern network security tools face two unresolved challenges:
1. **Reactive Detection & Distribution Shift:** Signature IDS identifies attacks *after* known exploit patterns occur, while naive ML models suffer severe cross-dataset decay (`2.9x` prevalence shifts, uncalibrated scores, incompatible NetFlow schemas).
2. **Unsafe Autonomous Response:** Directly wiring uncalibrated ML predictions into host firewalls risks self-inflicted denial of service against critical infrastructure.

---

## 3. Proposed Solution

TRINETRA strictly separates **telemetry schema boundaries**, **active production dynamics vs. shadow research inference**, and **non-bypassable safety governance**:
- **Canonical `280-D` Zero-IP Network State (`Domain A`):** Encodes bidirectional traffic dynamics without IP/MAC/hostname identifiers, preventing host memorization.
- **Segregated Native Argus NetFlow (`Domain B`):** Processes `14-D -> 31-D / 65-D` unidirectional CTU-13 records separately (`world_model_280d_compatible = False`), never padding incompatible fields into `280-D`.
- **Uncertainty & OOD Abstention:** Computes diagonal Mahalanobis OOD distance and automatically raises `INSUFFICIENT_EVIDENCE` when live traffic leaves trained support.
- **Governed CyberHeal Self-Healing (`SAFE_MODE=True`):** Routes correlated evidence through a deterministic 15-component orchestrator, a **19-check Guardian Safety Engine (`v4.2.0`)**, cryptographic SHA-256 human approval locks, and independent before-vs-after Threat Reduction Ratio (`TRR`) verification with automatic rollback.

---

## 4. Key Features

- **Authorized Passive Monitoring & Replay:** Metadata-only Npcap `1.90` + Scapy Wi-Fi capture (explicit consent + `>= 1.00 GB` free RAM guard) and deterministic PCAP/CSV/NetFlow Replay Studio.
- **World Model Governance (`8` Interactive Tabs):** Side-by-side comparison of frozen `StateResidualDynamicsModel` against detached shadow research models (`C`, `D`, `E`, `F`, `G1–G3`), OOD flags, and causal State Delta Attribution.
- **Multi-Signal Threat & Host Intelligence:** 6-signal `MultiSignalCorrelationEngine`, local offline IOC store, `AssetContextStore` criticality registry, and passive network topology graph.
- **Non-Bypassable Safety & Cryptographic Governance:** `19` Guardian checks blocking experimental/OOD triggers, critical infrastructure containment, broad CIDRs (`/0`–`/23`), and shell command injection; SHA-256 `plan_hash` approvals with `HTTP 410` expiry/revocation.
- **Disposable `127.0.0.1` Loopback Laboratory:** Measurable HTTP `403` restriction -> legitimate client HTTP `200` protection -> automatic rollback to HTTP `200` without touching host OS firewalls.
- **Tamper-Evident Audit & Offline RLM:** `12`-table WAL SQLite Schema v2 with SHA-256 hash-linked `audit_events` chain and human-reviewed offline Reflective Learning (`INC-DBG` excluded; `RLM_AUTONOMOUS_MUTATION_FORBIDDEN=True`).

---

## 5. System Architecture

![TRINETRA v1.0 End-to-End Architecture](docs/architecture/03_trinetra_v1_architecture.svg)

```text
Authorized Traffic / Replay Source
  ├── Domain A (CIC-IDS2017, CSE-CIC-IDS2018, Live Wi-Fi / PCAP 78-D → 280-D Zero-IP State)
  │     ├── Active Frozen Reference: StateResidualDynamicsModel (143,816 params)
  │     └── Detached Shadow Engine: ShadowIntelligenceService (C, D1-D3, E, F, G1-G3 — UNPROMOTED)
  └── Domain B (CTU-13 Argus BiNetFlow 14-D → 31-D / 65-D Bin Vectors — STRICTLY SEPARATE)
        └── NetFlow Surrogate & G2_ctu13 / G3_ctu13 / D4 (never padded into 280-D)
                 │
                 ▼
  PredictiveTriggerGate + 6-Signal MultiSignalCorrelationEngine
                 │
                 ▼
  CyberHeal Deterministic Pipeline (CommanderAgent + 11 LangGraph Nodes)
    ├── Non-Bypassable GuardianSafetyEngine v4.2.0 (19 Checks, OOD/Experimental Block)
    └── SHA-256 Human Approval CAS → SafeSimulationEnvironment / Disposable 127.0.0.1 Lab
                 │
                 ▼
  WAL SQLite v2 (12 Tables, SHA-256 Hash-Chained audit_events) + React 18 SOC Console (18 Modules)
```

---

## 6. End-to-End Workflow

```text
Observe → Understand → Predict → Explain → Act → Verify → Learn
```

1. **Observe:** Passive metadata-only capture (`Npcap`/`Scapy`) or deterministic replay (`PCAP`/`CSV`/`NetFlow`).
2. **Understand:** Aggregate flows into canonical `280-D` Domain A or isolated `31-D / 65-D` Domain B representations; update host context & topology.
3. **Predict:** Forecast multi-horizon state dynamics (`k=1,3,5`), evaluate shadow uncertainty/hazard models, and abstain on OOD traffic.
4. **Explain:** Produce causal State Delta Attribution, 6-signal correlation evidence, and multi-hypothesis RCA with MITRE ATT&CK stage mapping.
5. **Act:** Formulate least-disruptive typed response among `5` allowlisted actions, pass `19` Guardian checks, obtain SHA-256 human approval, and execute strictly in simulation or `127.0.0.1` loopback lab.
6. **Verify:** Independently compute Threat Reduction Ratio (`TRR`) and external HTTP/TCP probe checks; auto-rollback on failure.
7. **Learn:** Append hash-chained audit events and record sanitized offline Reflective Learning entries for human review (zero autonomous retraining).

---

## 7. World Model Intelligence

Full research analysis: [docs/research/TRINETRA_V1_WORLD_MODEL_RESEARCH.md](docs/research/TRINETRA_V1_WORLD_MODEL_RESEARCH.md)

![Candidate G Multi-Domain Discrimination & Calibration](docs/research/02_candidate_g_discrimination_and_ece.png)

- **Active Production Reference (`prod_world_model`):** Frozen `StateResidualDynamicsModel` (`143,816` params, `49.45 ms` p50 pipeline latency).
- **Shadow/Research Families (`0/25` Promoted):**
  - `Candidate C` (`TemporalContextResidualModel`): `-17.48%` Z-MAE improvement over Persistence on CIC-17 (`0.235423` vs `0.285287`), **unpromoted** due to Protocol C precision failure (`15.17% < 25%`).
  - `Candidate D` (`D1`–`D4`): Domain-separated `MultiScaleGroupGatedTCN` with `symlog` + `280-D` missingness masks.
  - `Candidate E` (`E1`–`E3`): Causal relative deviation + Focal/Weighted-BCE hazard + Adaptive Conformal Prediction (`89.6%–90.8%` nominal 90% coverage).
  - `Candidate F` (`F1`–`F3`): `16-D` calibrated statistical + World Model meta-fusion.
  - `Candidate G` (`G1`–`G3`): Domain-aware FiLM + monotonic `30s–300s` cumulative hazard + diagonal Mahalanobis OOD abstention (`G3_joint_domain_a`: `388,966` params, `11.59 ms` CPU P50, `24.06 ms` GPU P50).

---

## 8. CyberHeal AI Agents (`15` Roles)

Full documentation: [docs/architecture/TRINETRA_V1_AI_AGENTS_DOCUMENTATION.md](docs/architecture/TRINETRA_V1_AI_AGENTS_DOCUMENTATION.md)

- **Orchestration Helpers (4):** `CommanderAgent`, `DiagnosisAgent`, `ApprovalGate`, `FinalStatusAgent`.
- **LangGraph `BaseAgent` Nodes (11):** `IntakeAgent`, `SentinelAgent`, `ThreatIntelAgent`, `CausorAgent`, `PlannerAgent`, `GuardianAgent`, `ExecutorAgent`, `VerifierAgent`, `EscalationAgent`, `ReflectiveLearningAgent`, `ScribeAgent`.
- **Execution Safety:** Protected by `ExecutionFence` (`execution_fence.py`) so timed-out threads, stale plans, or revoked approvals can never mutate finalized incidents.

---

## 9. Guardian Safety Governance (`Policy v4.2.0`)

`GuardianSafetyEngine.evaluate_proposal` enforces **19 named deterministic checks** that cannot be bypassed by Planner, UI, or operator calls:
`safe_mode`, `supported_action`, `valid_target`, `lab_isolation_gate`, `asset_identity`, `protected_asset_check`, `evidence_sufficiency`, `evidence_freshness`, `conflicting_evidence`, `proposal_integrity`, `proposal_expiry`, `blast_radius`, `duplicate_execution`, `incident_status`, `simulation_environment`, `known_safety_context`, `experimental_model_gate`, `broad_action_scope`, and `command_injection_guard`.

Allowlisted actions only: `MONITOR_TELEMETRY`, `RATE_LIMIT_IP`, `BLOCK_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`.

---

## 10. Technology Stack

| Layer | Technologies |
|---|---|
| **Backend & API** | Python `3.10–3.12`, FastAPI, Uvicorn, Pydantic, WebSockets, Loguru |
| **ML & Forecasting** | PyTorch, NumPy, SciPy, scikit-learn, joblib, Matplotlib |
| **Network Telemetry** | Scapy, Npcap `1.90` (optional live passive Wi-Fi), Argus NetFlow parser |
| **Agent Orchestration** | Deterministic LangGraph-style workflow (`CommanderAgent` + `11` nodes) |
| **Persistence & Audit** | WAL SQLite Schema v2 (`12` tables), SHA-256 hash-linked `audit_events` |
| **Frontend Console** | React `18`, Vite `6`, Tailwind CSS, Lucide Icons, Recharts (`18` modules) |
| **Verification** | pytest, httpx/TestClient, Playwright Chromium E2E, `START_TRINETRA.bat -CheckOnly` |

---

## 11. Dataset Details (Excluded from Git)

Total audited raw corpus: **`39,040,445` flows** (all datasets excluded from GitHub to honor licenses & size limits):

| Dataset | Raw Flows | Materialized Domain | Rows | Cadence | Hazard Labels |
|---|---:|---|---:|---|---|
| **CIC-IDS2017** | `2,830,743` | Domain A (`280-D`) | `283,052` | `10`-flow sliding windows | `N/A` (no wall clock) |
| **CSE-CIC-IDS2018** | `16,233,002` | Domain A (`280-D`) | `10,569` | `30s` uniform time bins | `30s, 60s, 120s, 300s` |
| **CTU-13** (`13` scenarios) | `19,976,700` | Domain B (`65-D`) | `15,802` | `30s` uniform NetFlow bins | `30s, 60s, 120s, 300s` |

### How to Obtain Excluded Datasets & Recreate Artifacts
- **CIC-IDS2017 & CSE-CIC-IDS2018:** Download directly from the Canadian Institute for Cybersecurity (UNB) official portals and configure `TRINETRA_CICIDS2017_ZIP` / `TRINETRA_CICIDS2018_DIR` in `.env`.
- **CTU-13:** Download from the Stratosphere IPS repository and configure `TRINETRA_CTU13_DIR` in `.env` (enables the 3 `test_phase11b_ctu13_benchmark.py` pytest tests).
- **Trained Checkpoints & Scalers (`*.pt`, `*.joblib`):** Excluded from the initial public push pending redistribution/size review. Recreate locally using the documented scripts in `scripts/` inside an isolated CUDA/CPU virtual environment (`.venv_cuda` recommended for GPU training) following [docs/research/TRINETRA_V1_DATASET_AND_TRAINING_REPORT.md](docs/research/TRINETRA_V1_DATASET_AND_TRAINING_REPORT.md).
- **Offline Synthetic Demo Fixture:** Safe unit/replay smoke testing works locally using `tests/fixtures/generate_test_pcap.py` (which creates synthetic local traffic without external datasets).

---

## 12. Research Results Summary

| Model Entry | Status | Domain | k=1 Z-MAE (vs Pers.) | Curr ROC-AUC (ECE) | Pre-Onset 300s AUC | CPU / GPU P50 |
|---|---|---|---:|---|---:|---:|
| `Persistence` | Baseline | Domain A | `0.285287` (`0.0%`) | N/A | N/A | N/A |
| `prod_world_model` | **Active Frozen** | Domain A | `0.293729` (`-2.96%`) | Drift Estimator | N/A | `0.76 ms` / N/A |
| `cand_c_temporal_residual` | Unpromoted Shadow | CIC-17 | `0.235423` (`+17.48%`) | Failed Promo Gate | N/A | `1.32 ms` / N/A |
| `G1_CalibratedBaseline_E2_D2_Platt` | Research Only | CSE-18 Unseen | `0.372651` (`-1.29%`) | `0.6175` (`0.2661`) | N/A | `13.10 ms` / N/A |
| `G2_ctu13` | Research Only | CTU-13 (`65-D`) | `0.325139` (`-14.96%`) | `0.6536` (`0.0690`) | N/A | `5.16 ms` / `8.99 ms` |
| `G3_joint_domain_a` | Unpromoted Shadow | CSE-18 Known | `0.370587` (`-9.81%`) | **`0.7006`** (`0.0339`) | **`0.6664`** (`30s: 0.7584`) | `11.59 ms` / `24.06 ms` |
| `G3_ctu13` | Research Only | CTU-13 (`65-D`) | `0.321594` (`-13.71%`) | `0.6296` (`0.0701`) | `0.4914` | `5.71 ms` / `11.09 ms` |

![Six Controlled Demonstrations Latency](docs/demonstrations/01_six_controlled_demos_latency.png)

---

## 13. Frontend Screenshots (`18` Verified Modules)

| SOC Overview | Network Monitoring |
| :---: | :---: |
| ![SOC Overview](docs/screenshots/01_soc_overview.png) | ![Network Monitoring](docs/screenshots/02_network_monitoring.png) |
| **World Model (`Candidate G` Research Tab)** | **Incident Management (`11`-Tab Dossier)** |
| ![World Model Candidate G](docs/screenshots/05b_world_model_candidate_g.png) | ![Incident Management](docs/screenshots/08_incident_management.png) |
| **Guardian & Safety (`19` Checks)** | **Human Approvals (`SHA-256` CAS)** |
| ![Guardian & Safety](docs/screenshots/10_guardian_safety.png) | ![Human Approvals](docs/screenshots/11_human_approvals.png) |

---

## 14. Installation Instructions

```powershell
# 1. Clone the repository
git clone https://github.com/pratiktupe14/TRINETRA-1.git
cd TRINETRA-1

# 2. Create and activate an isolated Python virtual environment (3.10–3.12)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip check

# 3. Install frontend dependencies and build
npm install
npm run build
```

---

## 15. Configuration Instructions

```powershell
copy .env.example .env
```
Key settings in `.env`:
- `SAFE_MODE=true` & `CYBERHEAL_SAFE_MODE=true` (mandatory safety guards)
- `TRINETRA_OFFLINE_ONLY=true`
- `TRINETRA_LOCAL_AUTH_TOKEN=` (optional override; auto-provisions at `artifacts/runtime_logs/.trinetra_operator_token`)
- `TRINETRA_CICIDS2017_ZIP`, `TRINETRA_CICIDS2018_DIR`, `TRINETRA_CTU13_DIR` (optional portable dataset locations)

---

## 16. Running the Application

```bat
:: Preflight check (verifies Python, deps, Node, checkpoints if present, DB, free ports)
START_TRINETRA.bat -CheckOnly

:: Launch Backend (127.0.0.1:8000) & React Console (127.0.0.1:5173)
START_TRINETRA.bat

:: Graceful shutdown & SQLite in-flight/audit integrity check
STOP_TRINETRA.bat
```
*(Use `-ApiPort <port> -UiPort <port>` if default ports are occupied. Manual startup: `uvicorn configs.api.main:app --host 127.0.0.1 --port 8000` and `npm run dev -- --host 127.0.0.1 --port 5173`.)*

---

## 17. Testing Instructions

Always isolate test persistence paths so local operational data stays untouched:
```powershell
$iso = "$env:TEMP\trinetra_pytest_iso"
New-Item -ItemType Directory -Force $iso | Out-Null
$env:TRINETRA_DB_PATH = "$iso\cyberheal.db"
$env:TRINETRA_INCIDENT_STORE_JSON = "$iso\inc.json"
$env:TRINETRA_RLM_PATH = "$iso\rlm.jsonl"
$env:TRINETRA_EXPERIENCE_STORE_PATH = "$iso\exp.json"
$env:TRINETRA_RECOMMENDATION_REGISTRY_PATH = "$iso\rec.json"
$env:TRINETRA_SHADOW_DB_PATH = "$iso\shadow.db"
$env:TRINETRA_OPERATOR_TOKEN_PATH = "$iso\token.txt"
$env:SAFE_MODE = "true"
$env:CYBERHEAL_SAFE_MODE = "true"
pytest -q
```
*(Note: Some checkpoint/dataset-dependent integration tests require local `.pt`/`.joblib` weights and `TRINETRA_CTU13_DIR` to run without skips/missing-artifact notices.)*

---

## 18. Project Directory Structure

```text
TRINETRA-1/
├── configs/api/                # FastAPI backend (126 HTTP pairs + 1 WS, auth & security middleware)
├── src/
│   ├── shield_rca/             # World Models, 280-D/31-D encoders, CyberHeal, Guardian, SQLite v2
│   ├── pages/                  # 18 React 18 SOC console modules
│   └── components/             # Shared shell, tables, charts, CommandPalette, shadow panels
├── scripts/                    # Validation, training, demo, acceptance-gate & packaging scripts
├── tests/                      # Automated pytest suite & safe synthetic fixtures
├── docs/
│   ├── architecture/           # Technical architecture, AI agents docs, SVG diagram
│   ├── screenshots/            # Verified 18-module light-theme UI screenshots
│   ├── research/               # World Model research, dataset report, IEEE paper, limitations
│   ├── installation/           # Deployment guide & 18-module frontend guide
│   ├── demonstrations/         # Demo scripts, SIH deck, 52 Q&A, latency chart, JSON results
│   └── security/               # Capability matrix CSV, test report, Phase 6.9.2 security report
├── START_TRINETRA.bat / STOP_TRINETRA.bat / start_trinetra.ps1 / stop_trinetra.ps1
├── .env.example / .gitignore / SECURITY.md / CONTRIBUTING.md / CHANGELOG.md
└── requirements.txt / package.json / package-lock.json
```

---

## 19. Security Capabilities

See full matrix: [docs/security/TRINETRA_V1_SECURITY_CAPABILITY_MATRIX.csv](docs/security/TRINETRA_V1_SECURITY_CAPABILITY_MATRIX.csv) and [SECURITY.md](SECURITY.md).
- Mandatory operator auth on `24` sensitive mutation routes (`HTTP 401`)
- Single-use `30s` CSPRNG WebSocket ticket exchange
- Sandboxed report downloads rejecting secrets, DBs, checkpoints, and `../` traversal
- `ExecutionFence` timeout/stale-worker protection and atomic approval revocation (`HTTP 410`)
- SHA-256 hash-linked local audit ledger (`audit_events`)

---

## 20. Known Limitations

1. **Cross-Dataset Unseen Decay:** `G3_joint_domain_a` drops to `0.5648` ROC-AUC on `CSE-18 Unseen` (`2.93x` prevalence shift) and `G3_ctu13` scores `0.5048` on CTU-13 `Murlo Scenario 8`.
2. **Coarse State Reconstruction:** No neural model surpasses `Persistence` on coarse 30s `CSE-18` `k=1` state reconstruction (`-7.39%` to `-31.13%`).
3. **Simulation / Loopback Lab Only:** `SAFE_MODE=True` ensures `0` real host firewall, kernel, or eBPF mutations (`os_kernel_isolation_available = False`).
4. **Local Single-Operator Auth:** Designed for localhost `127.0.0.1`; multi-tenant OIDC/RBAC and TLS reverse proxy are deferred.
5. **Excluded Large Artifacts:** Fresh clones do not include datasets or trained `.pt`/`.joblib` weights; see Section 11.

---

## 21. Future Roadmap

- Domain-incremental / test-time benign calibration for live consumer/enterprise sensors
- Rootless containerized / eBPF L3/L4 remediation sandbox validation
- Multi-tenant OIDC/SAML authentication, TLS termination, and external WORM audit streaming
- Multi-stage APT replay benchmark validation across `30s–300s` early-warning windows

---

## 22. Author Information

- **Author:** Pratik Dilip Tupe
- **GitHub:** https://github.com/pratiktupe14
- **Repository:** https://github.com/pratiktupe14/TRINETRA-1
