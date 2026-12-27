# TRINETRA — Research Limitations & Future Roadmap (Phase 5.4)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Phase Reference:** Phase 5.3 / Phase 5.4 Empirical Scientific Audit  

> [!IMPORTANT]
> **Distinguishing Resolved Engineering Defects from Fundamental Research Constraints**
> Every software defect flagged in Phase 5.2 (`WS` auth under local token, `HTTP 410` expiry consistency, `ActionSafety.GUARDED` + stage aliases, launcher dataset detection, and Demo E crash/reconnect recovery) is **RESOLVED AND VERIFIED**. The constraints below are genuine scientific properties of the frozen models (`best_model.pt`, `Candidate C`) and passive NetFlow datasets across `39,040,445` audited flows.

---

## 1. Documented Scientific & Operational Limitations

1. **Primary Checkpoint Unscaled Input Sensitivity (`best_model.pt` vs. `state_scaler.joblib`):**
   - `artifacts/world_model/best_model.pt` (`143,816` params) was trained on synthetic unit-scale states (`mean ~ 0, std ~ 1`), whereas `PredictiveService` passes raw physical `280-D` traffic states (`bytes ~ 1e6`). Production vs. Candidate C `state_scaler.joblib` diverges by `max_mean_diff = 118,100,000.0` (`1.181e8`).
   - **Observed effect:** On real raw CIC-IDS2017/2018 attack slices (`SCEN-01..08`, `Demo A`, `Demo B`), `best_model.pt` emits compressed raw risk (`0.0543–0.1296`, `NO_TRIGGER` standalone), functioning cleanly as a conservative frozen baseline until next-generation models undergo governed promotion.
2. **Why `Candidate C` (`TemporalContextResidualModel`) Remains `UNPROMOTED`:**
   - Despite beating Production `+19.85%` in Z-MAE (`0.235423` vs `0.293729`, `p_Holm = 0.0150`) and beating Persistence `+17.48%` on `CIC-IDS2017` (`Proto A`) and `+22.56%` (`Proto C`), Candidate C **failed promotion gates** on downstream Protocol C detection:
     - `Botnet` `ROC-AUC = 0.560414` (required `>= 0.70`) and `FPR = 0.014218` (limit `<= 0.0100`).
     - `Infiltration` severe class imbalance (`36` rows in `288,602`) yields `0.7951` ROC-AUC but `4.12%` precision (`92.7%–97.2%` false discovery rate).
3. **Cadence Shift Degradation (`CSE-CIC-IDS2018_30sBins`):**
   - While Candidate C transfers zero-shot on matching `20`-flow windows (`CROSS_2017_TO_2018_WIN20` pre-onset transition `+8.82%` vs persistence), re-aggregating traffic into coarse **30-second time bins (`CSE-CIC-IDS2018_30sBins`)** causes Z-MAE degradation (`4.464247` vs Persistence `4.332467`, **`-3.04%`** on `k=1` Known; **`-24.64%`** on `k=5` Unseen).
4. **Partial Known-Family Pre-Onset Signal vs. Zero Recall on Unseen Families (`H=300s`):**
   - `CSE-CIC-IDS2018 Known_Test_Days` (`F_CandC_WM_ExAnte_Drift`): warned **`3 / 7` (`42.86%`)** pre-onset (`HOIC 90s`, `Brute Force-XSS 120s`, `LOIC-UDP 150s`), at elevated false warnings (`24.52–46.81 FW/1k`, `2.91/hr`; calibrated reduces to `1.49/1k` = `0.18/hr`).
   - `CSE-CIC-IDS2018 Unseen_Holdout_Days`: **`0 / 5`** unseen events warned (`Bot 0/1`, `Infiltration 0/4`, `ROC-AUC = 0.556715`).
   - `CTU-13_Native65D`: `G_MultiSignal` warned **`11 / 21`** Known scenarios (`Neris 180s`, `Rbot 150s`, `Virut 0/1`) vs **`0 / 3`** Unseen (`NSIS.ay 0/1`, `Sogou 0/2`).
   - **Pre-attack advance warning ($TTD < 0$) is NOT established as a general autonomous trigger.**
5. **Conformal Coverage Drop Under Covariate Shift:**
   - Validation split-conformal bounds ($\alpha=0.10$) hold on in-domain `CIC-IDS2017 Test` (`90.54%–90.98%`, dropping to `83.70%–87.29%` strictly pre-onset) but fall to **`73.34%–82.63%`** on `CSE-CIC-IDS2018` distribution shift (`post-onset MAE 4.27–4.63`).
6. **Passive Telemetry Boundary & Operational Scope:**
   - Passive NetFlow/PCAP lacks host syscall/memory visibility (`EXPLOITATION` and host `Execution`/`Persistence`/`Privilege Escalation` map to `UNKNOWN`).
   - `SAFE_MODE=True` performs in-memory virtual remediation simulation only (`real_os_mutated=false`).
   - Local environment lacks kernel `Npcap/libpcap` capture drivers (`No libpcap provider available`); live demos use PCAP/CSV/replay adapters and isolated local dataset storage.

---

## 2. Prioritized Future Research & Engineering Roadmap

| Priority | Track | Concrete Research / Engineering Action | Target Quantitative Outcome |
| :-: | :--- | :--- | :--- |
| **P1** | **Adaptive Conformal Uncertainty (ACI)** | Replace fixed split-conformal quantiles with online EWMA / Adaptive Conformal Inference updating error bounds per sensor without target labels. | Restore empirical coverage $\ge 90\%$ on `CSE-CIC-IDS2018` shift. |
| **P2** | **Cadence-Invariant Multi-Scale Training** | Train next-gen World Models jointly across `W=20`, `5s`, `15s`, and `30s` temporal windows with explicit $\Delta\tau$ scaling to cure `30sBins` regression. | Eliminate `-3.04%` to `-24.64%` persistence loss on `30s` cadence. |
| **P3** | **Scale-Aligned Preprocessed Active Model Governance** | Train and validate a new `StateResidual`/`TemporalContext` candidate conditioned cleanly on robust scaled telemetry and passing ALL `G1–G7` gates (including Botnet ROC-AUC $\ge 0.70$, Precision $\ge 0.25$, FPR $\le 0.01$). | End raw-risk compression (`0.05–0.13`) safely under formal governance. |
| **P4** | **Entity-Longitudinal Alert Budget Suppression** | Model per-subnet diurnal baselines before scoring ex-ante drift to hold false alerts under an explicit SOC budget. | Reduce `FW/hr` from `2.9–5.9` to `<= 0.5 FW/hr` at matched lead time. |
| **P5** | **Multi-Modal EDR + DNS/TLS Precursor Fusion** | Ingest optional endpoint process/auth telemetry and encrypted TLS/DNS sequence metadata for stealthy `Bot`, `Infiltration`, `NSIS.ay`, `Sogou`, and host `EXPLOITATION`. | Lift unseen pre-onset recall strictly above `0%` without sacrificing `<= 1%` FPR. |
| **P6** | **Authorized Kernel Capture & Canary Deployment** | Pair optional Npcap live tap with read-only SIEM shadowing in staging before any controlled non-simulation remediation consideration. | Safe staged graduation path preserving `Guardian` 18-check veto. |
