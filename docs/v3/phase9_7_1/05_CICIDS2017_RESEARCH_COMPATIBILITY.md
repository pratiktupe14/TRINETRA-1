# 05 — CIC-IDS2017 Primary Research Reconciliation

- Raw archive confirmed read-only at `D:\TRINETRA\file\archive.zip` (`240,838,240 B`, all 8 daily `*_ISCX.csv` files). Empty directory `D:\TRINETRA\dataset\01_network_security\cic_ids2017\` was not used.
- Pre-materialized authentic **280-D** state matrix verified at `D:\TRINETRA\phase6_2_materialized\stage_a_cic2017_280d` (`283,052 × 280`, 8 sessions, `observed_frac=0.9893`, `280/280` active columns, `0` non-monotonic sessions).
- Legacy contracts preserved untouched: **78 flow features** (`src/shield_rca/telemetry/feature_schema.py`), **18 packet features**, **280-D state**, **31-D / 65-D CTU-13** native contracts.
- Zero zero-padding or synthetic packet-feature fabrication performed.
- Detection (`ROC-AUC`/`PR-AUC`/`F1`) and causal next-step forecasting (`MAE`/`RMSE`/`MASE` vs persistence) reported strictly separately.
