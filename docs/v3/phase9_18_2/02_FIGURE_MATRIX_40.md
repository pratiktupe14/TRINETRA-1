# 40-Row Research Figure Requirement Matrix (18 generated / 22 NOT_GENERATED)

| ID | Requirement | Status | Source / Reason |
| --- | --- | --- | --- |
| `F01` | Dataset distribution | **GENERATED** | fig01_model_inventory |
| `F02` | Class distribution | **NOT_GENERATED** | Class-level raw arrays not cached in JSON summary |
| `F03` | Temporal partition visualization | **NOT_GENERATED** | Per-window timestamp arrays not stored in compact manifest |
| `F04` | Feature availability and variance | **NOT_GENERATED** | Per-feature variance vector not persisted in summary JSON |
| `F05` | Model architecture comparison | **GENERATED** | fig04_neural_multiseed_k1 |
| `F06` | Training and validation loss | **GENERATED** | fig15_training_curve_n1 |
| `F07` | Forecast MAE by horizon | **GENERATED** | fig02_forecast_mae_by_horizon |
| `F08` | Forecast RMSE by horizon | **NOT_GENERATED** | Covered in CSV table; dedicated RMSE chart omitted |
| `F09` | MASE comparison | **NOT_GENERATED** | Covered in CSV table; dedicated MASE chart omitted |
| `F10` | Persistence-relative improvement | **GENERATED** | fig03_persistence_skill |
| `F11` | Ridge-relative improvement | **NOT_GENERATED** | No model beats Ridge consistently across all horizons |
| `F12` | Model performance by seed | **GENERATED** | fig04_neural_multiseed_k1 |
| `F13` | Forecast confidence intervals | **NOT_GENERATED** | Block bootstrap per-horizon array not plotted separately |
| `F14` | Actual vs predicted trajectories | **NOT_GENERATED** | Raw step-by-step prediction arrays not persisted |
| `F15` | Forecast residual distribution | **NOT_GENERATED** | Raw residual vectors not persisted in manifest |
| `F16` | Cross-dataset generalization | **GENERATED** | fig07_cross_dataset_gen |
| `F17` | Distribution drift | **GENERATED** | fig08_distribution_shift_psi |
| `F18` | Early-warning ROC curves | **NOT_GENERATED** | Threshold curve points not stored (AUC summary only) |
| `F19` | Precision-recall curves | **NOT_GENERATED** | Threshold curve points not stored (PR-AUC summary only) |
| `F20` | Warning lead-time distribution | **NOT_GENERATED** | Only 2 pre-onset DDoS episodes (insufficient for hist) |
| `F21` | Episode-level detection comparison | **NOT_GENERATED** | Only 2 eligible episodes in Fri-DDoS |
| `F22` | Reliability diagram | **GENERATED** | fig09_reliability_fri_ddos |
| `F23` | Calibration before and after | **GENERATED** | fig10_calibration_synthetic |
| `F24` | Prediction interval coverage | **GENERATED** | fig11_conformal_coverage |
| `F25` | Ablation study comparison | **GENERATED** | fig06_tcn_loss_ablation |
| `F26` | Missing-data robustness | **NOT_GENERATED** | Controlled sweep not yet persisted to plotting CSV |
| `F27` | Model inference latency | **NOT_GENERATED** | CPU latency measured; separate multi-model chart omitted |
| `F28` | Model memory usage | **NOT_GENERATED** | Peak RSS measured; per-model isolation chart omitted |
| `F29` | Model parameter comparison | **GENERATED** | fig05_params_vs_duration |
| `F30` | Training duration | **GENERATED** | fig05_params_vs_duration |
| `F31` | Incremental learning performance | **GENERATED** | fig12_incremental_forgetting |
| `F32` | Forgetting assessment | **GENERATED** | fig12_incremental_forgetting |
| `F33` | Federated simulation convergence | **GENERATED** | fig13_federated_sim |
| `F34` | Intervention evidence composition | **GENERATED** | fig14_intervention_audit |
| `F35` | Verified fixture recovery comparison | **NOT_GENERATED** | Measured in Phase 9.19 LAB benchmarks JSON/CSV |
| `F36` | Rollback reliability | **NOT_GENERATED** | Measured in Phase 9.19 LAB benchmarks |
| `F37` | Governance decision outcomes | **NOT_GENERATED** | Summarized in ML/RV/LAB tables |
| `F38` | Digital twin simulation comparison | **NOT_GENERATED** | Summarized in DT/LAB tables |
| `F39` | End-to-end workflow timing | **NOT_GENERATED** | Measured in e2e_demo_trace.json |
| `F40` | Overall research limitations matrix | **NOT_GENERATED** | Tabulated in 03_FINAL_CLASSIFICATIONS.md |