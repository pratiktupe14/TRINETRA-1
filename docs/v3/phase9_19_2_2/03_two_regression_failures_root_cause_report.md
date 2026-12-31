# Two Regression Failures — Root-Cause Analysis & Fixes

## 1. `tests/test_phase6_7_2_lab_validation.py::test_execution_fence_timeout_discards_late_state_and_commits_nothing`
- **Symptom:** `AssertionError: assert False` on `woke_evt.wait(timeout=2.0)` inside full suite.
- **Root Cause (proven by `started_evt` probe in `task-23010`):** `CommanderAgent.initiate_response()` runs step 1 (`diagnosis`: `Intake` + `Sentinel`) and step 2 (`threat_intel`) with the same `agent_timeout_s=0.15` **before** step 3 (`cmd.causor = _HungCausorAgent`). Under CPU load, `Sentinel` took `~0.20s`, timed out FIRST, and escalated — `_HungCausorAgent.run()` never even started!
- **Fix:** Added instant pass-through `_PassAgent` stubs for `cmd.diagnosis` and `cmd.threat_intel` and replaced fragile `time.sleep(0.40)` with a deterministic `threading.Event` (`release_evt`) released only after escalation is verified.
- **Result:** **PASSED** standalone (`50.35s`) AND **PASSED** inside full single-pass `pytest -q` (`task-23044`).

## 2. `tests/test_phase6_9_1_e2e_integration.py::test_shadow_candidate_g_and_c_loading_and_26_model_registry`
- **Symptom:** `KeyError: 'model_id'` on `res_cand_c`.
- **Root Cause:** `ShadowIntelligenceService._evaluate_microbatch_same_domain()` returned `PAUSED_RESOURCE_GUARD` without `model_id` or `safe_mode_enforced` keys when RAM briefly dipped `< 0.40 GB` after loading `G3_joint_domain_a`.
- **Fix:** Added `"model_id": first.get("model_override_id")` and `"safe_mode_enforced": True` to the `PAUSED_RESOURCE_GUARD` response (production threshold `min_free_ram_gb = 0.40` unchanged!). Added deterministic unit test `test_paused_resource_guard_includes_model_id_and_safe_mode` and explicit `_model_cache.clear()` + `gc.collect()` between `G3` and `cand_c`.
- **Result:** **PASSED** inside full single-pass `pytest -q` (`task-23044`).
