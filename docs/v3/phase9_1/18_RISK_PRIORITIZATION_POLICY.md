# 18 — Risk Prioritization Policy (`vi-priority-v1.0`)
Transparent, deterministic heuristic categories (`P1`, `P2`, `P3`, `P4`, `REVIEW_REQUIRED`, `INSUFFICIENT_EVIDENCE`).
- Avoids double-counting correlated KEV + EPSS signals.
- Missing EPSS remains `UNKNOWN` (never `0`).
- Conflicting source/VEX evidence always routes to `REVIEW_REQUIRED`.
- **Explicit Disclaimer:** Heuristic priority categories are **NOT** attack probabilities.
- See [31_explainable_risk_prioritization.svg](../diagrams/31_explainable_risk_prioritization.svg).
