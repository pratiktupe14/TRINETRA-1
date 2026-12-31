# Nine Regression Failure Investigation (Phase 9.19.2 → 9.19.2.1)

| # | Test | Phase 9.19.2 Cause | Resolution / Phase 9.19.2.1 Full-Run Outcome |
| --- | --- | --- | --- |
| 1 | `test_phase6_5_shadow_and_faults::test_shadow_service_default_disabled_and_lifecycle` | `PAUSED_RESOURCE_GUARD` (`psutil.available < 0.40 GB` under long run) | **PASSED** in both isolated (`task-22761`, 16/16) & full run (`task-22958`) |
| 2 | `test_phase6_5_shadow_and_faults::test_fault_injection_suite_17_cases` | `PAUSED_RESOURCE_GUARD` | **PASSED** in both isolated & full run |
| 3 | `test_phase6_5_shadow_and_faults::test_shadow_apis_auth_and_endpoints` | `PAUSED_RESOURCE_GUARD` | **PASSED** in both isolated & full run |
| 4 | `test_phase6_6_2_corrective_intelligence::test_preprocessor_guards_missing_order_double_transform_and_no_refit` | `PAUSED_RESOURCE_GUARD` | **PASSED** in both isolated & full run |
| 5 | `test_phase6_6_2_corrective_intelligence::test_independent_statistical_baseline_and_ipv6_ood_abstention` | `PAUSED_RESOURCE_GUARD` | **PASSED** in both isolated & full run |
| 6 | `test_phase6_6_2_corrective_intelligence::test_microbatch_queue_overload_and_production_isolation` | `PAUSED_RESOURCE_GUARD` | **PASSED** in both isolated & full run |
| 7 | `test_phase6_6_live_monitoring::test_live_280d_shadow_no_wallclock_hazard_and_prod_invariance` | `PAUSED_RESOURCE_GUARD` | **PASSED** in both isolated & full run |
| 8 | `test_phase9_5_1_hardening::test_conversion_matrix_and_report_only_honesty` | Hardcoded `63` after `md`/`yaml` grew matrix to `77` | **FIXED** (`7 * 11 == 77`, `md`=`REPORT_ONLY`) — **PASSED** in full run |
| 9 | `test_phase9_5_1_hardening::test_phase9_5_1_api_opaque_export_and_download_auth` | Hardcoded `63` | **FIXED** (`77`) — **PASSED** in full run |

- Resource threshold `min_free_ram_gb = 0.40` in `ShadowIntelligenceService` was **NOT** weakened.
