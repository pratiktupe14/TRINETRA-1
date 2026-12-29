# 01 — Architecture Audit (Phase 9.9B)
Traced exact pipeline from `feature_schema.py` (`78` canonical flow features) → `state_schema.py` (`280-D` deterministic state: `150+48+66+6+10`) → `phase6_2_materialized` memmaps → lazy session-isolated temporal indexing (`predictive_world_model`).
