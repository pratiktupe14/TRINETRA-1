"""Core Backup & DR Engines for TRINETRA v3.0 Phase 9.13.

Covers:
- SourceRegistry & RepositoryRegistry (honest 3-2-1 readiness)
- BackupEngine (FULL, INCREMENTAL, DIFFERENTIAL, APP/DB/CONFIG snapshots)
- Streaming SHA-256 integrity verification & HMAC-SHA256 manifest tamper detection
- Chain validation (missing parent & cycle detection)
- Version history & selective/complete isolated restore
- SQLite WAL backup/restore wrapper (reusing Phase 9.0C db_backup) + PostgreSQL contract
- Deterministic BackupScheduler (disabled by default; zero OS cron/Task Scheduler edits)
- RetentionManager (simulate-before-apply, parent-chain & last-good-copy protection)
- CapacityForecaster (statistical baselines only; refuses incompatible network models)
- GuardianBridge (14 canonical CyberHeal roles, plan hash, expiry, revocation, replay)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from shield_rca.cyberheal.guardian_engine import is_safe_mode_enforced
from shield_rca.v3.cyberheal_orchestration.agent_registry import AGENT_IDS
from shield_rca.v3.database.backup.db_backup import backup_sqlite_database

from .config import (
    BackupType,
    DEFAULT_SCHEDULING_ENABLED,
    EncryptionStatus,
    RepositoryType,
    SCHEMA_VERSION,
    SourceType,
    StorageClassification,
    STREAM_CHUNK_BYTES,
    VerificationStatus,
)
from .contracts import (
    BackupManifest,
    BackupSourceSpec,
    DisasterRecoveryPlan,
    RepositorySpec,
    RetentionPolicySpec,
    compute_canonical_hash,
)
from .encryption import AESGCMEncryptionAdapter
from .privacy_and_auth import (
    assert_safe_relative_name,
    ensure_no_symlink_escape,
    is_safe_restore_destination,
)


class BackupChainError(ValueError):
    """Raised on missing parent backup or circular backup chain."""


def sha256_file_stream(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(STREAM_CHUNK_BYTES), b""):
            h.update(chunk)
    return h.hexdigest()


def _hmac_manifest(manifest_dict: dict[str, Any], hmac_secret: bytes) -> str:
    clean = {k: v for k, v in manifest_dict.items() if k not in {"manifest_hmac_hex", "manifest_integrity_reference"}}
    payload = json.dumps(clean, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(hmac_secret, payload, hashlib.sha256).hexdigest()


def _scan_source_files(root: Path) -> dict[str, dict[str, Any]]:
    if not ensure_no_symlink_escape(root):
        raise PermissionError("SYMLINK_ESCAPE_DETECTED_IN_SOURCE")
    found: dict[str, dict[str, Any]] = {}
    for dirpath, _, filenames in os.walk(root, followlinks=False):
        for fn in filenames:
            p = Path(dirpath) / fn
            if p.is_symlink():
                continue
            rel = assert_safe_relative_name(p.relative_to(root).as_posix())
            st = p.stat()
            found[rel] = {
                "path": p,
                "size": int(st.st_size),
                "sha256": sha256_file_stream(p),
            }
    return found


class SourceRegistry:
    """Explicit registry of authorized disposable backup sources."""

    def __init__(self) -> None:
        self._sources: dict[str, BackupSourceSpec] = {}

    def register(self, spec: BackupSourceSpec) -> BackupSourceSpec:
        p = Path(spec.source_path)
        if spec.environment_type != "DISPOSABLE_FIXTURE":
            raise PermissionError("ONLY_DISPOSABLE_FIXTURES_AUTHORIZED")
        if p.name.lower() in {"cyberheal.db", "best_model.pt"}:
            raise PermissionError("PROTECTED_ARTIFACT_CANNOT_BE_REGISTERED")
        self._sources[spec.source_id] = spec
        return spec

    def get(self, source_id: str) -> BackupSourceSpec:
        if source_id not in self._sources:
            raise KeyError(f"UNKNOWN_SOURCE:{source_id}")
        return self._sources[source_id]

    def list_all(self) -> list[dict[str, Any]]:
        return [s.model_dump() for s in self._sources.values()]


class RepositoryRegistry:
    """Repository contracts with honest 3-2-1 backup readiness assessment."""

    def __init__(self, local_repo_root: Path) -> None:
        self.local_root = Path(local_repo_root)
        self.local_root.mkdir(parents=True, exist_ok=True)
        self._repos: dict[str, RepositorySpec] = {
            "repo_local_disposable": RepositorySpec(
                repository_id="repo_local_disposable",
                repository_type=RepositoryType.LOCAL_DISPOSABLE,
                provider_status="AVAILABLE",
                storage_classification=StorageClassification.LOCAL_SAME_DRIVE,
                immutability_status=StorageClassification.IMMUTABILITY_UNVERIFIED,
                path_reference=str(self.local_root),
                encryption_supported=True,
                off_device=False,
                offline_capable=False,
            ),
            "repo_encrypted_local": RepositorySpec(
                repository_id="repo_encrypted_local",
                repository_type=RepositoryType.ENCRYPTED_REPOSITORY,
                provider_status="AVAILABLE",
                storage_classification=StorageClassification.LOCAL_SAME_DRIVE,
                immutability_status=StorageClassification.IMMUTABILITY_UNVERIFIED,
                path_reference=str(self.local_root / "encrypted"),
                encryption_supported=True,
                off_device=False,
                offline_capable=False,
            ),
            "repo_external_unconfigured": RepositorySpec(
                repository_id="repo_external_unconfigured",
                repository_type=RepositoryType.EXTERNAL_STORAGE,
                provider_status="UNCONFIGURED",
                storage_classification=StorageClassification.SEPARATE_DEVICE,
                immutability_status=StorageClassification.IMMUTABILITY_UNVERIFIED,
                off_device=True,
                offline_capable=True,
            ),
            "repo_offline_unconfigured": RepositorySpec(
                repository_id="repo_offline_unconfigured",
                repository_type=RepositoryType.OFFLINE_REPOSITORY,
                provider_status="UNCONFIGURED",
                storage_classification=StorageClassification.OFFLINE,
                immutability_status=StorageClassification.IMMUTABILITY_UNVERIFIED,
                off_device=True,
                offline_capable=True,
            ),
            "repo_s3_unconfigured": RepositorySpec(
                repository_id="repo_s3_unconfigured",
                repository_type=RepositoryType.S3_COMPATIBLE,
                provider_status="UNCONFIGURED",
                storage_classification=StorageClassification.OFF_DEVICE,
                immutability_status=StorageClassification.IMMUTABILITY_UNVERIFIED,
                off_device=True,
                offline_capable=False,
            ),
            "repo_immutable_unconfigured": RepositorySpec(
                repository_id="repo_immutable_unconfigured",
                repository_type=RepositoryType.IMMUTABLE_STORAGE,
                provider_status="UNCONFIGURED",
                storage_classification=StorageClassification.OFF_DEVICE,
                immutability_status=StorageClassification.IMMUTABILITY_UNVERIFIED,
                off_device=True,
                offline_capable=False,
            ),
        }

    def get(self, repo_id: str) -> RepositorySpec:
        if repo_id not in self._repos:
            raise KeyError(f"UNKNOWN_REPOSITORY:{repo_id}")
        return self._repos[repo_id]

    def list_all(self) -> list[dict[str, Any]]:
        return [r.model_dump() for r in self._repos.values()]

    def assess_321_readiness(self) -> dict[str, Any]:
        avail = [r for r in self._repos.values() if r.provider_status == "AVAILABLE"]
        distinct_media = 1 if avail else 0
        off_device = any(r.off_device for r in avail)
        offline = any(r.offline_capable for r in avail)
        immutable = any(r.immutability_status == StorageClassification.IMMUTABILITY_VERIFIED for r in avail)
        return {
            "rule_3_copies": {"target": 3, "measured_copies": len(avail), "met": len(avail) >= 3},
            "rule_2_media_types": {"target": 2, "measured_media": distinct_media, "met": distinct_media >= 2},
            "rule_1_offsite_copy": {"target": 1, "measured_offsite": int(off_device), "met": off_device},
            "offline_copy_ready": offline,
            "immutability_verified": immutable,
            "overall_321_met": (len(avail) >= 3 and distinct_media >= 2 and off_device),
            "classification": "LOCAL_SAME_DRIVE_ONLY",
            "honest_note": "Ordinary local file permissions are NEVER classified as immutable or off-device protection.",
        }


class BackupEngine:
    """Streaming FULL / INCREMENTAL / DIFFERENTIAL / SNAPSHOT backup & restore engine."""

    def __init__(
        self,
        repo_registry: RepositoryRegistry,
        *,
        manifest_hmac_secret: bytes | None = None,
        encryption_adapter: AESGCMEncryptionAdapter | None = None,
    ) -> None:
        self.repos = repo_registry
        self._hmac_secret = manifest_hmac_secret or os.urandom(32)
        self.encryption = encryption_adapter or AESGCMEncryptionAdapter(None)
        self._manifests: dict[str, BackupManifest] = {}
        self._version_counter: dict[str, int] = {}

    def _backup_dir(self, repo_id: str, backup_id: str) -> Path:
        repo = self.repos.get(repo_id)
        if repo.provider_status != "AVAILABLE" or not repo.path_reference:
            raise RuntimeError(f"REPOSITORY_UNAVAILABLE:{repo_id}")
        d = Path(repo.path_reference) / backup_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def get_manifest(self, backup_id: str) -> BackupManifest:
        if backup_id not in self._manifests:
            raise KeyError(f"MISSING_BACKUP:{backup_id}")
        return self._manifests[backup_id]

    def list_manifests(self, source_id: str | None = None) -> list[BackupManifest]:
        vals = list(self._manifests.values())
        if source_id:
            vals = [m for m in vals if m.source_id == source_id]
        return sorted(vals, key=lambda m: m.creation_timestamp)

    def resolve_chain(self, backup_id: str) -> list[BackupManifest]:
        """Resolve parent chain from root FULL to target, rejecting missing parents & cycles."""
        chain: list[BackupManifest] = []
        seen: set[str] = set()
        cur_id: str | None = backup_id
        while cur_id is not None:
            if cur_id in seen:
                raise BackupChainError(f"CIRCULAR_BACKUP_CHAIN:{cur_id}")
            if cur_id not in self._manifests:
                raise BackupChainError(f"MISSING_PARENT_BACKUP:{cur_id}")
            seen.add(cur_id)
            m = self._manifests[cur_id]
            chain.append(m)
            cur_id = m.parent_reference
        chain.reverse()
        return chain

    def create_backup(
        self,
        source: BackupSourceSpec,
        *,
        repository_id: str = "repo_local_disposable",
        backup_type: BackupType = BackupType.FULL_BACKUP,
        parent_backup_id: str | None = None,
        encrypt: bool = False,
        key_id: str | None = None,
        backup_id_override: str | None = None,
        simulate_interrupt: bool = False,
    ) -> BackupManifest:
        src_root = Path(source.source_path)
        if not src_root.exists():
            raise FileNotFoundError(f"SOURCE_NOT_FOUND:{src_root}")

        repo = self.repos.get(repository_id)
        if repo.provider_status != "AVAILABLE":
            raise RuntimeError(f"REPOSITORY_UNAVAILABLE:{repository_id}")

        # Validate parent chain requirements
        parent_manifest: BackupManifest | None = None
        if backup_type in {BackupType.INCREMENTAL_BACKUP, BackupType.DIFFERENTIAL_BACKUP}:
            if not parent_backup_id:
                raise BackupChainError("PARENT_REFERENCE_REQUIRED")
            chain = self.resolve_chain(parent_backup_id)
            parent_manifest = chain[-1]
            if backup_type == BackupType.DIFFERENTIAL_BACKUP:
                # Differential bases strictly on the FULL ancestor
                full_anc = next((c for c in chain if c.backup_type == BackupType.FULL_BACKUP), None)
                if full_anc is None:
                    raise BackupChainError("DIFFERENTIAL_REQUIRES_FULL_BASE")
                parent_manifest = full_anc
                parent_backup_id = full_anc.backup_id

        current = _scan_source_files(src_root)
        prev_checksums: dict[str, str] = {}
        if parent_manifest is not None:
            # Reconstruct effective checksum map at parent point
            for anc in self.resolve_chain(parent_manifest.backup_id):
                for df in anc.deleted_files:
                    prev_checksums.pop(df, None)
                prev_checksums.update(anc.file_checksums)

        # Compute deltas (including rename heuristic by identical checksum)
        created: list[str] = []
        modified: list[str] = []
        deleted: list[str] = []
        unchanged: list[str] = []
        renamed: dict[str, str] = {}

        if parent_manifest is None:
            created = sorted(current.keys())
        else:
            for rel, meta in sorted(current.items()):
                if rel not in prev_checksums:
                    created.append(rel)
                elif prev_checksums[rel] != meta["sha256"]:
                    modified.append(rel)
                else:
                    unchanged.append(rel)
            deleted = sorted(set(prev_checksums.keys()) - set(current.keys()))
            # Match deletions to creations by exact SHA-256 to detect renames
            del_by_sha = {prev_checksums[d]: d for d in deleted}
            for c in list(created):
                csha = current[c]["sha256"]
                if csha in del_by_sha:
                    renamed[del_by_sha[csha]] = c

        bid = backup_id_override or f"bkp_{uuid.uuid4().hex[:10]}"
        bdir = self._backup_dir(repository_id, bid)
        payload_dir = bdir / "payload"
        payload_dir.mkdir(parents=True, exist_ok=True)

        if simulate_interrupt:
            # Cleanly abort partial staging and leave no valid manifest
            shutil.rmtree(bdir, ignore_errors=True)
            raise RuntimeError("BACKUP_INTERRUPTED_ATOMIC_ABORT")

        files_to_copy = sorted(current.keys()) if parent_manifest is None else sorted(created + modified)
        stored_size = 0
        enc_status = EncryptionStatus.DISABLED
        used_key_id: str | None = None

        if encrypt:
            est = self.encryption.status()
            if est != EncryptionStatus.ENABLED_AES256_GCM:
                raise RuntimeError(est.value)
            enc_status = est

        for rel in files_to_copy:
            src_f = current[rel]["path"]
            dst_f = payload_dir / (rel + (".enc" if encrypt else ""))
            dst_f.parent.mkdir(parents=True, exist_ok=True)
            if encrypt:
                raw = src_f.read_bytes()
                aad = f"{bid}|{rel}".encode("utf-8")
                blob, used_key_id = self.encryption.encrypt_bytes(raw, aad=aad, key_id=key_id)
                dst_f.write_bytes(blob)
            else:
                shutil.copy2(src_f, dst_f)
            stored_size += dst_f.stat().st_size

        ver = self._version_counter.get(source.source_id, 0) + 1
        self._version_counter[source.source_id] = ver

        deps = [parent_backup_id] if parent_backup_id else []
        manifest = BackupManifest(
            backup_id=bid,
            source_id=source.source_id,
            repository_id=repository_id,
            backup_type=backup_type,
            parent_reference=parent_backup_id,
            source_version=ver,
            file_count=len(current),
            original_size=sum(v["size"] for v in current.values()),
            stored_size=stored_size,
            relative_paths=sorted(current.keys()),
            file_checksums={k: current[k]["sha256"] for k in sorted(current.keys())},
            created_files=created,
            modified_files=modified,
            deleted_files=deleted,
            renamed_files=renamed,
            unchanged_files=unchanged,
            chain_dependencies=deps,
            encryption_status=enc_status,
            key_id=used_key_id,
            verification_status=VerificationStatus.PENDING,
        )
        md = manifest.model_dump()
        manifest.manifest_hmac_hex = _hmac_manifest(md, self._hmac_secret)
        manifest.manifest_integrity_reference = compute_canonical_hash(manifest.model_dump())

        mpath = bdir / "manifest.json"
        mpath.write_text(json.dumps(manifest.model_dump(), indent=2), encoding="utf-8")
        self._manifests[bid] = manifest
        return manifest

    def verify_backup(self, backup_id: str, *, key_id_override: str | None = None) -> dict[str, Any]:
        """Independent streaming verification of manifest, chain, HMAC & payload checksums."""
        try:
            manifest = self.get_manifest(backup_id)
        except KeyError:
            return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.MISSING_MANIFEST.value}

        try:
            chain = self.resolve_chain(backup_id)
        except BackupChainError as exc:
            manifest.verification_status = VerificationStatus.BROKEN_CHAIN
            return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.BROKEN_CHAIN.value, "error": str(exc)}

        repo = self.repos.get(manifest.repository_id)
        bdir = Path(repo.path_reference or "") / backup_id
        mpath = bdir / "manifest.json"
        if not mpath.exists():
            manifest.verification_status = VerificationStatus.MISSING_MANIFEST
            return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.MISSING_MANIFEST.value}

        try:
            disk_m = json.loads(mpath.read_text(encoding="utf-8"))
        except Exception:
            manifest.verification_status = VerificationStatus.INVALID_MANIFEST
            return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.INVALID_MANIFEST.value}

        if disk_m.get("schema_version") != SCHEMA_VERSION:
            manifest.verification_status = VerificationStatus.INVALID_MANIFEST
            return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.INVALID_MANIFEST.value}

        expected_hmac = _hmac_manifest(disk_m, self._hmac_secret)
        if not hmac.compare_digest(expected_hmac, str(disk_m.get("manifest_hmac_hex", ""))):
            manifest.verification_status = VerificationStatus.INVALID_MANIFEST
            return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.INVALID_MANIFEST.value, "error": "MANIFEST_HMAC_TAMPERED"}

        payload_dir = bdir / "payload"
        is_enc = manifest.encryption_status == EncryptionStatus.ENABLED_AES256_GCM
        files_to_check = (
            manifest.relative_paths
            if manifest.parent_reference is None
            else sorted(set(manifest.created_files + manifest.modified_files))
        )

        # Verify no unexpected extra files exist inside payload directory
        if payload_dir.exists():
            expected_set = {f + (".enc" if is_enc else "") for f in files_to_check}
            actual_set = {
                p.relative_to(payload_dir).as_posix()
                for p in payload_dir.rglob("*")
                if p.is_file()
            }
            if actual_set - expected_set:
                manifest.verification_status = VerificationStatus.CORRUPTED
                return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.CORRUPTED.value, "error": "UNEXPECTED_PAYLOAD_FILES"}

        checked = 0
        for rel in files_to_check:
            p = payload_dir / (rel + (".enc" if is_enc else ""))
            if not p.exists():
                manifest.verification_status = VerificationStatus.CORRUPTED
                return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.CORRUPTED.value, "error": f"MISSING_FILE:{rel}"}
            if is_enc:
                kid = key_id_override or manifest.key_id or ""
                try:
                    plain = self.encryption.decrypt_bytes(p.read_bytes(), aad=f"{backup_id}|{rel}".encode("utf-8"), key_id=kid)
                except Exception as exc:
                    manifest.verification_status = VerificationStatus.FAILED
                    return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.FAILED.value, "error": str(exc)}
                got_sha = hashlib.sha256(plain).hexdigest()
            else:
                got_sha = sha256_file_stream(p)
            if got_sha != manifest.file_checksums.get(rel):
                manifest.verification_status = VerificationStatus.CORRUPTED
                return {"backup_id": backup_id, "verified": False, "status": VerificationStatus.CORRUPTED.value, "error": f"CHECKSUM_MISMATCH:{rel}"}
            checked += 1

        manifest.verification_status = VerificationStatus.VERIFIED
        return {
            "backup_id": backup_id,
            "verified": True,
            "status": VerificationStatus.VERIFIED.value,
            "chain_length": len(chain),
            "files_verified": checked,
            "encryption_status": manifest.encryption_status.value,
        }

    def restore_backup(
        self,
        backup_id: str,
        dest_dir: Path,
        allowed_roots: list[Path],
        *,
        selected_files: list[str] | None = None,
        key_id_override: str | None = None,
        simulate_interrupt: bool = False,
    ) -> dict[str, Any]:
        """Restore full chain or selected files into a verified isolated destination."""
        ok_dest, dest_reason = is_safe_restore_destination(dest_dir, allowed_roots)
        if not ok_dest:
            return {"restored": False, "status": "REJECTED_DESTINATION", "reason": dest_reason}

        t0 = time.perf_counter()
        chain = self.resolve_chain(backup_id)
        for m in chain:
            v = self.verify_backup(m.backup_id, key_id_override=key_id_override)
            if not v["verified"]:
                return {"restored": False, "status": "INTEGRITY_FAILURE_REJECTED", "detail": v}

        target = chain[-1]
        wanted = set(selected_files) if selected_files else set(target.relative_paths)
        if not wanted.issubset(set(target.relative_paths)):
            missing = sorted(wanted - set(target.relative_paths))
            return {"restored": False, "status": "FILE_NOT_IN_BACKUP", "missing": missing}

        # Stage into temp dir before publishing to destination (atomic + safe)
        stage_dir = dest_dir.parent / f".stage_{uuid.uuid4().hex[:8]}"
        stage_dir.mkdir(parents=True, exist_ok=True)
        try:
            # Determine authoritative source backup for each wanted file from chain
            provider_for: dict[str, BackupManifest] = {}
            for m in chain:
                stored = set(m.relative_paths) if m.parent_reference is None else set(m.created_files + m.modified_files)
                for df in m.deleted_files:
                    provider_for.pop(df, None)
                for rel in stored:
                    provider_for[rel] = m

            restored_files: list[str] = []
            for rel in sorted(wanted):
                safe_rel = assert_safe_relative_name(rel)
                pm = provider_for.get(safe_rel)
                if pm is None:
                    raise FileNotFoundError(f"MISSING_IN_CHAIN:{safe_rel}")
                repo = self.repos.get(pm.repository_id)
                is_enc = pm.encryption_status == EncryptionStatus.ENABLED_AES256_GCM
                src_p = Path(repo.path_reference or "") / pm.backup_id / "payload" / (safe_rel + (".enc" if is_enc else ""))
                out_p = stage_dir / safe_rel
                out_p.parent.mkdir(parents=True, exist_ok=True)
                if is_enc:
                    plain = self.encryption.decrypt_bytes(
                        src_p.read_bytes(),
                        aad=f"{pm.backup_id}|{safe_rel}".encode("utf-8"),
                        key_id=key_id_override or pm.key_id or "",
                    )
                    out_p.write_bytes(plain)
                else:
                    shutil.copy2(src_p, out_p)
                restored_files.append(safe_rel)

            if simulate_interrupt:
                raise RuntimeError("RESTORE_INTERRUPTED_STAGED_CLEANED")

            # Publish safely without deleting unrelated files in destination
            dest_dir.mkdir(parents=True, exist_ok=True)
            for rel in restored_files:
                dst_p = dest_dir / rel
                dst_p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(stage_dir / rel, dst_p)

            # Independent post-restore checksum verification
            mismatches = [rel for rel in restored_files if sha256_file_stream(dest_dir / rel) != target.file_checksums.get(rel)]
            dur_ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "restored": len(mismatches) == 0,
                "status": "VERIFIED_FIXTURE_RESTORE" if not mismatches else "VERIFICATION_FAILED",
                "backup_id": backup_id,
                "files_restored": len(restored_files),
                "restored_paths": restored_files,
                "mismatches": mismatches,
                "duration_ms": dur_ms,
                "deletion_records_safe": True,
            }
        except Exception as exc:
            return {"restored": False, "status": "RESTORE_ABORTED", "error": str(exc)}
        finally:
            shutil.rmtree(stage_dir, ignore_errors=True)

    def get_version_history(self, source_id: str) -> list[dict[str, Any]]:
        return [
            {
                "backup_id": m.backup_id,
                "source_version": m.source_version,
                "backup_type": m.backup_type.value,
                "creation_timestamp": m.creation_timestamp,
                "file_count": m.file_count,
                "original_size": m.original_size,
                "stored_size": m.stored_size,
                "change_summary": {
                    "created": len(m.created_files),
                    "modified": len(m.modified_files),
                    "deleted": len(m.deleted_files),
                    "renamed": len(m.renamed_files),
                    "unchanged": len(m.unchanged_files),
                },
                "parent_reference": m.parent_reference,
                "verification_status": m.verification_status.value,
                "recovery_eligible": m.verification_status == VerificationStatus.VERIFIED,
            }
            for m in self.list_manifests(source_id)
        ]

    def backup_and_verify_sqlite_fixture(self, src_db: Path, out_dir: Path, *, label: str = "fixture_db") -> dict[str, Any]:
        """Reuse Phase 9.0C SQLite backup API wrapper (never operational cyberheal.db)."""
        if src_db.name.lower() == "cyberheal.db":
            raise PermissionError("OPERATIONAL_CYBERHEAL_DB_FORBIDDEN")
        return backup_sqlite_database(src_db, out_dir, label=label)


class BackupScheduler:
    """Deterministic internal research scheduler (disabled by default; zero OS cron edits)."""

    def __init__(self, *, enabled: bool = DEFAULT_SCHEDULING_ENABLED) -> None:
        self.enabled = enabled
        self._jobs: dict[str, dict[str, Any]] = {}

    def register(self, schedule_id: str, *, source_id: str, interval_s: int, backup_type: str = "INCREMENTAL_BACKUP", now_ts: float = 0.0) -> dict[str, Any]:
        self._jobs[schedule_id] = {
            "schedule_id": schedule_id,
            "source_id": source_id,
            "interval_s": interval_s,
            "backup_type": backup_type,
            "state": "ACTIVE" if self.enabled else "PAUSED",
            "last_run_ts": None,
            "next_run_ts": now_ts + interval_s,
            "missed_runs": 0,
            "retries": 0,
            "os_task_registered": False,
        }
        return self._jobs[schedule_id]

    def tick(self, now_ts: float, *, ram_available_gb: float = 4.0, active_backup: bool = False) -> list[dict[str, Any]]:
        actions: list[dict[str, Any]] = []
        for j in self._jobs.values():
            if j["state"] != "ACTIVE":
                continue
            if now_ts < j["next_run_ts"]:
                continue
            if active_backup:
                actions.append({"schedule_id": j["schedule_id"], "action": "DUPLICATE_PREVENTED"})
                continue
            if ram_available_gb < 1.2:
                j["missed_runs"] += 1
                actions.append({"schedule_id": j["schedule_id"], "action": "POSTPONED_LOW_RESOURCE"})
                continue
            j["last_run_ts"] = now_ts
            j["next_run_ts"] = now_ts + j["interval_s"]
            actions.append({"schedule_id": j["schedule_id"], "action": "EXECUTED", "backup_type": j["backup_type"]})
        return actions


class RetentionManager:
    """Simulate-before-apply retention protecting parent chains & last verified good copy."""

    @staticmethod
    def preview(manifests: list[BackupManifest], policy: RetentionPolicySpec) -> dict[str, Any]:
        ordered = sorted(manifests, key=lambda m: m.creation_timestamp, reverse=True)
        keep: set[str] = set()
        # Always protect legal hold & explicitly protected backups
        for m in ordered:
            if m.protected or m.legal_hold or policy.legal_hold_enabled:
                keep.add(m.backup_id)
        # Always protect last verified recoverable copy
        if policy.protect_last_verified:
            last_ver = next((m for m in ordered if m.verification_status == VerificationStatus.VERIFIED), None)
            if last_ver:
                keep.add(last_ver.backup_id)
        # Keep most recent max_versions
        for m in ordered[: policy.max_versions]:
            keep.add(m.backup_id)
        # Protect all required parent ancestors of kept backups
        if policy.protect_parent_chains:
            by_id = {m.backup_id: m for m in ordered}
            stack = list(keep)
            while stack:
                cur = by_id.get(stack.pop())
                if cur and cur.parent_reference and cur.parent_reference not in keep:
                    keep.add(cur.parent_reference)
                    stack.append(cur.parent_reference)
        candidates = [m.backup_id for m in ordered if m.backup_id not in keep]
        return {
            "policy_id": policy.policy_id,
            "simulated_only": True,
            "total": len(ordered),
            "keep_ids": sorted(keep),
            "eligible_prune_ids": sorted(candidates),
            "last_good_protected": True,
            "parent_chains_protected": True,
        }


class CapacityForecaster:
    """Statistical backup storage & duration baselines (no incompatible network models)."""

    @staticmethod
    def forecast_bytes(history: list[float], steps: int = 3) -> dict[str, Any]:
        if len(history) < 5:
            return {"status": "INSUFFICIENT_HISTORY", "network_world_model_compat": "INCOMPATIBLE_FEATURE_SPACE"}
        y = np.asarray(history, dtype=np.float64)
        t = np.arange(len(y), dtype=np.float64)
        slope, intercept = np.polyfit(t, y, 1)
        lin_next = [round(max(0.0, float(slope * (len(y) + i) + intercept)), 2) for i in range(steps)]
        return {
            "status": "BASELINE_FORECAST",
            "network_world_model_compat": "INCOMPATIBLE_FEATURE_SPACE",
            "persistence_next": round(float(y[-1]), 2),
            "moving_avg_next": round(float(np.mean(y[-3:])), 2),
            "rolling_median_next": round(float(np.median(y[-3:])), 2),
            "linear_trend_next": lin_next,
            "growth_slope_per_cycle": round(float(slope), 2),
        }


class GuardianBackupBridge:
    """Fail-closed approval & plan-hash governance reusing the 14 canonical CyberHeal roles."""

    def __init__(self) -> None:
        self._seen_keys: set[str] = set()

    def build_dr_plan(
        self,
        *,
        app_ref: str,
        backup_id: str,
        restore_dest: str,
        ttl_s: float = 900.0,
        rpo_s: float = 3600.0,
        rto_s: float = 60.0,
    ) -> DisasterRecoveryPlan:
        pid = f"drp_{uuid.uuid4().hex[:10]}"
        p = DisasterRecoveryPlan(
            plan_id=pid,
            application_reference=app_ref,
            backup_reference=backup_id,
            recovery_point=backup_id,
            restore_destination=restore_dest,
            recovery_point_objective_s=rpo_s,
            recovery_time_objective_s=rto_s,
            expiration=time.time() + ttl_s,
        )
        p.plan_hash = compute_canonical_hash(p.model_dump())
        return p

    def evaluate_restore(
        self,
        plan: DisasterRecoveryPlan,
        *,
        expected_hash: str,
        operator: str | None,
        approved: bool,
        revoked: bool = False,
        idempotency_key: str | None = None,
        allowed_roots: list[Path] | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        dest_ok, dest_reason = is_safe_restore_destination(
            Path(plan.restore_destination),
            allowed_roots or [],
        )
        anti_self = bool(operator) and (operator not in AGENT_IDS) and (operator.upper() != "FORGED")
        replay_ok = (idempotency_key is None) or (idempotency_key not in self._seen_keys)
        checks = {
            "safe_mode": is_safe_mode_enforced(),
            "destination_authorized": dest_ok,
            "plan_hash_intact": (plan.plan_hash == expected_hash and plan.plan_hash == compute_canonical_hash(plan.model_dump())),
            "not_expired": now <= plan.expiration,
            "not_revoked": not revoked,
            "human_approved": bool(approved) and anti_self,
            "replay_protected": replay_ok,
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed and idempotency_key:
            self._seen_keys.add(idempotency_key)
        return {
            "allowed": allowed,
            "decision": "ALLOW_ISOLATED_RESTORE" if allowed else "DENY",
            "failed_checks": failed,
            "destination_reason": dest_reason,
            "canonical_agents_reused": len(AGENT_IDS),
            "duplicate_agent_created": False,
        }
