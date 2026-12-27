# TRINETRA Phase 6.8.1 — Baseline Integrity Reconciliation Report

**Date:** 2026-12-18  
**Audit Scope:** Read-only forensic comparison between `artifacts/incidents/cyberheal.db`, `artifacts/incidents/incident_store.json`, `artifacts/rlm/learning_records.jsonl`, the Phase 6.7.2 isolated backup (`D:\TRINETRA\tmp\pytest_iso_672_full\cyberheal.db`), and all 8 protected model/scaler checkpoints.

---

## 1. Byte-Identical vs Logical Database Equivalence Finding

| Artifact | Size (bytes) | Current SHA-256 Digest | Baseline / Backup SHA-256 | Reconciliation Verdict |
|---|---:|---|---|---|
| `artifacts\world_model\best_model.pt` | `584,117` | `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\state_scaler.joblib` | `7,303` | `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt` | `800,446` | `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib` | `7,303` | `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D1_cicids2017\checkpoint_best.pt` | `3,628,619` | `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D2_cse_cicids2018\checkpoint_best.pt` | `3,658,931` | `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D3_joint_domain_a\checkpoint_best.pt` | `3,654,771` | `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\world_model\candidates\candidate_d\D4_ctu13_domain_b\checkpoint_best.pt` | `3,093,555` | `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05` | Exact Match | **BIT-IDENTICAL** |
| `artifacts\incidents\cyberheal.db` | `3,551,232` | `EE647D7E68ED373D4CF88B5B9531346401282C95E66FE6B71DDEC7BD9753D288` | `487804D4...` (`pytest_iso_672_full`) | **Logically Equivalent Except +1 RLM Row (`rec-10192ff128e2`)** |

---

## 2. Exact Root Cause of Operational DB & RLM Divergence

1. **Table-by-Table Comparison (`audit_681.py`):**
   - **Zero diff (`0`) across 11 operational tables:** `incidents` (`257 == 257`, `DIFF_INC_IDS = []`, `INC_FIELD_DIFFS_COUNT = 0`), `human_approvals` (`234 == 234`), `agent_executions` (`1,722 == 1,722`), `audit_events` (`801 == 801`, `AUDIT_TAIL_MATCH = True`, tail hash `45f9612061925f287ea7048be04c4bd7546e6972e8201c5a39ee61e8b539b439`), `guardian_decisions` (`174`), `incident_evidence` (`552`), `response_executions` (`42`), `response_proposals` (`128`), `verification_records` (`39`), `replay_sessions` (`6`).
   - **Exact single diff:** `reflective_learning_records` contains `267` rows in `artifacts/incidents/cyberheal.db` versus `266` rows in the Phase 6.7.2 backup. That single extra record is `rec-10192ff128e2` (`incident_id='INC-DBG'`, `incident_type='REACTIVE'`, `proposed_response='block_ip'`, `verification_outcome='NOT_VERIFIED'`), imported cleanly from `artifacts/rlm/learning_records.jsonl` (`267` lines) during `START_TRINETRA.bat -CheckOnly`.
2. **Why It Happened:** Earlier during Phase 6.7.2 debugging, an ad-hoc Python command overrode `TRINETRA_DB_PATH` without overriding `TRINETRA_RLM_PATH` or `TRINETRA_LEDGER_PATH`, causing `RLMStore` to append `rec-10192ff128e2` to the default `artifacts/rlm/learning_records.jsonl`. When `START_TRINETRA.bat -CheckOnly` ran cleanly afterwards, `IncidentApprovalStore.__init__` imported `artifacts/rlm/learning_records.jsonl` into `cyberheal.db`.
3. **Preservation Compliance:** Per Phase 6.8.1 Task 1 (`Do not automatically delete or restore operational records`), neither `artifacts/incidents/cyberheal.db` (`257` incidents / `267` RLM rows) nor `artifacts/rlm/learning_records.jsonl` was mutated or truncated. Pruning `rec-10192ff128e2` (`INC-DBG`) back to `266` RLM rows requires explicit operator authorization if desired later.

---

## 3. Phase 6.8.1 Complete Persistence Path Isolation Fixes Applied

To guarantee that overriding `TRINETRA_DB_PATH` NEVER leaks writes to ANY default repository artifact even when companion env vars are omitted:
- **`RLMStore` (`src/shield_rca/rlm_feedback.py`):** `resolve_default_path()` now derives `<TRINETRA_DB_PATH_dir>/learning_records.jsonl` whenever `TRINETRA_DB_PATH` is set and `TRINETRA_RLM_PATH` is unset.
- **`IncidentApprovalStore` (`src/shield_rca/incident_approval_store.py`):** Both `persistence_file` and startup `rlm_default` derive from `TRINETRA_DB_PATH`'s parent directory instead of falling back to `artifacts/`.
- **`SimpleBlockchain` (`src/shield_rca/blockchain.py`):** Derives `<TRINETRA_DB_PATH_dir>/blockchain.json` when `TRINETRA_DB_PATH` is overridden.
- **`IncidentExperienceStore` & `RecommendationRegistry`:** Derive sibling JSONL/JSON files alongside `TRINETRA_DB_PATH`.
- **`configs/api/dashboard_routes.py`:** Uses `RLMStore.resolve_default_path()` instead of hardcoded `artifacts/rlm/learning_records.jsonl`.
