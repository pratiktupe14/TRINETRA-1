"""Allowlisted File Integrity Monitoring (FIM) v3 wrapper (Phase 9.4 Section 14).

Metadata & SHA-256 hashes ONLY. Strictly refuses symlinks, traversal, credential dirs,
protected artifacts, model checkpoints, operational cyberheal.db, and unauthorized roots.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.endpoint_intelligence.privacy import validate_fim_path
from shield_rca.v3.endpoint_intelligence.storage import EndpointV3Repository

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB per file safety guard
MAX_FILES = 500


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_fim_baseline(
    repo: EndpointV3Repository,
    *,
    endpoint_ref: str,
    target_dir: Path,
    allowed_roots: list[Path],
    version: int = 1,
) -> dict[str, Any]:
    ok, reason = validate_fim_path(target_dir, allowed_roots)
    if not ok:
        raise PermissionError(reason)
    if not target_dir.is_dir():
        raise FileNotFoundError(f"Authorized directory not found: {target_dir}")

    manifest: dict[str, dict[str, Any]] = {}
    skipped: list[dict[str, str]] = []
    for p in sorted(target_dir.rglob("*")):
        if len(manifest) >= MAX_FILES:
            break
        if p.is_dir():
            continue
        p_ok, p_reason = validate_fim_path(p, allowed_roots)
        if not p_ok:
            skipped.append({"name": p.name, "reason": p_reason})
            continue
        try:
            sz = p.stat().st_size
            if sz > MAX_FILE_BYTES:
                skipped.append({"name": p.name, "reason": "REFUSED_FILE_TOO_LARGE"})
                continue
            rel = p.relative_to(target_dir).as_posix()
            manifest[rel] = {"sha256": _sha256(p), "size_bytes": sz}
        except OSError as exc:
            skipped.append({"name": p.name, "reason": str(exc)[:80]})

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    root_hash = hashlib.sha256(str(target_dir.resolve()).encode()).hexdigest()[:16]
    bid = f"fim_{root_hash}_v{version}"
    rec = {
        "baseline_id": bid,
        "endpoint_ref": endpoint_ref,
        "root_path_hash": root_hash,
        "version": version,
        "file_count": len(manifest),
        "manifest": manifest,
        "created_at": now,
    }
    repo.save_fim_baseline(rec)
    return {**rec, "skipped_count": len(skipped), "skipped_sample": skipped[:10]}


def compare_fim_directory(
    repo: EndpointV3Repository,
    *,
    endpoint_ref: str,
    baseline_id: str,
    baseline_manifest: dict[str, dict[str, Any]],
    target_dir: Path,
    allowed_roots: list[Path],
) -> dict[str, Any]:
    ok, reason = validate_fim_path(target_dir, allowed_roots)
    if not ok:
        raise PermissionError(reason)
    current: dict[str, dict[str, Any]] = {}
    for p in sorted(target_dir.rglob("*")):
        if len(current) >= MAX_FILES or p.is_dir():
            continue
        p_ok, _ = validate_fim_path(p, allowed_roots)
        if not p_ok:
            continue
        try:
            sz = p.stat().st_size
            if sz > MAX_FILE_BYTES:
                continue
            current[p.relative_to(target_dir).as_posix()] = {"sha256": _sha256(p), "size_bytes": sz}
        except OSError:
            continue

    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    events: list[dict[str, Any]] = []
    for rel, meta in current.items():
        if rel not in baseline_manifest:
            events.append({"endpoint_ref": endpoint_ref, "baseline_id": baseline_id, "change_type": "CREATED", "rel_path": rel, "old_sha256": None, "new_sha256": meta["sha256"], "size_bytes": meta["size_bytes"], "observed_at": now})
        elif baseline_manifest[rel]["sha256"] != meta["sha256"]:
            events.append({"endpoint_ref": endpoint_ref, "baseline_id": baseline_id, "change_type": "MODIFIED", "rel_path": rel, "old_sha256": baseline_manifest[rel]["sha256"], "new_sha256": meta["sha256"], "size_bytes": meta["size_bytes"], "observed_at": now})
    for rel, meta in baseline_manifest.items():
        if rel not in current:
            events.append({"endpoint_ref": endpoint_ref, "baseline_id": baseline_id, "change_type": "DELETED", "rel_path": rel, "old_sha256": meta["sha256"], "new_sha256": None, "size_bytes": 0, "observed_at": now})

    repo.insert_fim_events(events)
    return {"baseline_id": baseline_id, "changes_detected": len(events), "events": events}
