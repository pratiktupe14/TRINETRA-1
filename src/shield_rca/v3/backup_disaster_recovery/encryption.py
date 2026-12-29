"""Authenticated Encryption Adapter for Disposable Backups (Phase 9.13).

Uses maintained `cryptography` AESGCM (256-bit authenticated encryption, 96-bit random
nonce, AAD bound to backup_id|rel_path). Never stores or logs plaintext key bytes.
"""

from __future__ import annotations

import os
import secrets
from typing import Any

from .config import EncryptionStatus

try:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    _CRYPTO_AVAILABLE = True
except Exception:  # pragma: no cover
    InvalidTag = Exception  # type: ignore[assignment,misc]
    AESGCM = None  # type: ignore[assignment]
    _CRYPTO_AVAILABLE = False


class EphemeralTestKeyProvider:
    """In-memory isolated test key provider supporting key rotation readiness.

    NEVER persists plaintext keys to SQLite, logs, manifests, exports, or API outputs.
    """

    def __init__(self) -> None:
        self._keys: dict[str, bytes] = {}
        self._active_id: str | None = None
        self.available = _CRYPTO_AVAILABLE

    def create_key(self, key_id: str | None = None) -> str:
        kid = key_id or f"testkey_{secrets.token_hex(4)}"
        self._keys[kid] = os.urandom(32)  # 256-bit DEK
        self._active_id = kid
        return kid

    def rotate_key(self) -> str:
        return self.create_key()

    def get_active_key_id(self) -> str | None:
        return self._active_id

    def get_key_bytes(self, key_id: str) -> bytes | None:
        return self._keys.get(key_id)

    def metadata(self) -> dict[str, Any]:
        return {
            "provider_type": "EPHEMERAL_IN_MEMORY_TEST_PROVIDER",
            "production_kms_configured": False,
            "crypto_library_available": _CRYPTO_AVAILABLE,
            "key_rotation_ready": True,
            "active_key_id": self._active_id,
            "key_count": len(self._keys),
            "plaintext_key_exposed": False,
        }


class AESGCMEncryptionAdapter:
    """Envelope-ready AES-256-GCM authenticated encryption adapter."""

    MAGIC = b"TRBDR1\x00\x01"  # 8-byte format header

    def __init__(self, key_provider: EphemeralTestKeyProvider | None = None) -> None:
        self.provider = key_provider

    def status(self) -> EncryptionStatus:
        if not _CRYPTO_AVAILABLE:
            return EncryptionStatus.UNAVAILABLE
        if self.provider is None or not self.provider.available or self.provider.get_active_key_id() is None:
            return EncryptionStatus.KEY_PROVIDER_UNAVAILABLE
        return EncryptionStatus.ENABLED_AES256_GCM

    def encrypt_bytes(self, plaintext: bytes, *, aad: bytes, key_id: str | None = None) -> tuple[bytes, str]:
        if not _CRYPTO_AVAILABLE:
            raise RuntimeError("ENCRYPTION_UNAVAILABLE")
        if self.provider is None:
            raise RuntimeError("KEY_PROVIDER_UNAVAILABLE")
        kid = key_id or self.provider.get_active_key_id()
        if not kid:
            raise RuntimeError("KEY_PROVIDER_UNAVAILABLE")
        key = self.provider.get_key_bytes(kid)
        if not key:
            raise KeyError(f"UNKNOWN_KEY_ID:{kid}")
        nonce = os.urandom(12)  # 96-bit GCM nonce
        aesgcm = AESGCM(key)
        ct = aesgcm.encrypt(nonce, plaintext, aad)
        return self.MAGIC + nonce + ct, kid

    def decrypt_bytes(self, blob: bytes, *, aad: bytes, key_id: str) -> bytes:
        if not _CRYPTO_AVAILABLE:
            raise RuntimeError("ENCRYPTION_UNAVAILABLE")
        if self.provider is None:
            raise RuntimeError("KEY_PROVIDER_UNAVAILABLE")
        key = self.provider.get_key_bytes(key_id)
        if not key:
            raise PermissionError("KEY_NOT_FOUND_OR_UNAVAILABLE")
        if not blob.startswith(self.MAGIC) or len(blob) < len(self.MAGIC) + 12 + 16:
            raise ValueError("INVALID_ENCRYPTED_ENVELOPE")
        nonce = blob[len(self.MAGIC) : len(self.MAGIC) + 12]
        ct = blob[len(self.MAGIC) + 12 :]
        aesgcm = AESGCM(key)
        try:
            return aesgcm.decrypt(nonce, ct, aad)
        except InvalidTag as exc:
            raise PermissionError("WRONG_KEY_OR_INTEGRITY_FAILURE") from exc
