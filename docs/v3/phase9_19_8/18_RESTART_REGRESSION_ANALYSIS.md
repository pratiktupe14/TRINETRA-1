# Phase 9.19.8 — 18 Backend Restart Latency Analysis (`9.19.5` vs `9.19.7` vs `9.19.8`)

- **Side-by-side apples-to-apples test (identical hardware/load state):**
  - `phase9_19_5`: `[48,611.9, 22,214.8] ms`
  - `phase9_19_7`: `[18,929.1, 19,594.3] ms`
- **Conclusion:** The apparent `10,655 ms → 17,363 ms` increase across separate sessions was **NOT a code regression**; it was OS disk-cache / available-RAM variance across sessions. Under identical machine load, `9.19.7` beat `9.19.5`.
- **Optimization applied:** Tightened initial readiness poll interval in `backend_manager.py` (`0.1s` for first 5s, then `0.25s`).
- **Fresh `phase9_19_8` 40-run reliability:** **`40/40` PASS**, `0` orphans, restart median **`16548.2 ms`** (honestly above `<15,000 ms` target due to cold frozen Python/FastAPI/torch imports -> `RESTART_PERFORMANCE_TARGET_MET = FALSE`).
- **Fresh `phase9_19_8` 20-run launcher:** **`20/20` PASS**, cold median **`2332.6 ms`** (well below `<5,000 ms` target!).
