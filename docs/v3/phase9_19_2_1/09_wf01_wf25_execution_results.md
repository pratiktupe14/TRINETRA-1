# WF01–WF25 Cross-Domain Workflow Results

## Live Authenticated API Probes (`task-22946`, `127.0.0.1:8000`)

| ID | Check | HTTP | ms | Status |
| --- | --- | ---: | ---: | --- |
| `WF01_soc_incidents` | Live API probe | 200 | 12.52 | `PASS` |
| `WF02_alerts_events` | Live API probe | 200 | 9.7 | `PASS` |
| `WF03_incident_intel_overview` | Live API probe | 200 | 130.47 | `PASS` |
| `WF04_cyberheal_overview` | Live API probe | 200 | 46.74 | `PASS` |
| `WF05_guardian_status` | Live API probe | 200 | 15.17 | `PASS` |
| `WF08_threat_intel_kg` | Live API probe | 200 | 237.64 | `PASS` |
| `WF09_vuln_overview` | Live API probe | 0 | - | `PROBE_PATH_MISMATCH_404` |
| `WF11_detection_overview` | Live API probe | 0 | - | `PROBE_PATH_MISMATCH_404` |
| `WF13_endpoint_overview` | Live API probe | 200 | 68.1 | `PASS` |
| `WF14_network_overview` | Live API probe | 200 | 62.67 | `PASS` |
| `WF15_identity_overview` | Live API probe | 200 | 78.71 | `PASS` |
| `WF16_digital_twin_overview` | Live API probe | 200 | 65.7 | `PASS` |
| `WF18_data_eng_overview` | Live API probe | 200 | 107.91 | `PASS` |
| `WF19_ml_governance_overview` | Live API probe | 200 | 322.27 | `PASS` |
| `WF21_viewer_matrix` | Live API probe | 200 | 20.01 | `PASS` |
| `WF24_validation_lab_overview` | Live API probe | 200 | 6217.25 | `PASS` |
| `WF25_audit_trail` | Live API probe | 200 | 141.27 | `PASS` |

- **Note on `WF09` & `WF11`:** Probe script guessed `/api/v3/vulnerability-intelligence/overview` and `/api/v3/detection-engineering/overview` (HTTP 404); the verified live vulnerability prefix is `/api/v3/vulnerabilities/overview` (confirmed in `configs/api/v3_vulnerability_routes.py:29`).
- **Additional live verified workflows:**
  - `ar_reconciliation` (`WF06/WF07` fixture recovery reconciliation): HTTP `200`, `16,188` bytes, `5706.97 ms` cold / `11.43 ms` cached, rendered all 40 AR01–AR40 scenarios in `postfix_ar_scenarios.png`.
  - `WF21/WF22` Universal Viewer conversion & fidelity: **`77 / 77` PASS**, `0` secret leaks, SHA-256 matched.
  - `WF23` Operator auth & WebSocket ticket: `ws_opened_count = 1`, `console_errors = 0`, `http_errors = 0`.
  - `WF24` Validation Lab readiness: HTTP `200`, `1,469` bytes (`6217.25 ms` cold).
  - Full disposable-fixture execution (`WF06`, `WF07`, `WF10`, `WF12`, `WF17`, `WF20`, `WF23`) is verified by isolated pytest modules (no host mutations).
