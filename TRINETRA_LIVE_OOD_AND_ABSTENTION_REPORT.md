# TRINETRA Phase 6.6.3 — Live OOD, Domain Compatibility & Abstention Report

**Session:** `MON-3D07CAA2AC` (`2,903` live shadow evaluations over `1,800 s` passive Wi-Fi capture)

---

## 1. Domain Compatibility & OOD Breakdown

| Compatibility Classification | Count (`n = 2,903`) | Share (%) | Handling Policy |
|---|---:|---:|---|
| `SHIFTED_COMPATIBLE` | `1,301` | `44.82%` | Conservative confidence-capped evaluation |
| `OOD_DOMAIN_SHIFT` | `1,039` | `35.79%` | OOD flag + forced abstention (`Insufficient evidence`) |
| `UNSUPPORTED_DOMAIN` | `563` | `19.39%` | High IPv6/NAT64 or schema shift -> forced abstention |

- **Total OOD Flags:** `1,891 / 2,903` (`65.14%`)
- **Total Abstentions (`Insufficient evidence`):** `1,602 / 2,903` (`55.18%`)
- **Usable Non-Abstained Coverage:** `1,301 / 2,903` (`44.82%`)

---

## 2. Why Abstention Changed from `82.74%` (Phase 6.6.2 Diagnostic) to `55.18%` (Fresh Live)

In Phase 6.6.2, replaying the fixed `811`-state Phase 6.6.1 snapshot with aggregate session metadata (`ipv6_fraction = 0.5234`, `nat64_fraction = 0.292`) yielded `82.74%` abstention. During Phase 6.6.3's live streaming run with **per-window real `live_metadata`**, windows transitioned dynamically between mixed IPv4 (`1,076` flows = `36.84%`) and IPv6 (`1,845` flows = `63.16%`) traffic (`UNSUPPORTED_DOMAIN` = `563` high-IPv6 windows, `OOD_DOMAIN_SHIFT` = `1,039` extreme-drift windows), allowing `1,301` `SHIFTED_COMPATIBLE` windows to be scored (`mean curr_prob = 0.4207`, `std = 0.1618`, `max = 0.9182`).

---

## 3. Alert Recommendation & Statistical Separation (`n = 2,903`)

| Gate Decision | Count | Share (%) |
|---|---:|---:|
| `Insufficient evidence` (Abstained) | `1,602` | `55.18%` |
| `Observe` | `597` | `20.56%` |
| `Normal` | `354` | `12.19%` |
| `Investigate` | `296` | `10.20%` |
| `Elevated risk` | `48` | `1.65%` |
| `High-risk warning` | `6` | `0.21%` |

- **Independent Statistical Baseline (`IndependentStatisticalMonitor`):** `mean = 0.4988`, `p50 = 0.5109`, `p95 = 0.8659` (`is_calibrated_probability = False`).
- **Model vs Statistical Disagreement:** `mean = 0.2181`, `p95 = 0.3516` (`HIGH_EXPERT_DISAGREEMENT > 0.34` actively contributed to OOD abstentions).
- **Primary Abstention Triggers:** `LOW_DOMAIN_COMPATIBILITY (< 0.45)`, `CLIPPED_Z_SATURATION (1.6%–4.8% dims >= 12.0)`, `FEATURE_DISTRIBUTION_DRIFT (5.2%–16.9% dims |z| > 3)`, `CONSTANT_MASK_MISMATCH (67%–83.5% trained-constant CIC-17 dimensions active in live Wi-Fi)`, and `HIGH_EXPERT_DISAGREEMENT (> 0.34)`.
- **Scientific Restraint:** Lower warning frequency (`0.21%` vs `95.92%`) reflects proper preprocessing and OOD gating on unlabeled consumer traffic—it is **not** evidence of higher ground-truth detection precision.
