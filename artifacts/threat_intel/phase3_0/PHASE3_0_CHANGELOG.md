# TRINETRA Phase 3.0: Changelog

## Added
- `src/shield_rca/threat_intel/signals.py`: Formal evidence models and adapters for Signals A through F.
- `src/shield_rca/threat_intel/ioc_store.py`: Local, offline-first threat indicator repository with CIDR matching and TTL.
- `src/shield_rca/threat_intel/asset_store.py`: Asset registry with operational roles, criticality ratings, and scheduled maintenance windows.
- `src/shield_rca/threat_intel/engine.py`: Central `MultiSignalCorrelationEngine` implementing multi-signal evidence aggregation.
- `src/shield_rca/threat_intel/cyberheal_bridge.py`: Controlled, safe bridge routing threat assessments to CyberHeal with human-in-the-loop gates.
- `configs/api/correlation_routes.py`: 6 FastAPI endpoints for event correlation, on-demand analysis, and telemetry querying.
- `src/components/ThreatIntelligenceView.jsx`: Interactive React dashboard visualizing 6-signal breakdown, timeline, and cases.
- `tests/test_threat_intel_correlation.py`: Comprehensive test suite with 16 unit and security tests.
- `scripts/run_phase3_0_ablation_evaluation.py`: Automated reproducible ablation script.
