# TRINETRA Phase 7.1 — Network & Endpoint Evidence Correlation Report
- **Module:** `src/shield_rca/v2/endpoint/correlator.py` (`NetworkEndpointCorrelator`)
- **Correlation Keys:** `device_id`, `pid`, `protocol`, `local_port`, `remote_ip`, `remote_port`, `observed_ts`, `fim_events`, `anomalies`.
- **Relationship Taxonomy:** Explicitly separates `OBSERVED_RELATIONSHIP` from `STATISTICAL_ASSOCIATION` (`causal_proof = False`, `remediation_authorized = False`).
- **Safety:** Endpoint anomalies never auto-authorize firewall or OS remediation.
