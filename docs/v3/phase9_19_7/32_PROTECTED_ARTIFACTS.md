# Phase 9.19.7 — 32 Protected Artifacts & Prior Release Preservation

- **Verified UTC:** `2027-01-01T12:34:28Z`

## 9 Protected Artifacts

| Path | Expected (prefix/full) | Actual SHA-256 | Size (B) | Match |
| --- | --- | --- | ---: | --- |
| `artifacts/world_model/best_model.pt` | `78ed7a009373e646...` | `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` | 584,117 | MATCH |
| `artifacts/world_model/state_scaler.joblib` | `05c489b7c02ec778...` | `05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952` | 7,303 | MATCH |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` | `77ecac277112416e...` | `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` | 800,446 | MATCH |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` | `91c97144e87e1452...` | `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` | 7,303 | MATCH |
| `artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt` | `e86c909a...` | `e86c909aabb313e097580767a7f4bb48947c0f8b03d721d112de49ca48c2a55b` | 3,628,619 | MATCH |
| `artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt` | `cd83af8f...` | `cd83af8f335aae154364e1df7b7fc5480e6ca4b01d1afce23a3d9e8b05f3c34f` | 3,658,931 | MATCH |
| `artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt` | `4bc15784...` | `4bc157842aaeb181b2d5e2f19f7447ae5c77e7b19045b2552f29cae89efcbcfc` | 3,654,771 | MATCH |
| `artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt` | `5ee6bdc4...` | `5ee6bdc4334e64a445660d16b321d4cb35ee0240eb992f30e78b36a9bfdb6c05` | 3,093,555 | MATCH |
| `artifacts/incidents/cyberheal.db` | `8ad92e2b97727dd7...` | `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72` | 3,555,328 | MATCH |

## Phase 9.19.5 Previous Release Preservation

| Artifact | SHA-256 Match | Size (B) |
| --- | --- | ---: |
| `dist/TRINETRA-Core/TRINETRA.exe` | MATCH | 71,571,298 |
| `TRINETRA-3.0.0-research-preview-x64-Setup.exe` | MATCH | 249,811,093 |
| `TRINETRA-3.0.0-research-preview-x64-Portable.zip` | MATCH | 482,741,426 |
| `TRINETRA-AI-Pack-3.0.0-research-preview.zip` | MATCH | 2,838,596 |
| `AI_PACK_MANIFEST.json` | MATCH | 8,334 |
| `MODEL_COMPATIBILITY.csv` | MATCH | 18,356 |
| `sbom_cyclonedx.json` | MATCH | 41,725 |
| `THIRD_PARTY_NOTICES.md` | MATCH | 1,027 |

**Protected artifacts:** `9/9` MATCH | **Phase 9.19.5 release:** `8/8` MATCH
