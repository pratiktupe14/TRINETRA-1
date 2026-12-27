# TRINETRA Phase 6.6.1 — Security, Privacy & Guardian Validation Report

**Operating State:** `SAFE_MODE=True`, Offline-Only (`TRINETRA_OFFLINE_ONLY=true`), Unprivileged (`is_admin=false`).

---

## 1. Security & Authorization Controls Verified Live

| Control / Test Case | Measured Behavior | Status |
|---|---|---|
| Unauthenticated `POST /api/v1/monitor/start` | `HTTP 401` rejected | **PASS** |
| Unauthenticated `POST /api/v1/monitor/live/authorize` | `HTTP 401` rejected | **PASS** |
| Unauthenticated `POST /api/v1/shadow/enable` | `HTTP 401` rejected | **PASS** |
| Unauthenticated `GET /api/v1/monitor/live/export` | `HTTP 401` rejected | **PASS** |
| Invalid grant (`owner_confirmed = False`) | `HTTP 403` rejected | **PASS** |
| Bounded capture duration (`1,800 s`) | Auto-stopped at `1,801.21 s` (`STOPPED`) | **PASS** |
| Post-stop revocation (`POST /monitor/live/revoke`) | `HTTP 200`, subsequent `/monitor/start` blocked `HTTP 403` | **PASS** |
| Metadata-only privacy (`500` exported flows audited) | `all_payload_stripped = true`, `payload_field_leak_detected = false` | **PASS** |
| Candidate model isolation | `world_model_promoted_count = 0`; Candidate C/D/E/F strictly `UNPROMOTED` | **PASS** |
| Downstream remediation protection | `SAFE_MODE=True` non-bypassable; `0` OS/firewall mutations | **PASS** |
| Database integrity (`START_TRINETRA.bat -CheckOnly`) | `DB_OK version=2 incidents=257 tables=12 chain_valid=True` | **PASS** |

---

## 2. Protected SHA-256 Hashes Verified (9 / 9 Unchanged)

1. `artifacts/incidents/cyberheal.db` -> `487804D4D0B0FBD9CEB9B436137E838E5816B8F36458C660DF6DE7630114924E`
2. `artifacts/world_model/best_model.pt` -> `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4`
3. `artifacts/world_model/state_scaler.joblib` -> `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952`
4. `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` -> `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592`
5. `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` -> `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E`
6. `artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt` -> `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B`
7. `artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt` -> `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F`
8. `artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt` -> `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC`
9. `artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt` -> `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05`
