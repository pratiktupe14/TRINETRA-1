# TRINETRA v2.0 — Phase 7.8 Regression Report

- **Targeted Phase 7.8 Suite (`tests/test_phase7_8_action_world_model.py`):** **`5 passed in 27.64s`** (after fixing `split_by_episode_group()` to stratify held-out `episode_id`s by scenario with zero episode overlap).
- **Protected Artifacts:** **`9/9`** match approved manifest (`8/8` ML bit-identical to v1.0.0; `cyberheal.db` at `8ad92e2b...`).
- **Operational DB Before / After:** `DB_UNCHANGED=True` (tests, benchmark, launcher preflight, and Playwright E2E).
- **Launcher Check:** `START_TRINETRA.bat -CheckOnly` exited `0` (`incidents=257 tables=12 chain_valid=True`, ports `8000`/`5173` available).
- **Full Suite Note:** A full `629`-test run was intentionally deferred while `FreeRAM = 1.85 GB` (below the `ShadowIntelligenceService` RAM guard threshold that already caused `7` `PAUSED_RESOURCE_GUARD` results in Phase 7.7). Existing baseline integrity remains preserved and unmodified.
