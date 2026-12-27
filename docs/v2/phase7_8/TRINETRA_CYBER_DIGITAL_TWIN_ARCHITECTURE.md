# TRINETRA v2.0 — Cyber Digital Twin Architecture

Modular Pydantic schema (`src/shield_rca/v2/action_world_model/models.py`):
- `NetworkTwinState`: `active_flows`, `anomaly_score`, `peer_reachable`
- `EndpointTwinState`: `app_healthy`, `service_available`, `config_aligned`, `file_integrity_ok`, `cpu_percent`, `ram_percent`
- `SecurityTwinState`: `contained`, `vuln_present`, `backup_verified`, `threat_confirmed`
- `OperationalContext`: `criticality`, `incident_state`, `management_channel_ok`, `authorized_scope`
- Explicit `schema_version`, `timestamp`, `provenance`, and `missing_mask`

![Action World Model Architecture](action_world_model_architecture.svg)
