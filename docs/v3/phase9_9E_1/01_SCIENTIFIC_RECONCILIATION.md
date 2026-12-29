# Phase 9.9E.1 — Scientific Reconciliation of Phase 9.9E

- **Status:** Independent audit complete (`2754.84 ms`). Historical Phase 9.9E reports preserved unchanged.
- **Evidence verified read-only:** Parquet `2983 rows`, SQLite `integrity_check = ok`, table counts `{"pe_warnings": 120, "pe_episodes": 2, "pe_calibration": 1, "pe_twin_snapshots": 1, "pe_advisories": 1, "pe_audit_log": 1}`.
- **Headline corrections:**
  1. **28-step lead vs K=10:** `ep_fri_002` (`start=2253`) warning was issued at step `2225` targeting `[2226, 2235]` — missing onset by `18` steps. It was counted early in 9.9E **only** because `pre_onset_window=30 > K=10`. Under strict `K=10` horizon matching, `ep_fri_001` and `ep_fri_002` had **`0/2` pre-onset recall** (`2/2` detected during attack).
  2. **55 unmatched warnings reconciled exactly:** Out of `251` deduplicated warnings (`cooldown=5`), under `tol=30`: `1` matched pre-onset + `1` matched during attack + `194` inside-attack duplicates + **`3` benign pre-window duplicates + `52` benign outside pre-window = `55` exact unmatched benign warnings** (`18.44 / 1,000 windows`).
  3. **835,240 conformal evaluation units:** Mathematically proven to be **`2,983 windows × 280 feature dims = 835,240` flattened feature-horizon cells**, NOT independent windows (`~119` non-overlapping length-25 blocks).
  4. **Forecasting classification revised:** `F3` (in-domain `Wed`/`Thu`) vs `F1` (shifted `Fri-DDos` & external `CSE18`) -> conservative overall **`F2`**.
