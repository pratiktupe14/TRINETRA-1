# Latency & Resource Benchmarks

| Records | Ridge K=1 (ms) | Throughput (rec/s) |
| --- | --- | --- |
| 100 | 0.985 | 101491.9 |
| 1000 | 2.205 | 453411.9 |
| 10000 | 14.147 | 706863.6 |

- **Total Phase 9.9E validation runtime:** `7102.58 ms`
- **Peak RSS memory:** `925.99 MB`
- **Execution device:** CPU-only (RTX 3050 GPU training gated as `BLOCKED_RESOURCE` due to C:/RAM headroom).
