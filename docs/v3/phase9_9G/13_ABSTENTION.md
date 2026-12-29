# Selective Prediction & Abstention

| Packet | Status | Distribution | Rationale |
| --- | --- | --- | --- |
| dpkt_2f4a651b807a | OBSERVE | IN_DISTRIBUTION | Within nominal uncertainty; continue passive observation. |
| dpkt_4b9415ea86a7 | ABSTAINED | SEVERE_SHIFT | Distribution status=SEVERE_SHIFT; human review required. |
| dpkt_f18e8f7b091f | ABSTAINED | IN_DISTRIBUTION | Prediction expired; refusing stale advisory. |
| dpkt_471ddfc0f2e8 | GUARDIAN_REQUIRED | IN_DISTRIBUTION | Elevated risk estimate; Guardian policy review mandatory before any action. |
