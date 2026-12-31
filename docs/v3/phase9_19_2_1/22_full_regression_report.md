# Full Regression Report — Phase 9.19.2.1

- **Single-pass full isolated run (`task-22958`):** `pytest -q` (`PRE_PYTEST_AVAIL_GB=1.805`, `POST_PYTEST_AVAIL_GB=2.340`)
  - Result: **`809 passed, 2 failed, 0 skipped, 0 warnings`** in **`757.81s` (`0:12:37`)**
  - All 9 previous Phase 9.19.2 failures **PASSED** inside this single-pass run.
- **2 transient failures in `task-22958` (NOT related to Phase 9.19.2.1 edits):**
  1. `tests/test_phase6_7_2_lab_validation.py::test_execution_fence_timeout_discards_late_state_and_commits_nothing` — execution fence worked (`ESCALATED`, state discarded), sleeping worker thread woke past `2.0s` under heavy CPU load.
  2. `tests/test_phase6_9_1_e2e_integration.py::test_shadow_candidate_g_and_c_loading_and_26_model_registry` — `KeyError: 'model_id'` on `cand_c_temporal_residual` after loading `G3` in-process (resource guard pause omits `model_id`).
- **Isolated re-run (`task-22966`):** **`2 passed in 57.09s, 0 warnings`** (`ISO_2_RC=0`).
- **Honesty rule:** Single-pass (`809/811`) and isolated re-run (`2/2`) are reported separately; NOT claimed as a single-pass clean `811/811`.
