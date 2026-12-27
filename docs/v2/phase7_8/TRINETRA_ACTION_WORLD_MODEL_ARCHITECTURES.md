# TRINETRA v2.0 — Action World Model Architectures (Phase 7.8)

- **B0 (Persistence):** Predicts post-state equals initial state.
- **B2-State-Only (Ablation):** Closed-form Ridge residual without action one-hot encoding.
- **B2-State+Action (Classical):** Closed-form Ridge residual conditioned on typed state + action one-hot encoding.
- **H1/H2/H3 (GPU Neural Candidates):** Honestly deferred under RTX 3050 resource safety gate (`C_FREE = 2.48 GB < 15 GB`, `FreeRAM = 1.85 GB < 4 GB`).
