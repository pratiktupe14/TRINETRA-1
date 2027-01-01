# Phase 9.19.7 — 35 Remaining Blockers & Open Findings

1. **`DEF-9197-01` (HIGH):** `p97_M4_PCA_Reconstruction` manifest/schema `input_dim=65` vs `.safe.json` `input_dim=8` — fix provenance/export or re-scope contract in Phase 9.20.
2. **`ENDURANCE_60_MIN_VERIFIED = FALSE`:** Continuous 60-minute endurance run not yet executed.
3. **`CLEAN_WINDOWS_VERIFIED = FALSE` (`GUEST_UNAVAILABLE`):** Windows Home build `26200` has no hypervisor/VM/ISO available locally.
4. **`CODE_SIGNING_VERIFIED = FALSE` (`SIGNING_PENDING`):** Unsigned research-preview binaries (no Authenticode certificate configured).
5. **`LICENSE_REVIEW_COMPLETE = FALSE` (`LICENSE_REVIEW_PENDING`):** Formal legal review of third-party & dataset redistribution terms pending.
6. **`DEF-9197-02` (MEDIUM):** `/api/v3/application-recovery/reconciliation` returns `HTTP 500` without dev dataset root.
7. **Legacy path fallbacks:** `113` `D:\TRINETRA` fallback literals across `54` files remain for Phase 9.20 cleanup.
8. **Full `340 × 7` viewport matrix:** Executed `340` routes at `1366×768` + `35` viewport checks (`5` key domain shells × `7` viewports); `340 × 7 = 2,380` full combinatorial sweep remains open.
9. **3 legacy `.joblib` models:** Excluded from safe AI Pack (`IsolationForest`, `LocalOutlierFactor`, `OneClassSVM` require unsafe pickle or safe re-export).
