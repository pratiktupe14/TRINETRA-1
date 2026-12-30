# Safety Invariants & Explainable Risk

- `HOST_DISABLED` can NEVER be overridden by Guardian approvals (`EP49`).
- Predicted-only evidence cannot authorize containment (`EP39`).
- Heuristic endpoint risk is explicitly flagged `is_calibrated_probability=False` (`EP48`).
- False-positive workflow never modifies real AV exclusions (`EP41`).
