# TRINETRA v3.0 — Phase 9.3 Architecture & Integration

**Branch:** `develop-v3` (starting commit `c99064d`)  
**Safety Posture:** `SAFE_MODE=True` · `HOST_DISABLED` · `DESIGN_ONLY_DISABLED`  

## 1. Backend Package (`src/shield_rca/v3/detection_engineering/`)

| Module | Responsibility |
| --- | --- |
| `models.py` | Unified Pydantic models (`RuleFormat`, `RuleSeverity`, `AlertState`, `ALLOWED_ALERT_TRANSITIONS`, `ReplayEvent`). |
| `repository.py` | Isolated SQLite WAL DB (`trinetra_detection_v3.sqlite`) with explicit `try/finally: con.close()` handle safety. |
| `sigma_engine.py` | Extracted SigmaHQ parser (`yaml.safe_load` + `pySigma 1.5.1` `SigmaRule.from_dict()`) and safe offline event matcher. |
| `elastic_engine.py` | Read-only streaming ZIP/TOML (`tomllib`) + YARA parser from unconfirmed `.crdownload` without renaming/deleting; suppresses all `1,984` `kill_process` actions. |
| `yara_engine.py` | Real `yara-python 4.5.4` in-memory compiler + synthetic marker fixture scanner; isolates unsupported `androguard`/`cuckoo` modules. |
| `catalog_builder.py` | Idempotent multi-source catalog ingestion into SQLite (`6,124` rule files, `7,426` ATT&CK links in `10.61s`). |
| `replay_engine.py` | Harmless synthetic attack-chain + benign control offline replay (`TP/FP/FN/TN`), deterministic dedup, and YARA in-memory scan. |
| `alert_manager.py` | Fingerprint deduplication, time-bounded host/rule suppressions, and append-only transition audit trail. |
| `coverage_kg_bridge.py` | Strictly read-only cross-mapping against Phase 9.2 Knowledge Graph (`kgs_cbc15565d2`, `706` active Enterprise techniques). |
| `cyberheal_bridge.py` | Guardian-isolated advisory packets (`remediation_authorized=False`, `kill_process_suppressed=True`, zero duplicate agents). |
| `service.py` | Thread-safe service facade consumed by FastAPI. |

## 2. API Surface (`configs/api/v3_detection_routes.py`)

Mounted under `/api/v3/detection` (`+19` HTTP operations: `351 -> 370` total, `362` OpenAPI paths).
All mutating routes (`POST /catalog/rebuild`, `POST /replay/run`, `POST /yara/fixture-test`, `POST /alerts/{id}/transition`, `POST/DELETE /suppressions`, `POST /custom-rules/validate`, `POST /cyberheal/bridge`) enforce mandatory local operator token (`HTTP 401`).

## 3. Frontend Integration (`src/pages/detection_engineering/`)

`14` lazy-loaded React pages (`123 -> 137` exact total, `1,738` Vite modules transformed):
`det_overview`, `det_sources`, `det_rule_catalog`, `det_rule_detail`, `det_sigma_workbench`, `det_elastic_workbench`, `det_yara_workbench`, `det_replay_studio`, `det_alerts`, `det_alert_detail`, `det_attack_coverage`, `det_coverage_gaps`, `det_tuning_suppressions`, `det_cyberheal_bridge`.
Note: Route IDs use the `det_` prefix to avoid colliding with Phase 9.0D Data Engineering `de_*` routes.
