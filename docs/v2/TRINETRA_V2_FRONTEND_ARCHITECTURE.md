# TRINETRA v2.0 — Frontend Navigation & Architecture Plan

**Existing Baseline Preserved:** All **18** operational light-theme React 18 modules (`src/pages/*.jsx`) remain unchanged in Phase 7.0.

## Planned Navigation Groups (Not Yet Operational — Zero Fake Telemetry)

### ENDPOINT DEFENCE (`Planned: Phases 7.1, 7.2, 7.6`)
- Endpoint Overview (`7.1`)
- Device Inventory (`7.1`)
- Process Monitoring (`7.1`)
- File Integrity (`7.1`)
- Malware Protection (`7.2`)
- Quarantine Centre (`7.2`)
- Device Isolation (`7.6`)

### SELF-HEALING (`Planned: Phases 7.3, 7.5, 7.7, 7.9`)
- Autonomous Defence Centre (`7.9`)
- Network Healing (`7.3`)
- Firewall Management (`7.3`)
- Application Recovery (`7.5`)
- OS Health & Repair (`7.5`)
- Backup & Recovery (`7.7`)

### CODE SECURITY (`Planned: Phase 7.4`)
- Repository Integration (`7.4`)
- Code Security Analysis (`7.4`)
- Dependency Security (`7.4`)
- Patch Generator (`7.4`)
- Patch Review (`7.4`)
- Security Test Results (`7.4`)

### PREDICTIVE INTELLIGENCE (`v1.0 Active + Planned: Phase 7.8`)
- Existing World Model dashboard (`v1.0 Active`)
- Endpoint State Intelligence (`Planned: 7.1`)
- Future Cyber Digital Twin (`Planned: 7.8`)
- Future Counterfactual Response Analysis (`Planned: 7.8`)

## Integration Rules
- Reuse existing `AppShell`, light-theme Tailwind palette (`#f8fafc`), `CommandPalette`, and operator-token auth modal.
- Only render live operational views once the corresponding backend endpoints exist; label unavailable capabilities clearly as `PLANNED` or `UNSUPPORTED`.
