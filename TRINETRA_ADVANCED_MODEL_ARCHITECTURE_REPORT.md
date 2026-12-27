# TRINETRA — Multi-Dataset Feature & Advanced World Model Architecture Report (Phase 6.0)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Hardware Target:** `8` physical / `12` logical Intel x86 CPU cores, `15.71 GB` RAM (`3.65 GB` free), CPU-only PyTorch (`2.14.0+cpu`, `CUDA_AVAILABLE=False`)  

> [!IMPORTANT]
> **Contract Preservation Invariant:** All Phase 6 architectures are isolated **research candidates**. The active `280-D` `StateResidualDynamicsModel`, `Candidate C`, and the `31-D`/`65-D` Native Argus NetFlow contract remain strictly unmodified, and incompatible NetFlow columns are **never** forced into the `280-D` schema.

---

## 1. Multi-Dataset Versioned Feature Architecture (`Schema v2.0.0-Research` Proposal)

To cure cross-dataset preprocessing divergence (`RC-01`, `RC-06`, `RC-07`) while preserving `v1.0.0` contracts intact:

1. **Domain-Specific Input Encoders (Zero Cross-Schema Polluting):**
   - **CIC/PCAP Encoder (`280-D` `v1.0.0`):** Preserves the `5` canonical groups (`150 + 48 + 66 + 6 + 10`) unchanged.
   - **Argus NetFlow Encoder (`65-D` `30s` / `31-D` flow):** Connects solely through a dataset-specific adapter layer (`Linear(D_domain, d_shared)`) into a shared temporal latent space $\mathbb{R}^{128}$ rather than zero-padding `280-D`.
2. **Symmetric Signed Log-Compress Transform (`symlog`) Prior to Standardization:**
   - Replace raw linear `StandardScaler` on heavy-tailed byte/IAT counters (`scale` spanning `5.71e-4` to `1.184e8`) with monotonic $\tilde{x} = \text{sign}(x)\ln(1 + |x|)$ before Protocol-A/Train-only `StandardScaler`. Eliminates $10^8$ outlier leverage while preserving sign for `*_trend` and `*_delta` columns.
3. **Explicit Missingness Masks, Provenance & Reliability Indicators (`[x_norm, mask_obs, dom_meta]`):**
   - Append binary observability mask $m \in \{0, 1\}^{F}$ distinguishing measured zeros (`1`) from unavailable columns (`0`, e.g., CIC-2017 `src_port`, `pkt_len_skew`, inferred protocol).
   - Add collector provenance metadata (`flow_order_index` vs `reconstructed_12h_wallclock` vs `argus_microsecond`, plus `aggregation_interval_s` $\Delta t_{\text{bin}} \in \{0, 30, \dots\}$) so models condition on sampling cadence.

---

## 2. Evaluation of Existing Implemented Architectures (`105,645` CIC-IDS2017 Pairs)

| Architecture (Implemented) | Params | Z-MAE | Z-MSE | Gain vs Pers | Latency P50 / P99 | Verdict for Phase 6 |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `StateResidualDynamicsModel` (`best_model.pt`) | `143,816` | `0.293729` | `1.303554` | `-2.96%` | `0.764 / 2.086 ms` | **Retire from research tuning:** Single-step MLP reads only `x[:, -1, :]`; `LayerNorm` on raw features erases magnitude sensitivity (`risk = 0.022–0.090`). |
| `TemporalContextResidualModel` (`Candidate C P2.3`) | `195,912` | **`0.235423`** | `1.041171` | **`+17.48%`** | `1.318 / 3.008 ms` | **Strong static-group baseline:** Best 1-step group disentanglement, but ignores $T > 1$ sequence history and degrades `-3.04%` to `-24.64%` on `CSE-2018 30sBins`. |
| `GRUDynamicsWorldModel` (`P2.1`) | `291,912` | `0.243309` | `1.068122` | `+14.71%` | `0.536 / 1.974 ms` | **Viable recurrent baseline:** Native `[N, T, D]` temporal memory (`T=5`), actually *2.4x faster* P50 than `Candidate C`; held back pre-F276 clamp & uncalibrated Huber loss. |
| `GRUAttentionDynamicsWorldModel` (`P2.1`) | `324,936` | `0.241468` | `1.070616` | `+15.36%` | `0.711 / 1.922 ms` | **Viable baseline:** Slightly outperforms plain GRU (`0.2415` vs `0.2433`) at sub-`2ms` CPU P99; attention weights expose which past step triggered drift. |

---

## 3. Investigation of New Isolated Research Candidate Families (CPU-Feasible, No Training Run Yet)

