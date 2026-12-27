<p align="center">
  <img src="docs/v2/architecture/trinetra_v2_banner.svg" alt="TRINETRA v2.0 — Predictive Cyber Defence & Governed Self-Healing Research Platform" width="100%" />
</p>

<h1 align="center">TRINETRA v2.0</h1>
<p align="center"><strong>Predictive Cyber Defence &amp; Governed Self-Healing Research Platform</strong></p>

<p align="center">
  <img src="https://img.shields.io/badge/pre--release-v2.0.0--rc.1-0ea5e9.svg" alt="Pre-release v2.0.0-rc.1" />
  <img src="https://img.shields.io/badge/branch-develop-1e3a5f.svg" alt="Branch develop" />
  <img src="https://img.shields.io/badge/pytest-633%20passed%20%7C%200%20failed%20%7C%200%20skipped-10b981.svg" alt="pytest 633 passed" />
  <img src="https://img.shields.io/badge/frontend-75%20pages%20%7C%20Vite%20build%20OK-06b6d4.svg" alt="Frontend 75 pages" />
  <img src="https://img.shields.io/badge/API-265%20operations%20%2F%20260%20paths-0284c7.svg" alt="API 265 operations" />
  <img src="https://img.shields.io/badge/SAFE__MODE-True-10b981.svg" alt="SAFE_MODE=True" />
  <img src="https://img.shields.io/badge/Level%204%20Autonomy-DESIGN__ONLY__DISABLED-f59e0b.svg" alt="Level 4 disabled" />
  <img src="https://img.shields.io/badge/Models-0%2F25%20Experimental%20Promoted-64748b.svg" alt="No promoted experimental models" />
</p>

> **Core Philosophy:** `Observe → Understand → Predict → Explain → Plan → Authorize → Act → Verify → Recover → Learn`  
> **Research Release Notice:** `v2.0.0-rc.1` is an offline-first **research release candidate**, **not** a commercial antivirus replacement, production EDR, or autonomous physical-host defence system. `SAFE_MODE=True` is enforced, physical-host remediation is `HOST_DISABLED`, and Level 4 autonomous defence is `DESIGN_ONLY_DISABLED`.

---

## Table of Contents

