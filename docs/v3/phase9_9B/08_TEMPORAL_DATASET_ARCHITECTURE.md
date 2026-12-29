# 08 — Temporal Dataset Architecture
Implemented lazy non-materializing `(session_id, input_end_idx, target_idx)` index builder in `src/shield_rca/v3/predictive_world_model/temporal_engine.py`. Zero cross-session windows, zero duplicate array materialization.
