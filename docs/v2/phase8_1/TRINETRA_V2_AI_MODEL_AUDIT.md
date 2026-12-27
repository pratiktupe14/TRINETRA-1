# TRINETRA v2.0 — AI & World Model Audit (Phase 8.1)

- **Active Production Reference:** Frozen `StateResidualDynamicsModel` (`143,816` params, `280-D` Domain A).
- **Unpromoted Shadow/Research Models (`0` promoted):** Candidate `C`, `D1–D4`, `E1–E3`, `F1–F3`, statistical baseline, `G1–G3` (with diagonal Mahalanobis OOD abstention).
- **Phase 7.8 Action-Conditioned Models:** `B0` Persistence, `B2` State-Only ablation, `B2` State+Action Ridge (`MAE 0.00805` vs `B0 0.05469`, `+85.27%` on stratified episode-grouped simulated lab data).
- **Deferred Neural Candidates:** `H1–H3` (deferred due to host `C:` free storage `< 15 GB` and RAM `< 4 GB` gate).
