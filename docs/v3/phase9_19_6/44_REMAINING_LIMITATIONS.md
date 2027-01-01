# Phase 9.19.6 — 44 Remaining Limitations

1. `CLEAN_WINDOWS_NOT_VERIFIED` / `GUEST_UNAVAILABLE` (Windows Home build `26200`, zero VMs).
2. `UNSIGNED_RESEARCH_PREVIEW` / `CODE_SIGNING_VERIFIED = FALSE`.
3. `LICENSE_REVIEW_COMPLETE = FALSE` (`pySigma`, `certifi`, `orjson`, model weights).
4. Fresh binary rebuild in `D:\TRINETRA\releases\v3\phase9_19_6\` containing `DEF-9196-02` and `DEF-9196-03` pending (existing verified binaries reside intact in `phase9_19_5`).
5. `ENDURANCE_TEST_VERIFIED = FALSE` (60-minute continuous endurance run not executed).
6. Full `340 × 7` frozen-sidecar Playwright sweep and exhaustive `388`-control clicking not executed in this pass (`20/20` representative pages + `7/7` viewports executed via Edge Playwright).
7. `4` GET routes timed out at `8s` cold probe + legacy Supabase `/incidents` returns `HTTP 500` offline.
8. `3` legacy `.joblib` models (`IsolationForest`, `LOF`, `OneClassSVM`) remain excluded from safe AI Pack.
9. `113` legacy `D:\TRINETRA` fallback literals across `54` files remain for Phase 9.20 cleanup.