Given our measured **CPU-only constraint (`torch 2.14.0+cpu`, `8c/12t`, `15.71 GB` RAM)**, every new candidate must operate within **`150K–450K` parameters**, `batch <= 128`, and **`< 5 ms` CPU inference latency**:

| Candidate Family | Core Inductive Bias | Forecasting & Temporal Strength | Cross-Dataset & Multi-Scale Fit | Interpretability & CPU Compatibility | Recommendation Rank |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **1. `LSTMWorldModel`** | 2-layer LSTM + cell state $c_t$ + residual head (`~330K` params) | Better preserves long-range slow ramp precursors (`180–300s`) than plain GRU | Moderate; still sensitive to window cadence shifts unless $\Delta t_{\text{bin}}$ conditioned | Standard PyTorch C++ MKLDNN/oneDNN fast (`~1–2 ms` CPU); low structural explainability | **Rank 3** (Benchmark vs GRU) |
| **2. `DilatedTCNWorldModel`** | Causal 1D dilated convolutions (`d = 1, 2, 4, 8`) + gated residual blocks (`~240K` params) | Parallelizable receptive field covering `T = 16–32` steps without step-by-step RNN bottlenecks | Strong multi-scale temporal hierarchy captures both micro bursts (`W=20`) and macro ramps (`30s`) | Receptive field & filter activations inspectable; fast deterministic batched CPU execution (`~1–2 ms`) | **Rank 2 (Recommended)** |
| **3. `LightweightTemporalTransformer`** | `2`-layer causal pre-LN Multi-Head Self-Attention (`d=128, 4 heads, T <= 16`, `~280K` params) | Models arbitrary non-adjacent pre-onset correlations across sequence steps | Needs explicit $\Delta\tau$ continuous positional encoding to handle `W=20` + `30s` intervals | Attention maps highlight exact historical time steps (`t-5..t`); $O(T^2)$ negligible at $T \le 16$ (`~2–4 ms` CPU) | **Rank 4 (Exploratory)** |
| **4. `MultiScaleGroupGatedTCN` (Cand C + TCN + Cadence Embedding)** | Combines Candidate C's 5-group semantic projections with dilated causal TCN over `[T, D]`, `symlog` + mask inputs, and bin-duration conditioning (`~310K` params) | Directly attacks both **feature-group specialization** (Cand C strength) and **long temporal context** (`TCN`), curing `RC-05` & `RC-08` | **Highest expected robustness** across `CIC-2017 W=20`, `CSE-2018 W=20`, and `30sBins` | Preserves group-level & State Delta Attribution per horizon; CPU latency est. `~1.5–3.5 ms` | **Rank 1 (Primary Architecture)** |
| **5. `ProbabilisticWorldModel` (Gaussian / Quantile Head)** | Outputs $(\hat{\mu}_{t+k}, \log\hat{\sigma}_{t+k})$ or quantile pins $(\hat{q}_{0.05}, \hat{q}_{0.50}, \hat{q}_{0.95})$ under heteroscedastic NLL | Distinguishes high-variance noisy bursts from systematic malicious shift | Directly repairs `CSE-2018` conformal under-coverage (`90.5% -> 73.3%`) via regime uncertainty | Variance head $\hat{\sigma}_{t+k}$ serves as built-in epistemic/aleatoric reliability weight | **Required Output Head** (on Rank 1/2) |
| **6. `MultiTaskForecastAndPreOnsetModel`** | Shared `MultiScaleGroupGatedTCN` trunk + Head A ($\hat{S}_{t+k}, \hat{\sigma}$), Head B (current anomaly $A_t$), Head C ($P(\text{onset} \in H \mid \le t)$ calibrated with class focal/pos weight) | Aligns latent trunk with threat precursors so rare Botnet/Infiltration signals aren't drowned out by `80–99%` benign MSE minimization | Domain-adapter input heads keep `280-D` CIC and `65-D` CTU-13 separated cleanly in trunk input while sharing sequence dynamics | Explicitly separates forecasting error, ongoing anomaly, and hazard probability (`Task 6`) | **Rank 1B (Joint Pre-Onset Track)** |

**Primary Evidence-Based Recommendation:** Advance **`MultiScaleGroupGatedTCN`** equipped with **Gaussian/Quantile Uncertainty + Multi-Task Pre-Onset Hazard Head** (`symlog` + missingness masks), benchmarked strictly head-to-head against re-trained **Masked-`symlog` `GRU`** and **`GRU+Attention`** baselines on CPU (`<= 450K` params, `< 4 ms` P99).
