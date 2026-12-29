# CyberHeal AI Advisory Integration

> TRINETRA v3.0 — Phase 9.7 | Measured `2026-12-29T09:43:54Z` | `SAFE_MODE=True` | `SHADOW_RESEARCH_DISABLED` default

{
  "advisory_id": "aiadv_3e0d0932bf44",
  "model_id": "M4_PCA_Reconstruction",
  "domain": "NETWORK",
  "severity": "MEDIUM",
  "guardian_required": true,
  "remediation_authorized": false,
  "host_execution_enabled": false,
  "production_model_modified": false,
  "explanation": {
    "model_id": "M4_PCA_Reconstruction",
    "top_contributions": [
      {
        "feature": "pkts_per_sec",
        "observed": 1.2232,
        "error": 3.5351,
        "share": 0.5153
      },
      {
        "feature": "log_dur",
        "observed": -0.3749,
        "error": 1.3806,
        "share": 0.2012
      },
      {
        "feature": "bytes_per_sec",
        "observed": 10.0,
        "error": 1.0712,
        "share": 0.1562
      },
      {
        "feature": "is_udp",
        "observed": 0.0,
        "error": 0.303,
        "share": 0.0442
      },
      {
        "feature": "log_bytes",
        "observed": 0.63,
        "error": 0.2629,
        "share": 0.0383
      }
    ],
    "causality_claimed": false,
    "benign_alternatives": [
      "Routine burst or batch job",
      "Benign configuration change",
      "Dataset shift"
    ],
    "limitations": "Feature attribution indicates statistical reconstruction residual, not root-cause proof."
  },
  "created_at": "2026-12-29T09:43:53Z"
}
