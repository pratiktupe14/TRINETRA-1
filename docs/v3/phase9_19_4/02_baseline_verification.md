# Phase 9.19.4 — 02 Baseline Verification

## Repository & Git Baseline
- **Repository:** `https://github.com/pratiktupe14/TRINETRA-1.git` (`D:\TRINETRA\TRINETRA-main`)
- **Active Branch:** `develop-v3`
- **Starting Commit:** `ad267c0ba364ce3a74facd4be2b4de2c0b8c431c` (matches expected prefix `ad267c0`)
- **Protected Branches & Tags (Verified Untouched):**
  - `main` & `develop`: `a685ddb82c821927804d087c467a82af387d9998`
  - `v1.0.0`: tag object `fce3f167a97b44f32bba9abe99d279362a754af7` → `12199be0df478a9b0d95a842de4515b618272f74`
  - `v2.0.0-rc.1`: tag object `71ec3f0fe386538fd45fd1043c594fa4e21cd787` → `651f7912ba22d3f5b3697d8295d285e1cdcb658c`
  - `v2.0.0`: tag object `cd58ca0dba67a7e8a1897f0f5e45adb485c0991a` → `a685ddb82c821927804d087c467a82af387d9998`

## Protected Artifacts (9 / 9 MATCH)
| Path | Size (Bytes) | SHA-256 | Status |
|---|---:|---|---|
| `artifacts/world_model/best_model.pt` | 584,117 | `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` | MATCH |
| `artifacts/world_model/state_scaler.joblib` | 7,303 | `05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952` | MATCH |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` | 800,446 | `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` | MATCH |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` | 7,303 | `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt` | 3,628,619 | `e86c909aabb313e097580767a7f4bb48947c0f8b03d721d112de49ca48c2a55b` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt` | 3,658,931 | `cd83af8f335aae154364e1df7b7fc5480e6ca4b01d1afce23a3d9e8b05f3c34f` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt` | 3,654,771 | `4bc157842aaeb181b2d5e2f19f7447ae5c77e7b19045b2552f29cae89efcbcfc` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt` | 3,093,555 | `5ee6bdc4334e64a445660d16b321d4cb35ee0240eb992f30e78b36a9bfdb6c05` | MATCH |
| `artifacts/incidents/cyberheal.db` | 3,555,328 | `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72` | MATCH |

## Safety Invariants Enforced
- `SAFE_MODE=True`
- `HOST_DISABLED`, `COLLECTION_DISABLED`, `ACCOUNT_MUTATION_ENABLED=False`
- `PRODUCTION_PATCHING_DISABLED`, `PRODUCTION_PROMOTION_ENABLED=False`
- `AUTO_RETRAIN_ENABLED=False`, `GUEST_EXECUTION_ENABLED=False`, `DESIGN_ONLY_DISABLED`
- Desktop architecture: `EDGE_APP_MODE` (`msedge.exe --app=`) — honest classification, not native Tauri/embedded WebView2.
- Signing status: `UNSIGNED_RESEARCH_PREVIEW`.
