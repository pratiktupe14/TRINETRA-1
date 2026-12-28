# 20 — CyberHeal Integration Report
`cyberheal_bridge.py` emits deduplicated advisory evidence packets targeting existing `ThreatIntelAgent` context (zero duplicate agents created).
- `remediation_authorized = False`
- `host_execution_enabled = False`
- `automatic_patching_enabled = False`
- `guardian_required = True`
- Stored in isolated `trinetra_vuln_v3.sqlite` (`vi_cyberheal_bridge_events`); protected `cyberheal.db` untouched.
- See [32_cyberheal_vulnerability_integration.svg](../diagrams/32_cyberheal_vulnerability_integration.svg).
