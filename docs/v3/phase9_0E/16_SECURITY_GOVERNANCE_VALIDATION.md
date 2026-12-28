# 16 — Security Governance Validation

- `SAFE_MODE=True` preserved across runtime, worker, and API layers.
- Physical-host remediation remains `HOST_DISABLED`.
- Level 4 autonomy remains `DESIGN_ONLY_DISABLED`.
- Imported knowledge records (D3FEND, ATT&CK, CWE, CAPEC, NVD, OSV, KEV, EPSS, Vulnrichment, VEX) are strictly **advisory** and cannot trigger remediation or bypass Guardian authorization.
- EPSS explicitly carries `is_probability_estimate = true` (never treated as proof of active exploitation).
- VEX explicitly stores `product_id` (never interpreted as universal unaffected proof).
- Vulnerable code benchmarks (`code_owasp_py`, `code_juliet`) are refused with `HTTP 400` (`NO_EXECUTION`).
- Mutating job APIs enforce `X-TRINETRA-Token` / Bearer (`HTTP 401`).
- Zero AI model training/promotion, zero PostgreSQL/Docker silent install.
