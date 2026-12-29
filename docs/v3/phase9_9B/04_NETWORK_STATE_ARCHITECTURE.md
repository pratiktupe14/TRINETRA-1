# 04 — Network State Architecture (`S_t ∈ R^280`)
Source: `src/shield_rca/network_state/state_schema.py` v1.0.0.
- Continuous traffic (`30×5 = 150`)
- TCP flags (`12×4 = 48`)
- Shape/auxiliary (`33×2 = 66`)
- Endpoint derived (`6`)
- Macro indicators (`10`)
Total = `280`, zero future leakage, zero label inclusion.
