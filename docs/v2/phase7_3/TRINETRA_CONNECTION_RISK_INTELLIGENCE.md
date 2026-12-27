# TRINETRA Phase 7.3 — Connection Risk Intelligence
- Taxonomy: `NORMAL_OBSERVATION`, `ANOMALOUS_CONNECTION`, `SUSPICIOUS_CONNECTION`, `SUPPORTED_THREAT_EVIDENCE`, `CONFIRMED_PROVIDER_FINDING`, `INSUFFICIENT_EVIDENCE`.
- Reuses `NetworkEndpointCorrelator`; never classifies unusual port alone as confirmed malware.
