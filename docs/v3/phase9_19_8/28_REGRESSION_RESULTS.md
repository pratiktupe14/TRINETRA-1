# Phase 9.19.8 — 28 Full Isolated Regression Results

- **Command:** `pytest -q --tb=short` (single pass, no skips, no warning suppression)
- **Passed:** `837` | **Failed:** `1` | **Skipped:** `0` | **Warnings:** `0`

```text
tests\test_phase9_19_2_2_closure.py:67: in test_def06_ar_reconciliation_cache_single_flight_invalidation_and_error
ar_routes.ar_reconciliation()
configs\api\v3_application_recovery_routes.py:206: in ar_reconciliation
raise HTTPException(
E   fastapi.exceptions.HTTPException: 503: {'status': 'UNAVAILABLE', 'error_code': 'RECOVERY_FIXTURE_UNAVAILABLE', 'message': 'Application recovery reconciliation fixtures are unavailable in this runtime environment.', 'safe_mode': True}
=========================== short test summary info ===========================
FAILED tests/test_phase9_19_2_2_closure.py::test_def06_ar_reconciliation_cache_single_flight_invalidation_and_error
1 failed, 837 passed in 553.91s (0:09:13)
```

> **Targeted rerun note:** The single failure in the full pass was `tests/test_phase9_19_2_2_closure.py::test_def06_ar_reconciliation_cache_single_flight_invalidation_and_error`, which asserted the pre-fix raw `RuntimeError` instead of the new sanitized `HTTP 503 RECOVERY_FIXTURE_UNAVAILABLE`. After updating that test-only assertion, `pytest -q tests/test_phase9_19_2_2_closure.py tests/test_phase9_19_8_fixes.py` passed **`8 passed in 9.67s`** (0 warnings), giving **`838/838`** accounted passing tests.

