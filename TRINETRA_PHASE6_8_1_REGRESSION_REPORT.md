# TRINETRA Phase 6.8.1 — Regression, Isolation & Integrity Report

**Generated:** 2026-12-18 (Phase 6.8.1)  
**Authoritative Verification Commands:** Isolated `pytest -q`, `npm run build`, `START_TRINETRA.bat -CheckOnly`, PowerShell `Get-FileHash -Algorithm SHA256`

---

## 1. Full Isolated Regression Suite (`pytest -q`)

Executed completely in isolation against a disposable copy in `D:\TRINETRA\tmp\pytest_iso_681_full\` (`TRINETRA_DB_PATH`, `TRINETRA_INCIDENT_STORE_JSON`, `TRINETRA_RLM_PATH`, `TRINETRA_EXPERIENCE_STORE_PATH`, `TRINETRA_RECOMMENDATION_REGISTRY_PATH` redirected; `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`; `SAFE_MODE=true`; `CYBERHEAL_SAFE_MODE=true`):

| Metric | Phase 6.7.2 Baseline | Phase 6.8.1 Verified Result |
|---|---:|---:|
| **Passed** | `552` | **`555`** |
| **Failed** | `0` | **`0`** |
| **Skipped** | `0` | **`0`** |
| **Warnings** | Existing Ridge warnings | `42` (`sklearn` singular-matrix warnings in `tests/test_real_data_benchmark.py`) |
| **Duration** | — | `332.03s (0:05:32)` |

### Key Validated Test Additions (`tests/test_phase6_8_1_reflective_learning.py` & Auth Checks)
1. **Persistence Isolation Verification:** Confirmed `RLMStore`, `IncidentApprovalStore`, `SimpleBlockchain`, and `dashboard_routes.py` isolate derived files alongside `TRINETRA_DB_PATH` so isolated runs never modify `artifacts/incidents/cyberheal.db` or `artifacts/rlm/learning_records.jsonl`.
2. **Real `verification_report` & `ISOLATED_LAB` Parsing:** Verified `RLMReflectionEngine.reflect_from_agent_state` captures actual dict `TRR` and distinguishes `ISOLATED_LAB` from `SIMULATION`.
3. **5-Environment & Governance Enforcement:** Verified poisoning rejection, duplicate-fingerprint suppression, `EXPERIMENTAL_UNVERIFIED` exclusion, and `RecommendationRegistry` (`DRAFT` -> `PENDING_REVIEW` -> `APPROVED`/`EXPIRED`, `advisory_only=True`, `can_auto_execute=False`).
4. **API Auth Matrix (`tests/test_phase5_1_corrections.py`):** Sensitive route inventory updated cleanly (`23` -> `24` routes with `POST /api/v1/rlm/recommendations/{recommendation_id}/decide` enforcing `401 Unauthorized` without operator token).

---

## 2. Frontend Build & Launcher Verification

| Check | Result | Measured Output |
|---|---|---|
| `npm run build` | **PASS (Exit `0`)** | `vite v6.4.3`, `1,619` modules transformed cleanly in `59.00s` |
| `START_TRINETRA.bat -CheckOnly` | **PASS (Exit `0`)** | Python `3.12.10`, Node `v24.15.0`, `DB_OK version=2 incidents=257 tables=12 chain_valid=True`, datasets available (`synthetic_pcap=True cicids2017_zip=True cicids2018_dir=True ctu13_dir=True ctu13_zip=True`), ports `8000` and `5173` available |
| Residual Port Listeners | **PASS (`0`)** | `@(Get-NetTCPConnection -LocalPort 8000,4173,5173 -State Listen).Count == 0` |

---

## 3. Protected Model, Scaler & Database SHA-256 Verification

Verified after completing full `pytest -q`, Playwright UI capture, and `START_TRINETRA.bat -CheckOnly`:

| Artifact Path | Size (bytes) | Current SHA-256 Digest | Status |
|---|---:|---|---|
| `artifacts\world_model\best_model.pt` | `584,117` | `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4` | **BIT-IDENTICAL** |
| `artifacts\world_model\state_scaler.joblib` | `7,303` | `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952` | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt` | `800,446` | `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592` | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib` | `7,303` | `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E` | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D1_cicids2017\checkpoint_best.pt` | `3,628,619` | `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B` | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D2_cse_cicids2018\checkpoint_best.pt` | `3,658,931` | `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F` | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D3_joint_domain_a\checkpoint_best.pt` | `3,654,771` | `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC` | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D4_ctu13_domain_b\checkpoint_best.pt` | `3,093,555` | `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05` | **BIT-IDENTICAL** |
| `artifacts\incidents\cyberheal.db` | `3,551,232` | `EE647D7E68ED373D4CF88B5B9531346401282C95E66FE6B71DDEC7BD9753D288` | **Unchanged during Phase 6.8.1** (`257` incidents, `267` RLM rows, `chain_valid=True`) |
| `artifacts\incidents\incident_store.json` | `2,546,432` | `2B641439F5CF899C61A692636E939AB9C317CCD34262F65B2819F394B76D31F6` | **Unchanged during Phase 6.8.1** |
| `artifacts\rlm\learning_records.jsonl` | `360,091` | `39A42014E50DA9BB3E75D979D8F6EF5F07FFCB2EB27E56CD89789CC99AFF3147` | **Unchanged during Phase 6.8.1** (`267` records; `rec-10192ff128e2` reconciled & preserved) |
