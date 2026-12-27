# TRINETRA v1.0 — Release Notes (`Phase 6.9.3`)

**Release Tag:** `v1.0.0-sih26153-research` | **Safety Posture:** `SAFE_MODE=True` | **Release Status:** `READY WITH DOCUMENTED LIMITATIONS`

---

## Highlights in TRINETRA v1.0

1. **End-to-End Integrated Cyber Defence Platform (`Phase 6.9.1` -> `6.9.3`):**
   - Full connectivity from Npcap `1.90` passive monitoring / PCAP / CSV / isolated `31-D` Argus NetFlow replay through `280-D` Production & `G3`/`C` shadow models, `6-signal` correlation, **15 CyberHeal agent classes**, **19-check Guardian Safety Engine (`v4.2.0`)**, cryptographic `plan_hash` Human Approval, `127.0.0.1` loopback Lab execution + TRR verification + auto-rollback, and offline Reflective Learning Governance.
2. **Phase 6.9.2 Mandatory Security & Deployment Hardening Passed (`4/4` Gates):**
   - Hardened `GET /api/v1/dashboard/reports/download` against `.trinetra_operator_token`, `runtime_logs`, `.db`, `.pt`, `.joblib`, and `../` traversal.
   - Aligned `stop_trinetra.ps1` shutdown integrity query across all `8` mid-pipeline incident states.
   - Verified `9/9` protected artifact SHA-256 digests (`257` operational DB incidents bit-identical) and clean `START_TRINETRA.bat -CheckOnly` + live `run_backend.py` health probe.
3. **Complete Multi-Domain Model Registry (`26/26` Present, `0/25` Experimental Promoted):**
   - Strictly preserves frozen Production `StateResidualDynamicsModel` alongside research Candidates `C`, `D1–D4`, `E1–E3`, `F1–F3`, statistical baseline, and `G1–G3` trained on **39,040,445 audited flows** with automatic Mahalanobis OOD abstention.
4. **Enterprise Light-Theme React 18 Console (`18/18` Modules):**
   - `1,619` Vite production build modules (`0` errors), `126` FastAPI HTTP method-path pairs + `1` ticket-authenticated WebSocket (`/api/v1/monitor/ws`), `0` console/page/API errors across Playwright validation.
5. **Comprehensive Verification & Complete v1.0 Documentation Pack:**
   - **6/6** controlled v1.0 live pipeline demonstrations passed (`TRINETRA_V1_DEMO_RESULTS.json`).
   - **20/20** controlled defensive security scenarios passed (`TRINETRA_CONTROLLED_SECURITY_SCENARIO_RESULTS.json`).
   - Full `pytest` isolated verification + `19` release deliverables including IEEE research manuscript, SIH presentation, 52-question judge Q&A, PDF, and DOCX project report.

---

## Upgrade & Preservation Notes
- **Breaking Operational Rules:** Zero breaking changes to protected models or SQLite Schema v2 (`12` tables). Operators using `/api/v1/dashboard/reports/download` must request `.json/.csv/.md/.txt/.pdf/.yaml/.yml` files outside `artifacts/runtime_logs/`.
- **Safe Usage Notice:** Keep `SAFE_MODE=True`; TRINETRA v1.0 does not promote experimental neural models or apply kernel firewall rules automatically.
