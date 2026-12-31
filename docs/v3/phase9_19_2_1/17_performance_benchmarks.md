# Performance Benchmarks (Measured)

- **Production build (`npm run build`):** `1945` modules, `index-DcuQh0dv.js` `162.12 kB` (`44.70 kB` gzip), `index-5exseHxC.css` `38.59 kB` (`7.17 kB` gzip), `Charts-juHZk8Gn.js` `9.13 kB` (`3.12 kB` gzip).
- **Route transition latency (`340` routes, Playwright):** p50 **`433.0 ms`**, p95 **`536.7 ms`**, p99 **`630.4 ms`**.
- **API latency (core endpoints, live `127.0.0.1:8000`):** p50 **`68.1 ms`**, p95 **`6217.25 ms`**, max **`6217.25 ms`**.
- **`ar_reconciliation` optimization (`DEF-06`):** cold `5706.97 ms` (threadpool, non-blocking) → warm cached **`11.43 ms`** (**`499×` speedup**; eliminated >30s event-loop freeze).
