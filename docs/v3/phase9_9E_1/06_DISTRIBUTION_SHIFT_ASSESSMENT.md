# Conformal Effective Units & Distribution-Shift Assessment

## Conformal Evaluation Unit Audit
- **Prior 9.9E reported units:** `835240` (`flattened feature-horizon cells (NOT independent windows)`)
- **Exact math:** `2983 * 280 = 835240`
- **True temporal windows:** **`2983`** (`~119` non-overlapping length-25 blocks)
- **Window-level MAE conformal intervals (Fri-DDos K=1):**

```json
[
  {
    "nominal_coverage": 0.8,
    "empirical_coverage": 0.9031,
    "coverage_gap": 0.1031,
    "interval_half_width": 0.908274,
    "interval_full_width": 1.816548,
    "n_cal": 2983,
    "n_eval": 2983
  },
  {
    "nominal_coverage": 0.9,
    "empirical_coverage": 0.9588,
    "coverage_gap": 0.0588,
    "interval_half_width": 1.099481,
    "interval_full_width": 2.198962,
    "n_cal": 2983,
    "n_eval": 2983
  },
  {
    "nominal_coverage": 0.95,
    "empirical_coverage": 0.9819,
    "coverage_gap": 0.0319,
    "interval_half_width": 1.299318,
    "interval_full_width": 2.598636,
    "n_cal": 2983,
    "n_eval": 2983
  }
]
```

## Shift-Aware Abstention Recommendation
Sessions with `mean_PSI >= 0.25` vs training (`Thu-WebAttacks`, `Fri-DDos`, `CSE18`) MUST trigger `SIGNIFICANT_SHIFT` abstention flags before displaying forecast probabilities to operators.
