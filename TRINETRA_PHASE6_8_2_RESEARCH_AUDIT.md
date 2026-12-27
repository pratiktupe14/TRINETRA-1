# TRINETRA Phase 6.8.2 — Research Audit & Integrity Preservation Report

**Generated:** 2026-12-18 (Phase 6.8.2)  
**Scope:** Existing World Model Baseline (`Production`, `C`, `D1–D4`, `E1–E3`, `F1–F3`), `INC-DBG` Reflective Learning Audit & Governance Fix, and Protected Artifact Preservation

---

## 1. Audited System Components & Invariants Preserved

| Component | Baseline Reference | Phase 6.8.2 Integrity Status |
|---|---|---|
| **Production World Model** | `artifacts/world_model/best_model.pt` (`143,816` actual params; `StateResidualDynamicsModel`) | **Preserved Bit-Identical** (`SAFE_MODE=True`, inference behavior unchanged) |
| **Candidate C** | `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` (`195,912` params) | **Preserved Bit-Identical**, remains `FROZEN_UNPROMOTED` |
| **Candidate D (`D1–D4`)** | `D1` (`297,233`), `D2` (`297,233`), `D3` (`297,233`), `D4` (`252,003` params) | **All 4 Checkpoints Preserved Bit-Identical**, unpromoted |
| **Candidate E (`E1–E3`)** | `E1` (`382,741`), `E2` (`384,405`), `E3_cse18` (`333,830`), `E3_ctu13` (`230,120`) | **Preserved Unchanged**, unpromoted |
| **Candidate F (`F1–F3`)** | `artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl` (16-D meta-fusion) | **Preserved Unchanged**, unpromoted |
| **OOD & Statistical Baselines** | `DomainCompatibilityAssessor`, `IndependentStatisticalMonitor`, `probability_calibration.py`, `conformal_calibration.py` | **Reused Directly** without duplicating modules |
| **CyberHeal & Operational DB** | `GuardianSafetyEngine` (`v4.2.0`), `artifacts/incidents/cyberheal.db` (`257` incidents) | **Strictly Isolated**, zero live trigger coupling |

---

## 2. Historical `INC-DBG` Investigation & Exclusion Verification

- **Forensic Origin:** `reflective_learning_records` row `rec-10192ff128e2` (`incident_id="INC-DBG"`, `incident_type="REACTIVE"`, `proposed_response="block_ip"`, `verification_outcome="NOT_VERIFIED"`, `execution_result.error_info="Error binding parameter 14: type 'dict' is not supported"`, `simulation_status="FAILED_SIMULATED"`) had been written pre-6.8.1 without an associated `incidents` table row.
- **Audit Preservation:** The original record in `artifacts/incidents/cyberheal.db` and `artifacts/rlm/learning_records.jsonl` was **not deleted**.
- **Phase 6.8.2 Exclusion Safeguards Applied:**
  1. `validate_experience_governance()` (`src/shield_rca/cyberheal/experience_intelligence.py`) now unconditionally flags `INC-DBG*` / `DBG-*`, `NOT_VERIFIED`, and `FAILED_SIMULATED` records as `learning_eligible = False` (`DEBUG_ARTIFACT_EXCLUDED` / `UNVERIFIED_OR_FAILED_SIMULATION_EXCLUDED`).
  2. `ingest_from_sqlite_db()` now explicitly audits orphan `reflective_learning_records` rows cleanly as ineligible experiences (`learning_eligible = False`), preventing retrieval/analytics/recommendation pollution.
  3. `RLMLearningPipeline.build_candidate_dataset()` (`src/shield_rca/rlm_learning_pipeline.py`) now skips `INC-DBG*` and `NOT_VERIFIED`/`FAILED_SIMULATED` records before constructing candidate training pairs.

---

## 3. Identified Research Root Causes Addressed by Phase 6.8.2

1. **CSE-CIC-IDS2018 Scaler Mismatch (`D3` vs `D2`):** `TRINETRA_MULTI_DOMAIN_DATASET_AUDIT.json` confirmed `D3` Joint Domain A `preprocessor_v2.json` was fit on `198,132` CIC-17 rows vs `2,871` CSE-18 rows (`69.01:1` dominance). Applying `D3` normalization in `ShadowIntelligenceService` crushed CSE-18 probabilities (`roc_auc=0.4606` known, `0%` recall @ `0.60`).
2. **Legacy `d1_cic17/unseen_anc_dev` Split Overlap:** Auditing Phase 6.3 anchors uncovered `33,546` anchor overlaps between `unseen_anc_dev` and `tr_anc`. Phase 6.8.2 enforces `cic17_strict_p682` (`zero_span_overlap=true`, `zero_anchor_overlap=true`, plus `7,172` zero-overlap unseen rows inside `test_dev`).
3. **Hostile Base-Rate Shifts Across Days/Scenarios:** `CSE-18` attack base rate shifts from `0.1327` (`calib` Feb 22) -> `0.3891` (`unseen_test_dev` Feb 28–Mar 02), and `CTU-13` shifts from `0.2103` (`train`) -> `0.8558` (`val_es`) -> `0.5523` (`murlo_scen8`).
