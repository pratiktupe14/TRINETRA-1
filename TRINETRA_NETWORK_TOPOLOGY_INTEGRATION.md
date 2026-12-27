# TRINETRA — Network Topology Integration Report

**Backend Route:** `GET /api/v1/dashboard/topology` (`configs/api/dashboard_routes.py`)  
**Frontend Module:** `src/pages/NetworkTopologyPage.jsx`

---

## 1. Passively Observed Communication Graph Extensions

- **Timestamp Attribution (`first_seen_ts`, `last_seen_ts`):** Aggregated deterministically from observed completed flow records (`flow_start_time`, `flow_end_time`) onto every observed host node and directed protocol edge `(src_ip, dst_ip, protocol)`.
- **Observed Metrics:** Connection/flow counts, packet counts, byte volume, destination port sets (top `12`), evidence-backed `AssetContextStore` roles/criticality, `ThreatIntelStore` IOC matches, and linked `IncidentApprovalStore` cases.
- **Interactive UI Controls:**
  - Protocol filter pills (`ALL`, `TCP`, `UDP`, `ICMP`).
  - `Live flow peers only` session toggle.
  - Real-time endpoint search input (`IP / hostname / role`).
  - Zoom (`50%–220%`), drag pan, reset view, and rich Node/Edge Inspector cards displaying formatted `First Seen` & `Last Seen` timestamps.

---

## 2. Non-Inference & Passive Scope Safeguards

- Both backend JSON (`observation_scope: "PASSIVE_L3_L4_METADATA_ONLY"`, `non_inference_disclosure`) and the UI `Passive L3/L4 Observation Disclosure` banner explicitly inform operators that TRINETRA renders passively observed L3/L4 flow relationships only.
- Performs **zero** active probing (`ARP`/`ICMP` sweeps, port scans, SNMP queries) and **never guesses** device OS, hardware ownership, physical wiring, or unverified identities.
