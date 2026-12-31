# Secure Local Communication

- Per-launch 48-hex CSPRNG session token generated via `secrets.token_hex(24)`.
- Passed exclusively via private child environment (`TRINETRA_LOCAL_AUTH_TOKEN`) — **never** CLI arguments, URLs, logs, or `localStorage`.
- `redact_secret_text()` strips any token from diagnostic output (`token_exposed_in_diagnostics: false`).
- Restrictive Tauri CSP: `default-src 'self'; connect-src 'self' http://127.0.0.1:* ws://127.0.0.1:*; object-src 'none'; base-uri 'self'`.
