# Encryption Implementation

Uses maintained `cryptography.hazmat.primitives.ciphers.aead.AESGCM` (256-bit key, 96-bit random nonce, AAD bound to `backup_id|rel_path`). Verified `BR16`–`BR18`.

- Provider: `EPHEMERAL_IN_MEMORY_TEST_PROVIDER`
- Plaintext key exposed: **`False`**