- [1. Problem Statement & Research Motivation](#1-problem-statement--research-motivation)
- [2. Proposed Solution & Key Capabilities](#2-proposed-solution--key-capabilities)
- [3. System Architecture](#3-system-architecture)
- [4. Intelligence & Self-Healing Subsystems](#4-intelligence--self-healing-subsystems)
- [5. Capability Status Matrix](#5-capability-status-matrix)
- [6. Technology Stack & Datasets](#6-technology-stack--datasets)
- [7. Experimental Results](#7-experimental-results)
- [8. v1.0 vs. v2.0 Comparison](#8-v10-vs-v20-comparison)
- [9. Dashboard Screenshots](#9-dashboard-screenshots)
- [10. Installation, Configuration & Running](#10-installation-configuration--running)
- [11. Testing & Repository Structure](#11-testing--repository-structure)
- [12. API Documentation](#12-api-documentation)
- [13. Security, Limitations & Roadmap](#13-security-limitations--roadmap)
- [14. Contributing, Author & Acknowledgements](#14-contributing-author--acknowledgements)

---

## 1. Problem Statement & Research Motivation

Originating from **Smart India Hackathon (`SIH26153`) — AI Based Network Attack Forecasting from Network Traffic Data**, TRINETRA addresses two persistent challenges in defensive cybersecurity:

1. **Reactive Detection & Distribution Shift:** Signature-based IDS detects attacks only after known indicators match, while uncalibrated ML models degrade sharply across datasets (`2.9x` prevalence shift, incompatible NetFlow schemas, unquantified OOD failure).
2. **Unsafe Autonomous Remediation:** Wiring uncalibrated predictions directly to host firewalls or OS controls risks self-inflicted outages against legitimate services.

TRINETRA separates **schema-bound telemetry**, **research-only forecasting**, **non-bypassable Guardian safety policies**, and **isolated fixture verification** inside a single reproducible research platform.

---

## 2. Proposed Solution & Key Capabilities

- **Domain-Separated Network Intelligence:** Canonical zero-IP `280-D` states (`Domain A`) are strictly isolated from native Argus CTU-13 NetFlow features (`Domain B`, `31-D`/`65-D`, `world_model_280d_compatible=False`).
- **Uncertainty-Aware Shadow Forecasting:** Active frozen `StateResidualDynamicsModel` (`143,816` params) runs independently from `25` unpromoted shadow/research entries (`C`, `D`, `E`, `F`, `G`).
- **Cyber Digital Twin & Action-Conditioned Research:** Evaluates counterfactual defensive actions over paired simulated transitions without modifying live hosts.
- **Governed Multi-Agent Self-Healing:** `14` unified deterministic CyberHeal roles coordinated under `19` Guardian safety checks, SHA-256 `plan_hash` human approvals, `ExecutionFence`, and automatic rollback.
- **9 Operational v2.0 Backend Packages:** `endpoint`, `malware`, `firewall`, `code_security`, `system_recovery`, `containment`, `backup_recovery`, `action_world_model`, and `cyberheal_v2`.

---

## 3. System Architecture

![TRINETRA v2.0 Complete System Architecture](docs/v2/architecture/01_trinetra_v2_architecture.svg)

![Governed Predictive Self-Healing Lifecycle](docs/v2/architecture/02_cyber_digital_twin_lifecycle.svg)

<details>
<summary><strong>Additional Verified Architecture Diagrams (docs/v2/diagrams/)</strong></summary>

- [Network & Endpoint Domain Separation](docs/v2/diagrams/01_network_endpoint_integration.svg)
- [CyberHeal Multi-Agent Workflow](docs/v2/diagrams/02_cyberheal_multi_agent_workflow.svg)
- [Guardian Authorization Lifecycle](docs/v2/diagrams/03_guardian_authorization_lifecycle.svg)
- [Execution Adapter Architecture](docs/v2/diagrams/04_execution_adapter_architecture.svg)
- [Isolated Laboratory Architecture](docs/v2/diagrams/05_isolated_laboratory_architecture.svg)
- [Action-Conditioned World Model](docs/v2/diagrams/06_action_conditioned_world_model.svg)

</details>

---

## 4. Intelligence & Self-Healing Subsystems

| Area | Package / Component | Summary |
|---|---|---|
| **Network Attack Forecasting** | `src/shield_rca/` | Passive metadata-only Npcap/Scapy capture, PCAP/CSV/NetFlow replay, `280-D` zero-IP encoding, and multi-horizon forecasting. |
| **World Model Architecture** | `artifacts/world_model/` (local) | Frozen `StateResidualDynamicsModel` baseline + detached shadow families (`C`, `D1–D4`, `E1–E3`, `F1–F3`, `G1–G3`) with Mahalanobis OOD abstention. |
| **Cyber Digital Twin & Action-WM** | `v2/action_world_model` | Modular twin snapshots and counterfactual action comparison using `B2 State+Action Ridge` on simulated paired records. |
| **CyberHeal Multi-Agent Orchestration** | `v2/cyberheal_v2` | `14` unified roles (`Intake`, `Sentinel`, `ThreatIntel`, `Diagnosis`, `Causor`, `Planner`, `Guardian`, `ApprovalGate`, `Executor`, `Verifier`, `FinalStatus`, `Scribe`, `ReflectiveLearning`, `Commander`). Zero duplicate agents. |
| **Guardian Governance** | `GuardianSafetyEngine v4.2.0` | `19` deterministic non-bypassable checks (safe mode, scope, lab isolation, OOD/experimental gate, injection guard, SHA-256 `plan_hash` CAS). |
| **Endpoint Intelligence** | `v2/endpoint` | Read-only CPU, RAM, disk, process, service, and OS posture collectors. |
| **Malware Protection** | `v2/malware` | Read-only Windows Defender posture & scanner capability discovery (`HOST_DISABLED` for removal). |
| **Firewall Intelligence** | `v2/firewall` | Read-only Windows Firewall posture and isolated lab policy modeling (`HOST_DISABLED` for host edits). |
| **Code Security & Controlled Healing** | `v2/code_security` | Local AST SAST, secret redaction, and targeted patch validation + rollback on disposable fixtures. |
| **OS Diagnostics & App Recovery** | `v2/system_recovery` | Read-only OS health checks and disposable application/config/file recovery fixtures. |
| **Managed Endpoint Containment** | `v2/containment` | Disposable peer HTTP `403`/`503` containment, management `/health` preservation, and verified reintegration. |
| **Backup & Data Recovery** | `v2/backup_recovery` | Versioned SHA-256 backup creation, corruption detection, and verified restoration on test fixtures (non-immutable local storage). |
| **Reflective Learning** | `ReflectiveLearningAgent` | Advisory-only offline learning records for human review (`RLM_AUTONOMOUS_MUTATION_FORBIDDEN=True`). |

---

## 5. Capability Status Matrix

| Capability | Status | Scope Disclosure |
|---|---|---|
| Read-only OS / CPU / RAM / disk / service collectors | `OPERATIONAL_READ_ONLY` | Physical host read-only telemetry. |
| Passive Npcap/Scapy network monitoring | `OPERATIONAL_READ_ONLY` | Metadata-only, zero payload storage, explicit authorization required. |
| Windows Defender & Firewall posture inspection | `OPERATIONAL_READ_ONLY` | Posture reads only; no host mutation. |
| Local AST SAST & secret redaction | `OPERATIONAL_READ_ONLY` | Built-in static analysis; external CLIs unavailable. |
| Isolated code patch & rollback | `ACTUAL_FIXTURE_VERIFIED` | Verified on disposable source fixtures only. |
| App restart / config / file recovery | `ACTUAL_FIXTURE_VERIFIED` | Verified on disposable fixtures only. |
| Peer HTTP containment & reintegration | `ACTUAL_FIXTURE_VERIFIED` | Verified on isolated loopback peer; physical host untouched. |
| Versioned SHA-256 backup & restore | `ACTUAL_FIXTURE_VERIFIED` | Writable local backups (not immutable / ransomware-proof). |
| Action-Conditioned `B2` Ridge World Model | `SIMULATED` | Evaluated on `128` paired simulated records. |
| Legacy `280-D` World Model & shadow `C–G` | `RESEARCH_ONLY` | `0/25` experimental candidates promoted. |
| Neural `H1–H3` Action-WM GPU training | `DEFERRED` | Host `C:` free space (`7.37 GB`) below `15 GB` RTX 3050 safety gate. |
| Physical-host firewall / malware removal / OS repair / isolation | `HOST_DISABLED` | Strictly disabled by `SAFE_MODE=True`. |
| Level 4 autonomous production defence | `HOST_DISABLED` | Locked as `DESIGN_ONLY_DISABLED`. |
| `defender_for_endpoint`, NAC, encrypted external/immutable backup | `UNCONFIGURED` | License required or external provider not configured. |

---

## 6. Technology Stack & Datasets

| Layer | Technologies |
|---|---|
| **Backend & API** | Python `3.10–3.12`, FastAPI, Uvicorn, Pydantic, WebSockets, Loguru |
| **ML & Forecasting** | PyTorch, NumPy, SciPy, scikit-learn, joblib, Matplotlib |
| **Network Telemetry** | Scapy, Npcap `1.90` (optional passive capture), Argus NetFlow parser |
| **Persistence & Audit** | WAL SQLite Schema v2 (`12` tables), SHA-256 hash-chained `audit_events` |
| **Frontend Console** | React `18`, Vite `6`, Tailwind CSS, Lucide Icons, Recharts (`75` pages) |
| **Testing** | pytest (`633` tests), headless Chromium Playwright E2E, `START_TRINETRA.bat -CheckOnly` |

**Audited Real Network Corpus (`39,040,445` raw flows — excluded from Git):**

| Dataset | Raw Flows | Domain | Rows | Hazard Labels |
|---|---:|---|---:|---|
| `CIC-IDS2017` | `2,830,743` | Domain A (`280-D`) | `283,052` | N/A |
| `CSE-CIC-IDS2018` | `16,233,002` | Domain A (`280-D`) | `10,569` | `30s, 60s, 120s, 300s` |
| `CTU-13` (`13` scenarios) | `19,976,700` | Domain B (`65-D`) | `15,802` | `30s, 60s, 120s, 300s` |

---

## 7. Experimental Results

Full scientific documentation: [docs/v2/research/SCIENTIFIC_RESULTS_V2.md](docs/v2/research/SCIENTIFIC_RESULTS_V2.md)

### Phase 7.8 Action-Conditioned World Model (Simulated Benchmark)

| Model | MAE | Error Change vs. B0 |
|---|---:|---:|
| `B0` Persistence | `0.05469` | Baseline (`0.0%`) |
| `B2` State-Only | `0.06649` | `-21.58%` (worse) |
| `B2` State+Action Ridge | **`0.00805`** | **`85.27%` error reduction** |

> **Important Scientific Disclosure:** This benchmark uses **`128` paired simulated experience records** (stratified episode-grouped split, `0` episode overlap). The **`85.27%`** figure is **next-state trajectory MAE reduction on deterministic simulated transitions**. It must **not** be interpreted as `85.27%` attack detection accuracy or real-world remediation effectiveness.

### Verified Observational World Model Summary

![Candidate G Discrimination and ECE](docs/research/02_candidate_g_discrimination_and_ece.png)

| Model Entry | Status | Domain | k=1 Z-MAE (vs Pers.) | Curr ROC-AUC (ECE) | Pre-Onset 300s AUC |
|---|---|---|---:|---|---:|
| `prod_world_model` | Active Frozen | Domain A | `0.293729` (`-2.96%`) | Drift Estimator | N/A |
| `cand_c_temporal_residual` | Unpromoted Shadow | CIC-17 | `0.235423` (`+17.48%`) | Failed Promo Gate | N/A |
| `G2_ctu13` | Research Only | CTU-13 (`65-D`) | `0.325139` (`-14.96%`) | `0.6536` (`0.0690`) | N/A |
| `G3_joint_domain_a` | Unpromoted Shadow | CSE-18 Known | `0.370587` (`-9.81%`) | `0.7006` (`0.0339`) | `0.6664` (`30s: 0.7584`) |

---

## 8. v1.0 vs. v2.0 Comparison

| Metric | `v1.0.0` (`12199be`) | `v2.0.0-rc.1` (`develop`) |
|---|---:|---:|
| Backend v2.0 domain packages | `0` | **`9`** |
| Frontend pages | `18` | **`75`** (`1,676` Vite build modules) |
| HTTP method-path operations | `126` (`125` paths) | **`265`** (`260` paths) |
| Automated `pytest` suite | `568` passed | **`633` passed, `0` failed, `0` skipped** |
| Action-conditioned Digital Twin | Not present | Research-only (`B2` Ridge, simulated) |
| Test DB isolation guard | Manual env vars | `protected_guard.py` (`build_isolated_test_env()`) |
| Physical-host remediation | Disabled (`SAFE_MODE=True`) | Disabled (`SAFE_MODE=True`, `HOST_DISABLED`) |

---

## 9. Dashboard Screenshots

Captured using isolated, sanitized fixture data (`SAFE_MODE ACTIVE`, zero private identifiers):

| Cyber Digital Twin | Action-Conditioned World Model |
| :---: | :---: |
| ![Cyber Digital Twin](docs/v2/screenshots/01_cyber_digital_twin.png) | ![Action-Conditioned World Model](docs/v2/screenshots/02_action_world_model.png) |
| **Autonomous Defence Command Centre** | **Autonomy & Governance Centre (`Level 4 Disabled`)** |
| ![Autonomous Defence Command](docs/v2/screenshots/03_autonomous_defence_command.png) | ![Autonomy Governance Centre](docs/v2/screenshots/04_autonomy_governance_centre.png) |
| **SOC Overview (v1.0 Core)** | **Guardian & Safety (`19` Checks)** |
| ![SOC Overview](docs/screenshots/01_soc_overview.png) | ![Guardian & Safety](docs/screenshots/10_guardian_safety.png) |

---

## 10. Installation, Configuration & Running

Full guide: [docs/v2/installation/INSTALLATION_GUIDE.md](docs/v2/installation/INSTALLATION_GUIDE.md)

```powershell
git clone https://github.com/pratiktupe14/TRINETRA-1.git
cd TRINETRA-1
git checkout develop

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cd frontend
npm install
npm run build
cd ..

# Preflight check & launch
.\START_TRINETRA.bat -CheckOnly
.\START_TRINETRA.bat
```

Key environment variables (never commit `.env` or tokens):
- `SAFE_MODE=True` (enforced default)
- `TRINETRA_LOCAL_AUTH_TOKEN=<strong-local-token>` (required for mutating API routes)
- `TRINETRA_CTU13_DIR=<path-to-ctu13>` (optional; enables CTU-13 benchmark tests)

---

## 11. Testing & Repository Structure

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Verified Phase 8.0/8.1 baseline (unchanged source code): **`633 passed, 0 failed, 0 skipped`** (`228.79s`, `DB_UNCHANGED_BY_PYTEST=True`, `9/9` protected artifacts intact).

```text
TRINETRA-1/
├── configs/api/            # FastAPI routers (265 HTTP operations across 260 paths)
├── src/shield_rca/         # Core network monitoring, World Model & CyberHeal
│   └── v2/                 # 9 v2.0 domain packages + protected_guard.py
├── frontend/               # React 18 + Vite 6 SOC console (75 pages)
├── tests/                  # Isolated pytest regression suite (633 tests)
├── docs/v2/                # Architecture, diagrams, screenshots, research, releases
│   ├── architecture/
│   ├── diagrams/
│   ├── installation/
│   ├── releases/
│   ├── research/
│   ├── screenshots/
│   └── security/
├── CHANGELOG.md
├── SECURITY.md
└── START_TRINETRA.bat
```

---

## 12. API Documentation

When the backend is running locally (`http://127.0.0.1:8000`), interactive OpenAPI docs are served at `/docs` and `/redoc`. The complete `265`-operation inventory is recorded in [docs/v2/phase8_1/TRINETRA_V2_API_VALIDATION_MATRIX.csv](docs/v2/phase8_1/TRINETRA_V2_API_VALIDATION_MATRIX.csv). Mutating endpoints require operator authentication via `TRINETRA_LOCAL_AUTH_TOKEN`.

---

## 13. Security, Limitations & Roadmap

Security & governance details: [SECURITY.md](SECURITY.md) · [docs/v2/security/RESPONSIBLE_USE_AND_GOVERNANCE.md](docs/v2/security/RESPONSIBLE_USE_AND_GOVERNANCE.md)

**Key Limitations:**
- Physical-host remediation, firewall writes, malware removal, OS SFC/DISM repairs, and physical-host isolation remain disabled (`HOST_DISABLED`).
- Level 4 autonomous defence remains locked (`DESIGN_ONLY_DISABLED`).
- Neural `H1–H3` GPU training deferred (`C:` free space below `15 GB` safety gate).
- Local writable backups are not immutable or ransomware-proof.
- External CLIs (`bandit`, `semgrep`, `gitleaks`, `pip-audit`, `ruff`, `eslint`) and enterprise integrations (`defender_for_endpoint`, NAC, encrypted/immutable backup) are unavailable or unconfigured.

**Roadmap:**
1. Free disk headroom for deferred neural `H1–H3` action-conditioned GPU training.
2. Validate OS repair and endpoint isolation inside disposable guest VM laboratories.
3. Integrate optional immutable backup and enterprise SAST/SCA toolchains.
4. Gather feedback on `v2.0.0-rc.1` before considering any stable `v2.0.0` release.

---

## 14. Contributing, Author & Acknowledgements

- **Contributions:** Open an issue or pull request against `develop` using isolated temporary databases (`protected_guard.py`). Never commit secrets, raw datasets, PCAPs, operational SQLite databases, or model checkpoints.
- **Author:** Pratik Tupe (`@pratiktupe14`) — Smart India Hackathon `SIH26153`.
- **Acknowledgements:** Canadian Institute for Cybersecurity (`CIC-IDS2017`, `CSE-CIC-IDS2018`), Stratosphere IPS (`CTU-13`), FastAPI, PyTorch, Scapy, React, and Vite open-source communities.
