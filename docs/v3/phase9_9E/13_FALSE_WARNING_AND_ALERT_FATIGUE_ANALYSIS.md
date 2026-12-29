# False Warning & Alert Fatigue Analysis

Despite strong step-level ROC/PR on volumetric DDoS, unmatched false warnings remain substantial:
- `CIC17_Fri_DDos_UNTOUCHED`: `36–55` unmatched false warnings across `2,983` steps (`2` episodes).
- `CIC17_Thu_WebAttacks_UNTOUCHED`: `42–67` unmatched false warnings (`84–92` missed episodes).
- `CIC17_Wed_PREV_EVAL`: `80–100` unmatched false warnings (`17` episodes).

**Implication:** Operational alerting cannot rely on raw heuristic risk thresholds; shift-aware abstention, probability calibration, and corroboration with `OBSERVED` telemetry are mandatory.
