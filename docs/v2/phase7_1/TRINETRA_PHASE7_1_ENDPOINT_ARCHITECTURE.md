# TRINETRA Phase 7.1 — Endpoint Intelligence Architecture

**Branch:** `develop` | **Safety:** `SAFE_MODE=True` | **Mode:** Strictly Read-Only Endpoint Monitoring

- **Backend Package (`src/shield_rca/v2/endpoint/`):** `collectors.py` (`10` live collectors + `FileIntegrityMonitor` + `evaluate_system_health`), `store.py` (isolated WAL SQLite `endpoint_telemetry.db`), `encoder_anomaly.py` (`EndpointStateEncoder` + causal rolling/MAD/EWMA `EndpointAnomalyDetector`), `correlator.py` (`NetworkEndpointCorrelator`), `service.py` (`EndpointIntelligenceService`).
- **API Router (`configs/api/endpoint_routes.py`):** Mounted under `/api/v1/endpoint/*`; all mutating routes enforce `_require_operator_token` (`HTTP 401`).
- **Frontend (`src/pages/endpoint/`):** `7` new light-theme operational modules under `ENDPOINT DEFENCE` (`Endpoint Overview`, `Device Inventory`, `Process Monitoring`, `Service Health`, `File Integrity`, `Security Posture`, `Endpoint Events`).
- **Strict Separation:** Endpoint state maintains `network_280d_compatible = False`; operational `cyberheal.db` (`257` incidents) and `9/9` protected model/scaler hashes remain untouched.
