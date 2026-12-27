"""Backup Provider Capability Matrix (Phase 7.7)."""

from __future__ import annotations

import time
from typing import Any

from .models import BackupProviderState


def discover_backup_providers() -> list[dict[str, Any]]:
    now = time.time()
    return [
        {
            "provider_id": "local_versioned_backup",
            "provider_name": "TRINETRA Local Versioned Fixture Backup",
            "state": BackupProviderState.AVAILABLE.value,
            "immutable": False,
            "encrypted": False,
            "notes": "Atomic local versioned snapshots with SHA-256 manifests. NOT immutable or ransomware-proof.",
            "checked_ts": now,
        },
        {
            "provider_id": "windows_backup_provider",
            "provider_name": "Windows Backup / Bare-Metal Image",
            "state": BackupProviderState.INSUFFICIENT_PERMISSIONS.value,
            "immutable": False,
            "encrypted": False,
            "notes": "Future lab capability; physical-host Windows backup/recovery settings never modified.",
            "checked_ts": now,
        },
        {
            "provider_id": "encrypted_external_repo",
            "provider_name": "Encrypted External Repository",
            "state": BackupProviderState.UNCONFIGURED.value,
            "immutable": False,
            "encrypted": True,
            "notes": "No external backup repository or key store configured.",
            "checked_ts": now,
        },
        {
            "provider_id": "immutable_cloud_lock",
            "provider_name": "Immutable / Retention-Locked Cloud Storage",
            "state": BackupProviderState.UNCONFIGURED.value,
            "immutable": True,
            "encrypted": True,
            "notes": "Zero automatic cloud connections or unauthorized file uploads.",
            "checked_ts": now,
        },
    ]
