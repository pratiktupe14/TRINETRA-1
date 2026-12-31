# Complete Regression Results — Phase 9.19.2.2

- **Single-pass full isolated run (`task-23044`):** `pytest -q` (`813` collected, `PRE_PYTEST_AVAIL_GB=2.626`, `POST_PYTEST_AVAIL_GB=3.054`)
- **Result:** **`806 passed, 7 failed, 0 skipped, 0 warnings`** in **`762.21s` (`0:12:42`)** (exit code `1`).
- **Both Phase 9.19.2.1 failures + both new Phase 9.19.2.2 closure tests PASSED.**
- **7 environmental/resource failures in that single-process run:**
  1. `test_phase6_5_shadow_and_faults::test_shadow_service_default_disabled_and_lifecycle` (`PAUSED_RESOURCE_GUARD`)
  2. `test_phase6_5_shadow_and_faults::test_fault_injection_suite_17_cases` (`PAUSED_RESOURCE_GUARD`)
  3. `test_phase6_5_shadow_and_faults::test_shadow_apis_auth_and_endpoints` (`PAUSED_RESOURCE_GUARD`)
  4. `test_phase6_6_2_corrective_intelligence::test_preprocessor_guards_missing_order_double_transform_and_no_refit` (`PAUSED_RESOURCE_GUARD`)
  5. `test_phase6_6_2_corrective_intelligence::test_microbatch_queue_overload_and_production_isolation` (`PAUSED_RESOURCE_GUARD`)
  6. `test_phase6_6_live_monitoring::test_live_280d_shadow_no_wallclock_hazard_and_prod_invariance` (`PAUSED_RESOURCE_GUARD`)
  7. `test_phase6_9_2_security_and_deploy_gates::test_gate_windows_launcher_checkonly_passes` (`subprocess.TimeoutExpired` after `90s`; standalone `START_TRINETRA.bat -CheckOnly` passed `CHECKONLY_RC=0` in `task-23029` in `~135s` cold).
- **Standalone verification note (reported separately, NOT merged):** All 16 shadow tests passed standalone in `task-22761`, and `START_TRINETRA.bat -CheckOnly` passed standalone in `task-23029`.
