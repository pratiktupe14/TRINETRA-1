# Phase 9.6 Scientific Reconciliation

> TRINETRA v3.0 — Phase 9.7 | Measured `2026-12-29T09:43:54Z` | `SAFE_MODE=True` | `SHADOW_RESEARCH_DISABLED` default

{
  "rows_checked": 100000,
  "exact_9col_duplicates": 0,
  "phase9_6_6col_duplicates": 1768,
  "legit_same_second_dropped_by_6col": 1768,
  "note": "Exact 9-col duplicates are identical source rows; extra 6-col collisions differ on dst_user, logon_type, or auth_orientation (legitimate distinct events)."
}

**FIXED:** `stream_lanl_auth()` now hashes all 9 CSV columns (`duplicates_ignored == 0` verified in pytest!).
