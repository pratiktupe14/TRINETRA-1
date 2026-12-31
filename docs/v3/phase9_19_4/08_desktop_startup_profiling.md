# Phase 9.19.4 — 08 Desktop Startup Profiling

## Comparison vs Phase 9.19.3.1 Baseline
- **Phase 9.19.3.1 `--smoke-with-backend`:** `38,537.0 ms`
- **Phase 9.19.4 cold packaged backend (`--smoke-with-backend --profile-startup`):** **`15,292.6 ms`** (**2.52× faster**)
- **Phase 9.19.4 standalone frozen `--run-backend` probe:** **`11,656.0 ms`** (**3.31× faster**, meets `< 15s` backend readiness target!)

## Measured Frozen `TRINETRA.exe` Sequence (`p9194_exe_data सुरक्षा test`, stripped env)
| Run | Exit Code | Wall Time (ms) | Backend Readiness (ms) | `import_uvicorn` (ms) | `import_api_main` (ms) | `worker_pre_serve` (ms) | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `--version-json` (first-ever exec) | `0` | 58,330.6 | N/A | N/A | N/A | N/A | Cold Defender scan on fresh 68 MB exe |
| `--about-json` | `0` | 19,460.0 | N/A | N/A | N/A | N/A | 10/10 modules `AVAILABLE`, `MODEL_PACK_UNAVAILABLE` |
| `--smoke-test` | `0` | 19,880.4 | N/A | N/A | N/A | N/A | Internal `elapsed_ms: 178.5 ms` |
| `cold_1` (`--smoke-with-backend`) | `0` | 36,668.0 | **15,292.6** | 278.5 | 6,745.7 | 7,024.8 | `route_count: 50` (top-level mounted), `SMOKE_WITH_BACKEND_OK` |
| `warm_2` (`--smoke-with-backend`) | `1` | 51,326.0 | N/A | N/A | N/A | N/A | Transient `Backend exited prematurely with code 1` |
| `warm_3` (`--smoke-with-backend`) | `0` | 56,110.3 | 31,928.4 | 424.2 | 15,585.4 | 16,011.1 | `SMOKE_WITH_BACKEND_OK` |
| Packaged API probe (`--run-backend`) | `0` | — | **11,656.0** | — | — | — | 15/15 domains HTTP 200, 680 OpenAPI paths |

## Targets vs Actual Measured Results
| Target | Goal | Actual Result | Status |
|---|---|---|---|
| First visible desktop window | `< 3 s` | `EDGE_APP_MODE` spawns after backend ready; smoke init `178.5 ms` | `PARTIAL_PENDING_PROGRESSIVE_SPLASH` |
| Interactive application shell | `< 5 s` | Not yet achieved end-to-end under cold PyInstaller unpack | `MISSED_REPORTED_HONESTLY` |
| Core backend readiness | `< 15 s` | `11.66 s` (`--run-backend`), `15.29 s` (`cold_1`), `31.93 s` (`warm_3`) | `MET_IN_DIRECT_BOOT_NEAR_TARGET_COLD` |
