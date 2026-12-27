# TRINETRA v2.0 — Scientific Results & Experimental Scope

All figures below come directly from verified Phase 6.x–8.1 evaluation artifacts. Research-only candidates remain unpromoted (`0/25` promoted).

## 1. Audited Real Network Traffic Corpus (`39,040,445` flows)

| Dataset | Raw Flows | Materialized Domain | Rows | Cadence | Hazard Labels |
|---|---:|---|---:|---|---|
| CIC-IDS2017 | 2,830,743 | Domain A (`280-D`) | 283,052 | 10-flow sliding windows | N/A |
| CSE-CIC-IDS2018 | 16,233,002 | Domain A (`280-D`) | 10,569 | 30s uniform bins | 30s, 60s, 120s, 300s |
| CTU-13 (13 scenarios) | 19,976,700 | Domain B (`65-D`) | 15,802 | 30s NetFlow bins | 30s, 60s, 120s, 300s |

## 2. Observational World Model & Shadow Candidate Comparisons

| Model Entry | Status | Domain | k=1 Z-MAE (vs Persistence) | Curr ROC-AUC (ECE) | Pre-Onset 300s AUC |
|---|---|---|---:|---|---:|
| Persistence | Baseline | Domain A | `0.285287` (`0.0%`) | N/A | N/A |
| `prod_world_model` | Active Frozen | Domain A | `0.293729` (`-2.96%`) | Drift Estimator | N/A |
| `cand_c_temporal_residual` | Unpromoted Shadow | CIC-17 | `0.235423` (`+17.48%`) | Failed Promo Gate | N/A |
| `G1_CalibratedBaseline_E2_D2_Platt` | Research Only | CSE-18 Unseen | `0.372651` (`-1.29%`) | `0.6175` (`0.2661`) | N/A |
| `G2_ctu13` | Research Only | CTU-13 (`65-D`) | `0.325139` (`-14.96%`) | `0.6536` (`0.0690`) | N/A |
| `G3_joint_domain_a` | Unpromoted Shadow | CSE-18 Known | `0.370587` (`-9.81%`) | `0.7006` (`0.0339`) | `0.6664` (`30s: 0.7584`) |
| `G3_ctu13` | Research Only | CTU-13 (`65-D`) | `0.321594` (`-13.71%`) | `0.6296` (`0.0701`) | `0.4914` |

## 3. Phase 7.8 Action-Conditioned World Model Benchmark (Simulated)

- **Evaluation Dataset:** `128` paired simulated experience records (stratified episode-grouped split, `0` episode overlap).
- **B0 Persistence MAE:** `0.05469`
- **B2 State-Only MAE:** `0.06649`
- **B2 State+Action Ridge MAE:** `0.00805`
- **Reported Error Reduction vs. B0 Persistence:** **`85.27%`**

> **Mandatory Disclosure:** This `85.27%` figure measures next-state trajectory **MAE reduction on deterministic simulated transitions**. It is **not** attack detection accuracy, **not** zero-day forecasting accuracy, and **not** real-world enterprise remediation effectiveness.

## 4. Deferred Neural Training

GPU neural action-conditioned candidates (`H1–H3`) remain **`DEFERRED`** because host `C:` free space (`7.37 GB` at Phase 8.1 audit) was below the enforced `15 GB` RTX 3050 training safety gate.

## 5. Controlled Recovery & Integration Benchmarks

| Subsystem | Verified Measurement |
|---|---|
| Phase 7.4 AST SAST scan | `296.81 ms` (`0.123 MB` peak heap) |
| Phase 7.5 OS health diagnostics | `5042.95 ms` (`0.34 MB` peak heap) |
| Phase 7.6 Containment provider discovery | `0.59 ms` (`0.24 MB` peak heap) |
| Phase 7.7 Backup / restore fixture | `89.42 ms` / `36.73 ms` (`0.134 MB` peak heap) |
| Phase 7.8 Paired lab evaluation | `303.24 ms` (`0.953 MB` peak heap) |
| Phase 7.9 Scenarios `A–N` (`14/14` matched) | `0.062 MB` peak heap |
| Phase 8.0 Full isolated `pytest -q` | `633 passed, 0 failed, 0 skipped` (`228.79s`) |
| Phase 8.0 Frontend `npm run build` | `1,676` modules, `0` errors |
