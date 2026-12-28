# TRINETRA v3.0 — Safety & Governance Policy

## Execution Levels

- **LEVEL 0:** Read-only observation (active on physical host).
- **LEVEL 1:** Advisory recommendations (active).
- **LEVEL 2:** Simulation and disposable application fixtures (active).
- **LEVEL 3:** Explicitly approved isolated laboratory actions (planned VM labs).
- **LEVEL 4:** Restricted future production autonomy (`DESIGN_ONLY_DISABLED`).

## Verified Safety Invariants in Existing Code

- `SAFE_MODE` enforced (`is_safe_mode_enforced()` in `src/shield_rca/langgraph_core.py` and `CYBERHEAL_SAFE_MODE`/`SAFE_MODE` in `src/shield_rca/safe_remediation.py`).
- Physical-host writes remain disabled (`HOST_DISABLED` / `HOST_EXECUTION_DISABLED=True` target policy, `AUTONOMOUS_PRODUCTION_REMEDIATION=False` target policy).
- Prohibited on physical host: firewall writes, malware deletion/quarantine, real device isolation, production source patching, registry edits, SFC/DISM repairs, automatic software installation, and network config edits.
- Required from the **first** relevant phase: explicit endpoint ownership, human approvals, least privilege, provider auth, action scope limits, emergency stop, rollback, independent verification, hash-chained audit trails, fail-closed handling, expiry/revocation, idempotency, privacy minimization, and OOD abstention.
- Experimental ML predictions may **never** independently authorize remediation.
