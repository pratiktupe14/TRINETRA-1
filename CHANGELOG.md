# Changelog

All notable milestones in **TRINETRA — Predictive Cyber Defence & Governed Self-Healing Intelligence** are documented in this file.

## [v2.0.0] — Stable Research Release (`main`, `Phase 8.3`)

### Verified Release Summary
- Merged full Phase 7.0–8.3 history from `develop` into `main` via regular merge commit (preserving all individual commit SHAs and original authorship; `v1.0.0` and `v2.0.0-rc.1` tags preserved untouched).
- Final fresh Phase 8.3 sequential verification passed:
  - **`633 passed, 0 failed, 0 skipped`** (`216.44s`, isolated `build_isolated_test_env()`, `DB_UNCHANGED=True`).
  - **`npm run build`**: `1,676` Vite modules transformed, `0` errors (`10.70s`, repo root).
  - **`START_TRINETRA.bat -CheckOnly`**: Exit `0` (`incidents=257`, `tables=12`, `chain_valid=True`, ports `8000`/`5173` available).
  - **`9/9` protected artifact SHA-256 hashes verified** against `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`.
- Corrected installation instructions in `README.md` and `docs/v2/installation/INSTALLATION_GUIDE.md` to run `npm install && npm run build` at the repository root.
- Stable release notes published at [docs/v2/releases/TRINETRA_v2.0.0.md](docs/v2/releases/TRINETRA_v2.0.0.md).

## [v2.0.0-rc.1] — Research Release Candidate (`Phase 8.2`)

### Added (Phases 7.0–8.1)
- **9 Modular v2.0 Backend Packages (`src/shield_rca/v2/`):** `endpoint`, `malware`, `firewall`, `code_security`, `system_recovery`, `containment`, `backup_recovery`, `action_world_model`, and `cyberheal_v2`.
- **Expanded API Surface:** `260` OpenAPI paths / `265` HTTP method-path pairs with operator-token enforcement (`HTTP 401` on unauthenticated mutations).
- **Enterprise Frontend Expansion:** **`75`** light-theme React operational modules (`1,676` Vite production build modules).
- **Safety & Governance:** `protected_guard.py` (`10` protected paths, `build_isolated_test_env()`), `24`–`25`-check domain Guardian policies, autonomy Levels `0–3` with Level `4` locked `DESIGN_ONLY_DISABLED`, and `14` integrated controlled scenarios (`A–N`).
- **Database Baseline Reconciliation (`Phase 7.5.1`):** Forensic diff against exact historical backup (`ee647d7e...`) verified `12/13` tables identical and `4` past-expiration `human_approvals` rows transitioning `PENDING -> EXPIRED`; operator approved updated baseline `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72` (`3,555,328` bytes).
- **Action-Conditioned World Model Research (`Phase 7.8`):** Modular Cyber Digital Twin (`Network`, `Endpoint`, `Security`, `OperationalContext`), scenario-stratified episode-grouped split (`0` overlap), classical `B2` Ridge (`MAE 0.00805` vs `B0 0.05469`, `+85.27%` on simulated paired episodes; GPU neural `H1–H3` deferred under resource gate).

### Verified Baseline (`Phase 8.0` / `8.1`)
- **`633 passed, 0 failed, 0 skipped`** in full isolated `pytest -q` (`228.79s`, `DB_UNCHANGED_BY_PYTEST=True`).
- **`9/9` protected artifact SHA-256 hashes verified** (`8/8` ML bit-identical to `v1.0.0`).
- **Classification:** `READY WITH DOCUMENTED NON-BLOCKING LIMITATIONS` (physical-host autonomous remediation remains strictly disabled).

## [v1.0.0] — Final Consolidated Research Release (`Phase 6.9.3`)

### Added
- Complete end-to-end integration of telemetry, `280-D` Domain A World Model forecasting, isolated `14-D -> 31-D / 65-D` Domain B Argus NetFlow surrogate, `6-signal` correlation, deterministic **15-role CyberHeal LangGraph orchestrator**, **19-check GuardianSafetyEngine (`v4.2.0`)**, cryptographic human approval CAS, disposable `127.0.0.1` loopback laboratory verification + rollback, and offline Reflective Learning Governance (`RLM`).
- **26-model versioned registry** (`ResearchModelRegistry`) covering frozen Production `StateResidualDynamicsModel` alongside unpromoted shadow Candidates `C`, `D1–D4`, `E1–E3`, `F1–F3`, statistical baseline, and `G1–G3` (with Mahalanobis OOD abstention).
- **18-module React 18 + Vite 6 enterprise light-theme SOC console** backed by **126 FastAPI HTTP method-path pairs (`125` unique paths)** and **1** ticket-authenticated WebSocket (`/api/v1/monitor/ws`).
- **12-table WAL SQLite Schema v2** with SHA-256 hash-linked `audit_events` chain and `ExecutionFence` timeout/cancellation protections.
- Organized `docs/` release suite (`architecture/`, `screenshots/`, `research/`, `installation/`, `demonstrations/`, `security/`), IEEE-format research paper, SIH26153 presentation deck, demonstration scripts, 52-question technical judge Q&A, PDF/DOCX project reports, and `SECURITY.md`.

### Security & Hardening (`Phase 6.9.2`)
- Hardened `GET /api/v1/dashboard/reports/download` against `artifacts/runtime_logs/`, `.trinetra_operator_token`, secret dotfiles, `.db`/`.pt`/`.joblib`, and `../` path traversal.
- Aligned `stop_trinetra.ps1` post-shutdown SQLite check across all 8 in-flight pipeline states (`INVESTIGATING`, `DIAGNOSED`, `RESPONSE_PLANNED`, `GUARDIAN_REVIEW`, `SIMULATION_RUNNING`, `REMEDIATING`, `VERIFYING`, `ROLLBACK_PENDING`).
- Enforced single-use 30-second CSPRNG WebSocket tickets and `HTTP 401` mandatory local operator auth across all `24` sensitive mutation routes.

### Verified Baseline
- **`568 passed, 0 failed, 0 skipped`** in isolated `pytest -q` (with `TRINETRA_CTU13_DIR` set).
- **`6/6`** v1.0 controlled demonstrations and **`20/20`** controlled defensive security scenarios passed (`0` host OS/firewall changes).
- **`1,619` Vite production build modules**, **`18/18` Playwright UI modules** (`0` console/page/API>=400 errors).
- **`9/9` protected model/scaler/DB SHA-256 hashes verified bit-identical**.
- Release classification: **`READY WITH DOCUMENTED LIMITATIONS`** (offline research & SIH26153 demonstration only under `SAFE_MODE=True`).

### Earlier Milestones
- **Phases 0–3.4.2:** Dataset audits (`CIC-IDS2017`, `CSE-CIC-IDS2018`, `CTU-13`), `280-D` state construction, baseline World Model, isolated `14-D -> 31-D` Argus NetFlow surrogate, and threat intelligence correlation.
- **Phases 4.0–5.4:** Full-stack SOC integration, Candidate C evaluation (kept unpromoted), persistent SQLite CyberHeal v4.2, security hardening, and release documentation audits.
- **Phases 6.0–6.9.1:** Isolated CUDA training on RTX 3050 (`D1–D4`, `E1–E3`, `F1–F3`, `G1–G3`), Npcap `1.90` live passive monitoring validation, training-to-inference preprocessing alignment, disposable `127.0.0.1` loopback laboratory, and end-to-end integration repair.
