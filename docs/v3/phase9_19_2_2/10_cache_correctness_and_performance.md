# `DEF-06` Cache Correctness & Performance (`ar_reconciliation`)

- Scope: **`GLOBAL_READ_ONLY_FIXTURE`** (zero per-user / per-session data; safe across auth contexts).
- Stale policy: **`NO_STALE_FALLBACK_ON_ERROR`** (exceptions propagate cleanly and are never cached).
- Automatic invalidation wired to: `/interactive/register`, `/interactive/execute`, `/interactive/rollback`.
- **Unit verification (`test_phase9_19_2_2_closure.py`):** cold, warm, 6× concurrent single-flight, invalidation generation bump, TTL expiry (`0.25s`), error-not-cached — **PASSED**.
- **Live `TestClient` benchmark (`wf25_and_def06_bench.json`):**
  - Cold request: HTTP `200`, **`3926.11 ms`**
  - Warm requests (10×): p50 **`19.41 ms`**, p95 **`30.54 ms`**, max **`30.54 ms`** (**`202.2×` speedup**)
  - Concurrent (6× cold): statuses `[200, 200, 200, 200, 200, 200]`, cached flags `[False, True, True, True, True, True]`, **`fresh_count = 1`**, max **`3533.32 ms`**
- Process RSS during `WF01–WF25` + benchmark: `458.8 MB` → `563.1 MB`.
