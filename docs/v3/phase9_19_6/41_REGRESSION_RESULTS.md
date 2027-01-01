# Phase 9.19.6 — 41 Regression Results

| Suite / Check | Exit Code | Elapsed | Result |
|---|---:|---:|---|
| **Full single-pass `pytest -q`** | **`0`** | **`550.08 s`** | **`832 passed, 0 failed, 0 skipped, 0 warnings`** |
| `START_TRINETRA.bat -CheckOnly` (`5` cold / `10` warm / `5` constrained) | `0` | `99 s` | `20/20` PASS (`3.92s` cold median, `21.1×` faster) |
| AI Pack hardening & concurrency suite | `0` | `63 s` | `11/11` PASS (after `DEF-9196-02` fix) |
| Universal Viewer `7 × 11` matrix | `0` | `65 s` | `77/77` PASS (Unicode, redaction, formula safe) |
| Read-only SQLite DB audit | `0` | `28 s` | `33/33` `ok`, `0` FK errors |
| Frozen OpenAPI parameter-free GET probes | `0` | `158 s` | `462/470` OK (`3` expected `422`, `4` cold timeouts, `1` offline Supabase `500`) |
| Edge Playwright vs frozen `TRINETRA.exe` | `0` | `98 s` | `20/20` pages + `7/7` viewports PASS (`0` page errors, `0` overflows) |
| Protected artifacts SHA-256 (post-run) | `0` | — | **`9/9` MATCH** |
| Phase 9.19.5 release SHA-256 (post-run) | `0` | — | **`8/8` MATCH** |
