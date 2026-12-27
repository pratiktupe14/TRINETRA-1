# TRINETRA v2.0 — Scientific Validation & Caveats (Phase 8.1)

- **Episode Separation:** `split_by_episode_group()` stratifies held-out `episode_id`s by scenario with `episode_overlap_count == 0`.
- **Phase 7.8 Measured Result (`128` paired simulated records):** `B0 Persistence MAE: 0.05469`, `B2 State-Only MAE: 0.06649`, `B2 State+Action Ridge MAE: 0.00805` (`+85.27%` vs `B0`).
- **Key Limitation:** Paired lab records use deterministic `SIMULATED_INTERVENTION` transitions. Results do **not** constitute real-world causal proof on physical enterprise hosts. Unseen scenario-family generalization requires real authorized endpoint trials and GPU training (`H1–H3`) once disk/RAM headroom is available.
