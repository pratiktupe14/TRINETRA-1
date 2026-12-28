# 06 — Dataset Relationship Validation Report

| Graph Dataset | Entities | Distinct IDs | Exact Ent Dups | Same-Label Distinct | Relationships | Distinct Edges | Dangling Internal | Legitimate External |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **D3FEND (FULL)** | 824 | 824 | 0 | **10** | 43,720 | 1,430 | **0** | 0 |
| **ATT&CK (ICS + Mobile)** | 1,444 | 1,425 | 19 | **64** | 3,777 | 3,777 | **0** | 161 |

- **Key Finding:** ATT&CK shows **`19` shared STIX entity IDs** across the combined ICS + Mobile bundle (expected when shared mitigations/intrusion-sets/software appear in both matrices, kept distinguishable via `attack_domain`).
- All `161` external references in ATT&CK correspond to legitimate STIX objects (`marking-definition--`, `identity--`, `intrusion-set--`, etc.) rather than broken internal edges.
- See diagram: [22_security_knowledge_relationships.svg](../diagrams/22_security_knowledge_relationships.svg).
