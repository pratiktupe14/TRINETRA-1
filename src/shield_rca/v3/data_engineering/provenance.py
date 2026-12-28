"""Provenance & source-mutation verification helpers (Phase 9.0E)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_source_unchanged(path: Path, expected_sha256: str) -> dict[str, Any]:
    """Compare live file hash against recorded baseline without ever modifying baseline."""
    if not path.exists():
        return {"path_name": path.name, "exists": False, "matched": False, "reason": "SOURCE_MISSING"}
    actual = sha256_file(path)
    matched = actual == expected_sha256
    return {
        "path_name": path.name,
        "exists": True,
        "expected_sha256": expected_sha256,
        "actual_sha256": actual,
        "matched": matched,
        "reason": "OK" if matched else "SOURCE_MUTATED",
    }
