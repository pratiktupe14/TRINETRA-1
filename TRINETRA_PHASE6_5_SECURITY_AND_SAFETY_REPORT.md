# TRINETRA — Phase 6.5 Security and Safety Report

**Phase:** 6.5 — Controlled Shadow Intelligence Integration  
**Overall Security Posture:** `SAFE_MODE=True` enforced end-to-end; all experimental candidates `UNPROMOTED`; zero real host/network remediation capability; authenticated operator authorization active on all sensitive controls & exports.

---

## 1. Access Control & API Authorization (`configs/api/security.py` & `configs/api/shadow_routes.py`)

- Registered prefix `"/api/v1/shadow/"` inside `is_sensitive_mutation_request` in `configs/api/security.py`.
- All control, evaluation, replay, and export endpoints enforce `verify_sensitive_operator_token(request.headers)` (`X-TRINETRA-Token` or `Authorization: Bearer <token>`):
  - `POST /api/v1/shadow/enable` (`401` if unauthenticated; `409` if emergency-locked)
  - `POST /api/v1/shadow/disable` (`401` if unauthenticated)
  - `POST /api/v1/shadow/emergency-shutdown` (`401` if unauthenticated)
  - `POST /api/v1/shadow/clear-emergency` (`401` if unauthenticated)
  - `POST /api/v1/shadow/evaluate` (`401` if unauthenticated; bounded `1..16` sequence steps; NaN/Inf safe)
  - `POST /api/v1/shadow/replay-dataset` (`401` if unauthenticated; `1..40` bounded window replay from whitelisted local dataset keys only — zero arbitrary filesystem path parameters)
  - `GET /api/v1/shadow/export` (`401` if unauthenticated; `fmt=json|csv`, `limit<=500`)
- Read-only status/telemetry/research endpoints (`/registry`, `/status`, `/health`, `/predictions`, `/trajectories`, `/sessions`, `/control-events`, `/comparisons`, `/calibration`, `/offline-simulations`) expose zero secrets, no arbitrary SQL/file queries, and bounded `limit/offset` parameters.

---

## 2. Artifact Integrity & Model Compatibility Controls

- `ResearchModelRegistry` verifies exact SHA-256 checksums for model checkpoints and preprocessors before `torch.load` / `pickle.load`, raising `ArtifactIntegrityError` on mismatch or missing file.
- `validate_compatibility()` rejects mismatched `feature_dim` (`280-D` vs `65-D`), unsupported domains (`unknown_net`), mismatched scalers, and wall-clock horizon queries against timestamp-less domains (`E1_cic17_fusion`).
- All compatibility and integrity rejections emit tamper-evident SHA-256 hash-linked `COMPATIBILITY_OR_INTEGRITY_REJECTED` entries in `shadow_telemetry.db::shadow_control_events`.

---

## 3. Fail-Safe Lifecycle & Resource Protections

- **Fail-Closed Default:** `ShadowIntelligenceService` initializes with `enabled=False`.
- **Emergency Kill-Switch:** `POST /api/v1/shadow/emergency-shutdown` sets `_emergency_locked=True`, disables evaluation, drains queued jobs, clears `_model_cache` and `_cand_f_bundle`, clears session buffers, and logs an immutable hash-linked `EMERGENCY_SHADOW_SHUTDOWN` event.
- **CPU-First Memory & VRAM Protection:** Lazy LRU checkpoint cache is capped at `max_loaded_models=2` on CPU (`+20.27 MB` RSS delta over `107` evaluated windows), preventing `RTX 3050 6GB` VRAM exhaustion and preserving system stability when host free RAM approaches `0.40 GB`.
- **No Unapproved Side Effects:** Production `cyberheal.db` (`257` incidents), Guardian policy engine, `SAFE_MODE=True`, and all frozen checkpoints remain untouched and non-bypassable.
