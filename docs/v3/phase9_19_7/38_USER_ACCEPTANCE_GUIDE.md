# Phase 9.19.7 — 38 User Acceptance Guide (Research Preview)

- Install `TRINETRA-3.0.0-research-preview-x64-Setup.exe` (or extract `Portable.zip`) only on authorized local research systems.
- Expect Windows SmartScreen warning while `CODE_SIGNING_VERIFIED = FALSE` (`SIGNING_PENDING`).
- Core app starts offline (`CORE_ONLY`); optionally install `TRINETRA-AI-Pack-3.0.0-research-preview.zip` for offline CPU research inference.
- Confirm `SAFE_MODE=True` and offline cloud endpoints return `HTTP 503 OFFLINE_CLOUD_DISABLED` rather than `HTTP 500`.
