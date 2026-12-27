# Changelog

All notable milestones in **TRINETRA — Predictive Cyber Defence & Governed Self-Healing Intelligence** are documented in this file.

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
