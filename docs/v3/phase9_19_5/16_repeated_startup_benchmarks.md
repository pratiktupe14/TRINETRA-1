# Phase 9.19.5 — 16 Repeated Startup Benchmarks (40 Runs, 0 Failures)

Full per-attempt JSON saved to `docs/v3/phase9_19_5/startup_reliability_40_runs_9195.json`.

**Result:** **`40 / 40` attempts succeeded (`total_failures = 0`, `orphans_max = 0`, `port_freed = True` on all 5/5 backend restarts).**
**`DESKTOP_STARTUP_STABLE = TRUE`**

| Benchmark Suite | Attempts | Failures | Min (ms) | Median (ms) | p95 (ms) | Max (ms) | Max Orphans |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cold start (`--version-json`) | 5 | **0** | 6,650.9 | 12,285.4 | 25,356.2 | 25,356.2 | 0 |
| Sequential warm start (`--smoke-test`) | 20 | **0** | 10,421.3 | 13,168.5 | 25,331.1 | 27,092.7 | 0 |
| Repeated open-close cycles | 10 | **0** | — | — | — | — | 0 |
| Controlled backend restarts (`--smoke-with-backend`) | 5 | **0** | **8,402.0** | **10,655.0** | **11,465.9** | **11,465.9** | 0 |

## Individual Backend Restart Measurements
| Restart | Exit Code | Backend Readiness (ms) | Port Freed | Orphans |
|---|---:|---:|---|---:|
| 1 / 5 | `0` | 11,465.9 | `True` | 0 |
| 2 / 5 | `0` | 9,154.6 | `True` | 0 |
| 3 / 5 | `0` | 8,402.0 | `True` | 0 |
| 4 / 5 | `0` | 10,663.0 | `True` | 0 |
| 5 / 5 | `0` | 10,655.0 | `True` | 0 |

**Target check:** Core backend readiness (`< 15,000 ms`) was **MET on 5/5 restarts** (median `10,655.0 ms` — **3.62× faster** than Phase 9.19.3.1's `38,537.0 ms`!). First visible window `< 3 s` / interactive shell `< 5 s` remain pending future PEP 562 lazy imports & splash screen.
