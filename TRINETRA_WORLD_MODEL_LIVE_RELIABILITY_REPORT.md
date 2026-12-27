# TRINETRA Phase 6.6.1 — World Model Live Operational Reliability & Performance Report

**Session:** `MON-6C84784925` (`1,801.21 s`, `Wi-Fi`)  
**Benchmark File:** [TRINETRA_LONG_DURATION_RESOURCE_BENCHMARK.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_LONG_DURATION_RESOURCE_BENCHMARK.json)

---

## 1. End-to-End Throughput & Latency Benchmark

| Metric | Measured Result |
|---|---|
| Session Duration | `1,801.21 s` (`59` sampled 30s intervals) |
| Packets Received / Dropped | `100,911` / **`0`** |
| Completed Flows / 280-D Windows | `7,495` / `7,478` |
| Adapter Rate | `56.02 pps` / `31,603.58 B/s` |
| Flow Extraction Latency (`p50` / `p95`) | **`0.0353 ms`** / **`0.0578 ms`** |
| Production Inference Risk (`mean` / `max`) | `0.088967` / `0.155065` |
| Shadow Evaluations (`E1_cic17_fusion+F3_MoE`, CPU) | `4,315` stored, `0` errors (`3,163` burst-shed via queue max 64) |
| Shadow Inference Latency (`p50` / `p95` / `p99`) | **`27.8940 ms`** / **`75.9896 ms`** / **`248.2926 ms`** |
| `/api/v1/monitor/live/status` Polling Latency | Min `59.56 ms`, Peak `324.34 ms` |
| Dashboard Endpoint Timings (`overview` .. `system_health`) | `8.50 ms` (`world_model_shadow`) to `345.47 ms` (`overview`) |

![30-Minute Resource and Latency Stability](artifacts/phase6_6_1_charts/02_30min_resource_and_latency_stability.png)

---

## 2. Long-Duration Memory & CPU Stability

- **Backend RSS Growth:** `400.91 MB` (t=`30.2s`) -> `456.84 MB` (stop), **peak `456.89 MB`**, total 30-minute delta **`+55.93 MB`** with flat plateau after `t=1201s` (`455.89 -> 456.88 MB`), confirming **zero unbounded memory leak**.
- **Host Free RAM Headroom:** Stayed between **`0.88 GB`** (during `t=1201.0s` OS/network burst) and **`4.70 GB`**, ending at **`2.49 GB`** (always above the `0.40 GB` runtime guard).
- **CPU Profile:** `0.5%–73.8%` during baseline traffic, peaking briefly at `202.9%` multi-core aggregate (`t=1321.9s`) while draining the burst, then settling cleanly to `29.4%–49.3%`.

---

## 3. Reliability Verdict Across Models

1. **Infrastructure & Production Inference Stability:** Reliable. Bounded queues (`10,000` packets, `64` shadow states) kept packet loss at `0` even during a `>4,400`-flow/2.5-min burst, and memory plateaued cleanly at `456.89 MB`.
2. **Experimental Shadow Intelligence (`live_280d`):** **Not reliably calibrated for live decision-making.** Due to omitted `symlog + preprocessor_v2.json` scaling inside `ShadowIntelligenceService.evaluate_sync` plus micro-duration `bytes/s` explosions (`1.36e18`) and IPv6/UDP consumer Wi-Fi domain shift (`TRINETRA_LIVE_DOMAIN_SHIFT_ANALYSIS.md`), experimental shadow alerts fired on `95.92%` (`4,139/4,315`) of routine Wi-Fi traffic, proving they MUST remain strictly isolated from CyberHeal automation.
