# Phase 9.19.6 — 32 Desktop Performance & 33 Memory/Endurance Report

- **Launcher `START_TRINETRA.bat -CheckOnly`:** **`3,917.5 ms`** cold median (**`21.1×` faster** than `82,500 ms`), `4,304.4 ms` warm median, `5,504.9 ms` constrained median (`20/20` PASS).
- **Packaged backend restart (Phase 9.19.5 40-run bench):** `8,402.0 – 11,465.9 ms` (median **`10,655.0 ms`**, `0` failures, `0` orphans, `port_freed=True`).
- **Packaged AI inference:** `0.175 ms` (`PCA_SAFE_JSON`) to `80.690 ms` (`M5_DENSE_AE`).
- **Bounded LRU cache:** `max_cached_models` enforced under 4-thread concurrency (`11/11` hardening PASS).
- **60-minute continuous endurance run:** **`NOT_RUN_THIS_PASS`** (`ENDURANCE_TEST_VERIFIED = FALSE` — reported honestly; bounded multi-run reliability benchmarks completed instead).
