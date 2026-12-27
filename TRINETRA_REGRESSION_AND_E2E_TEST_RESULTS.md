# TRINETRA Regression & End-to-End Test Results (Phase 6.9.1)

## 1. Full Isolated Pytest Regression Suite
- **Command**: `D:\TRINETRA\TRINETRA-main\.venv\Scripts\python.exe -m pytest -q` (run with isolated temp `TRINETRA_DB_PATH`, `TRINETRA_INCIDENT_STORE_JSON`, `TRINETRA_RLM_PATH`, `TRINETRA_EXPERIENCE_STORE_PATH`, `TRINETRA_RECOMMENDATION_REGISTRY_PATH`, `TRINETRA_SHADOW_DB_PATH`, `TRINETRA_OPERATOR_TOKEN_PATH`, and `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`).
- **Measured Result**: **564 passed**, **0 failed**, **0 skipped** in **142.94s** (`tests/test_real_data_benchmark.py` emitted 42 standard Ridge singular-matrix UserWarnings; zero test failures).
- **New Phase 6.9.1 Tests**: `tests/test_phase6_9_1_e2e_integration.py` (5 comprehensive integration tests covering SQLite DB fixes/restart recovery, CommanderAgent I/O refs + RLM tracking, `HISTORICAL_DATASET` experience precedence + `INITIAL_ACCESS` stage mapping, `Candidate G3_joint_domain_a` + `cand_c_temporal_residual` shadow loading & 26/26 registry, and unified observability/webhook endpoints).

## 2. Controlled Defensive Security Scenarios (20/20 Passed)
- **Script**: `scripts/run_phase6_9_1_scenarios_and_bench.py`
- **Results JSON**: [`TRINETRA_CONTROLLED_SECURITY_SCENARIO_RESULTS.json`](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_CONTROLLED_SECURITY_SCENARIO_RESULTS.json)
- **Summary**: **20/20 passed**, **0 failed**, **0 host firewall modifications**, `SAFE_MODE=True` enforced, `audit_chain_valid=True`, `sqlite_integrity_ok=True`, covering Normal benign replay, Unknown host block, Conflicting/insufficient evidence block, Critical infra block, PortScan correlation, Human approval SHA-256 execution, DDoS auto-trigger, Botnet/C2 RLM governance, PCAP/State 280-D API, Native 31-D Argus NetFlow separation, Detached Candidate G3 + C inference, OOD IPv6/UDP abstention, Experimental model block, Broad CIDR/injection refusal, Disposable `127.0.0.1` loopback lab verification + rollback, Human rejection + RLM capture, Approval revocation + stale resumption fencing, Slow-agent timeout fail-closed escalation, Verification failure auto-rollback, and Restart recovery.

## 3. Production Build, Launcher Preflight & Playwright Browser Suite
- **Frontend Production Build**: `npm run build` (`vite build`) — **1,619 modules transformed** in 13.69s, **0 build errors**.
- **Launcher Preflight**: `cmd /c "START_TRINETRA.bat -CheckOnly"` exited `0` (`DB_OK version=2 incidents=257 tables=12 chain_valid=True`, all 4 core checkpoints bit-identical, ports `8000` & `5173` available).
- **Playwright Authenticated Browser Validation**: `18/18` modules visited, `18` screenshots captured under `artifacts/phase6_9_1_screenshots/` (+ `05b_world_model_candidate_g.png`), `0` console errors, `0` page errors, `0` API HTTP >= 400 responses.
