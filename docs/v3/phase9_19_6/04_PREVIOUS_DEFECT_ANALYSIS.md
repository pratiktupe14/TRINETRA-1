# Phase 9.19.6 — 04 Previous Defect Analysis

| Defect | Root Cause | Resolution |
|---|---|---|
| `DEF-9196-01` | `START_TRINETRA.bat -CheckOnly` took `82.5s` standalone and timed out `>90s` in full pytest because `from shield_rca.cyberheal_db` triggered eager `shield_rca/__init__.py` (`58,021.1 ms` loading `torch`/`pandas`/`sklearn`/`scapy`/`langgraph`) | **FIXED** in `start_trinetra.ps1`: consolidated Python checks + `find_spec` + direct module load → **`3.92 s` cold median (`21.1×` faster, `20/20` PASS)** |
| `DEF-9196-02` | `OfflineInferenceRuntime.run_inference()` released `_lock` between `load_model()` and `_cache[model_id]`, causing `KeyError` under concurrent LRU eviction | **FIXED** in `offline_inference_runtime.py`: wrapped load + lookup in a single `with self._lock:` critical section; regression test added (`11/11` hardening PASS) |
| `DEF-9196-03` | 9 v2 SQLite store routes created DBs under `_internal/artifacts/` during full 470-GET frozen probe | **FIXED** in `backend_manager.py`: isolated all 9 `TRINETRA_*_DB_PATH` env vars into `TRINETRA_DATA_ROOT/databases/` |
