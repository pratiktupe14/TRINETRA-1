"""Real Versioned Backup Engine, Integrity Verifier, Ransomware Assessment & Restorer (Phase 7.7).

- Strictly local, atomic backup creation with streaming SHA-256 verification.
- Excludes protected ML/DB/credential/venv/node_modules paths and symlinks.
- Zero automatic backup deletion, zero cloud uploads, zero bulk encryption attacks.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from ..protected_guard import is_protected_artifact_path
from .models import (
    BackupManifest,
    DataVerificationStatus,
    ProtectionScope,
    RansomwareAssessment,
    RansomwarePosture,
    RecoveryPointStatus,
)

EXCLUDED_DIRS = frozenset({".git", ".venv", ".venv_cuda", "node_modules", "__pycache__", ".pytest_cache", "runtime_logs"})
EXCLUDED_SUFFIXES = frozenset({".pt", ".pth", ".joblib", ".db", ".db-wal", ".db-shm", ".env", ".pem", ".key"})


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_versioned_backup(scope: ProtectionScope, repo_root: Path, version_number: int) -> BackupManifest:
    """Create an atomic versioned local backup for an authorized disposable fixture directory."""
    t0 = time.perf_counter()
    src_root = Path(scope.authorized_dir).resolve()
    if not src_root.is_dir():
        raise ValueError(f"Authorized source directory does not exist: {src_root}")
    if src_root == Path(src_root.anchor):
        raise ValueError("Refusing to back up a root drive.")

    backup_id = f"BKP-{uuid.uuid4().hex[:8].upper()}"
    final_dir = (repo_root / scope.scope_id / f"v{version_number}_{backup_id}").resolve()
    staging_dir = (repo_root / scope.scope_id / f".staging_{backup_id}").resolve()
    staging_dir.mkdir(parents=True, exist_ok=True)

    files_meta: dict[str, dict[str, Any]] = {}
    total_bytes = 0
    max_bytes = scope.max_storage_mb * 1024 * 1024
    allowed_exts = {e.lower() for e in scope.included_extensions}

    try:
        for dirpath, dirnames, filenames in os.walk(src_root, followlinks=False):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS and not (Path(dirpath) / d).is_symlink()]
            for fn in filenames:
                fp = Path(dirpath) / fn
                if fp.is_symlink() or is_protected_artifact_path(fp):
                    continue
                if fp.suffix.lower() in EXCLUDED_SUFFIXES:
                    continue
                if allowed_exts and fp.suffix.lower() not in allowed_exts:
                    continue
                res_fp = fp.resolve()
                res_fp.relative_to(src_root)
                sz = res_fp.stat().st_size
                if total_bytes + sz > max_bytes:
                    raise RuntimeError("Backup storage quota exceeded.")
                rel = str(res_fp.relative_to(src_root)).replace("\\", "/")
                dst = staging_dir / "payload" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                pre_sha = _sha256_file(res_fp)
                shutil.copy2(res_fp, dst)
                post_sha = _sha256_file(dst)
                if pre_sha != post_sha:
                    raise RuntimeError(f"File changed or copy mismatch during backup: {rel}")
                files_meta[rel] = {"sha256": post_sha, "size_bytes": sz}
                total_bytes += sz

        manifest_sha = hashlib.sha256(json.dumps(files_meta, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        manifest = BackupManifest(
            backup_id=backup_id,
            scope_id=scope.scope_id,
            version_number=version_number,
            backup_dir=str(final_dir),
            file_count=len(files_meta),
            total_bytes=total_bytes,
            files=files_meta,
            manifest_sha256=manifest_sha,
            completion_status="COMPLETE",
            integrity_status=RecoveryPointStatus.VERIFIED_INTEGRITY,
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
        (staging_dir / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        staging_dir.rename(final_dir)
        return manifest
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise


def verify_backup_integrity(manifest: BackupManifest) -> dict[str, Any]:
    """Independently verify manifest hash and every backed-up payload file SHA-256."""
    t0 = time.perf_counter()
    bdir = Path(manifest.backup_dir)
    if not bdir.is_dir():
        return {"status": RecoveryPointStatus.UNAVAILABLE.value, "ok": False, "errors": ["backup_dir_missing"], "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    calc_msha = hashlib.sha256(json.dumps(manifest.files, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    errors: list[str] = []
    if calc_msha != manifest.manifest_sha256:
        errors.append("manifest_sha256_mismatch")
    for rel, meta in manifest.files.items():
        fp = (bdir / "payload" / rel).resolve()
        try:
            fp.relative_to((bdir / "payload").resolve())
        except ValueError:
            errors.append(f"path_traversal:{rel}")
            continue
        if not fp.is_file():
            errors.append(f"missing_file:{rel}")
            continue
        if _sha256_file(fp) != meta["sha256"]:
            errors.append(f"hash_mismatch:{rel}")
    ok = len(errors) == 0
    return {
        "status": RecoveryPointStatus.VERIFIED_INTEGRITY.value if ok else RecoveryPointStatus.CORRUPTED.value,
        "ok": ok,
        "errors": errors,
        "files_checked": len(manifest.files),
        "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def restore_from_verified_backup(
    manifest: BackupManifest,
    restore_destination: Path,
    *,
    selected_files: list[str] | None = None,
    simulate_failure: bool = False,
) -> dict[str, Any]:
    """Restore verified files into an isolated destination and verify every restored SHA-256."""
    t0 = time.perf_counter()
    integrity = verify_backup_integrity(manifest)
    if not integrity["ok"]:
        return {
            "run_id": f"RRUN-{uuid.uuid4().hex[:8].upper()}",
            "verification_status": DataVerificationStatus.INTEGRITY_MISMATCH.value,
            "restored_count": 0,
            "errors": integrity["errors"],
            "rolled_back_staging": True,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    dest = restore_destination.resolve()
    staging = dest.parent / f".restore_staging_{uuid.uuid4().hex[:8]}"
    staging.mkdir(parents=True, exist_ok=True)
    targets = selected_files if selected_files else list(manifest.files.keys())
    restored: list[str] = []
    try:
        if simulate_failure:
            raise RuntimeError("Simulated controlled restoration failure.")
        payload_root = (Path(manifest.backup_dir) / "payload").resolve()
        for rel in targets:
            if rel not in manifest.files:
                raise KeyError(f"File not present in recovery point: {rel}")
            src = (payload_root / rel).resolve()
            src.relative_to(payload_root)
            dst = (staging / rel).resolve()
            dst.relative_to(staging.resolve())
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            if _sha256_file(dst) != manifest.files[rel]["sha256"]:
                raise RuntimeError(f"Restored hash mismatch: {rel}")
            restored.append(rel)
        dest.mkdir(parents=True, exist_ok=True)
        for rel in restored:
            final_f = (dest / rel).resolve()
            final_f.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(staging / rel), str(final_f))
        return {
            "run_id": f"RRUN-{uuid.uuid4().hex[:8].upper()}",
            "verification_status": DataVerificationStatus.VERIFIED_RECOVERED.value,
            "restored_count": len(restored),
            "restored_files": restored,
            "destination": str(dest),
            "errors": [],
            "rolled_back_staging": False,
            "label": "ACTUAL_AUTHORIZED_FIXTURE_RESTORATION",
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    except Exception as exc:
        return {
            "run_id": f"RRUN-{uuid.uuid4().hex[:8].upper()}",
            "verification_status": DataVerificationStatus.RECOVERY_FAILED.value,
            "restored_count": 0,
            "errors": [str(exc)],
            "rolled_back_staging": True,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


def assess_ransomware_behaviour(
    scope_id: str,
    *,
    modifications: int,
    renames: int,
    deletions: int,
    evidence_refs: list[str],
    provider_confirmed_threat: bool = False,
) -> RansomwareAssessment:
    """Explainable metadata-only heuristic assessment (never claims validated probability)."""
    if provider_confirmed_threat and evidence_refs:
        posture = RansomwarePosture.PROVIDER_CONFIRMED_THREAT
        conf = 0.90
        action = "Preserve verified recovery points, escalate, and request containment review."
    elif (modifications >= 20 and renames >= 10) or deletions >= 15:
        posture = RansomwarePosture.SUSPECTED_RANSOMWARE_BEHAVIOUR
        conf = 0.72
        action = "Verify backup integrity immediately and notify operator."
    elif modifications >= 10 or renames >= 5:
        posture = RansomwarePosture.SUSPICIOUS_FILE_ACTIVITY
        conf = 0.55
        action = "Investigate process lineage and preserve existing recovery points."
    elif modifications > 0 or renames > 0 or deletions > 0:
        posture = RansomwarePosture.NORMAL_ACTIVITY
        conf = 0.80
        action = "Continue passive observation."
    else:
        posture = RansomwarePosture.INSUFFICIENT_EVIDENCE
        conf = 0.30
        action = "Collect additional authorized file activity observations."
    return RansomwareAssessment(
        scope_id=scope_id,
        posture=posture,
        confidence=conf,
        evidence_refs=evidence_refs,
        observed_modifications=modifications,
        observed_renames=renames,
        observed_deletions=deletions,
        alternative_explanations=["Bulk legitimate build/sync", "Automated archive utility", "Test fixture edit"],
        missing_evidence=["Kernel process lineage", "Confirmed AV telemetry"] if not provider_confirmed_threat else [],
        recommended_action=action,
    )
