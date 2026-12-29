# Privacy and Security

- Plaintext encryption keys never logged, stored, exported, or returned (`plaintext_keys_exposed=0`).
- Path traversal, symlink escapes, drive roots, and protected legacy files (`cyberheal.db`, `best_model.pt`) strictly rejected.
