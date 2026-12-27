# TRINETRA Phase 3.2: Threat Intelligence Reformed Provenance Report

**Target Status:** Threat Intel Reformed as Forensic Context Provider  
**Auditor Protocol:** Cold-start evaluation without post-hoc test IOCs.

---

## 1. Reformed Policy

1. **Elimination of Test-Set Oracle Lookups:**
   - All evaluation scripts extract observable IPs directly from network flow headers.
   - Zero lookups are conditioned on ground truth labels y_true.
2. **Provenance Documentation:**
   - Every IOC record requires explicit source attribution, ingestion timestamp, confidence, and expiration TTL.
3. **Decoupled from Autonomous Containment:**
   - Threat intelligence matches elevate investigation priority and enrich SIEM alerts, but cannot unilaterally trigger firewall block rules without behavioral confirmation.
