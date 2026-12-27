# TRINETRA v2.0 — Application Health Validation (Phase 7.5)

- **Registry:** `AuthorizedApplication` enforces explicit `authorized=True` registration and rejects root drives.
- **Ordinary User Applications:** Never automatically registered, terminated, or restarted.
- **Owned Fixture (`OwnedTestFixture`):** Ephemeral localhost HTTP `/health` endpoint with unique `ownership_token`, isolated temp working dir, JSON config, trusted SHA-256 asset manifest, and unrelated keep-file preservation check.
