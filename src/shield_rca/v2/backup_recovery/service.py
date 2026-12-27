"""Backup & Data Recovery Orchestration Service (Phase 7.7)."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from ..protected_guard import is_protected_artifact_path
from .engine import (
    assess_ransomware_behaviour,
    create_versioned_backup,
    restore_from_verified_backup,
    verify_backup_integrity,
)
from .guardian_backup import GuardianDataRecoveryPolicy
from .models import (
    BackupManifest,
    DataRecoveryPlan,
    ProtectionScope,
    RecoveryPointRecord,
)
from .providers import discover_backup_providers
from .store import BackupRecoveryStore

DEFAULT_BACKUP_REPO = Path("artifacts/backup_recovery/repo")


class BackupRecoveryService:
    def __init__(
        self,
        store: BackupRecoveryStore | None = None,
        guardian: GuardianDataRecoveryPolicy | None = None,
        repo_root: str | Path | None = None,
    ) -> None:
        self.store = store or BackupRecoveryStore()
        self.guardian = guardian or GuardianDataRecoveryPolicy()
        env_repo = os.getenv("TRINETRA_BACKUP_REPO_DIR", "").strip()
        self.repo_root = Path(repo_root or env_repo or DEFAULT_BACKUP_REPO)
        self.repo_root.mkdir(parents=True, exist_ok=True)

    def register_scope(self, scope: ProtectionScope, *, owner_authorized: bool = False) -> dict[str, Any]:
        if not owner_authorized:
            raise PermissionError("Explicit owner authorization required to register a backup scope.")
        p = Path(scope.authorized_dir).resolve()
        if p == Path(p.anchor):
            raise ValueError("Refusing to register a root drive as backup scope.")
        if is_protected_artifact_path(p):
            raise PermissionError("Refusing to register a protected TRINETRA artifact as backup scope.")
        d = scope.model_dump()
        d["authorized_dir"] = str(p)
        d["owner_authorized"] = True
        d["auto_delete_enabled"] = False
        self.store.save_scope(d)
        self.store.audit("SCOPE_REGISTERED", scope.scope_id, f"name={scope.display_name}")
        return d

    def run_backup(self, scope_id: str) -> dict[str, Any]:
        raw = self.store.get_scope(scope_id)
        if not raw:
            raise ValueError("Protection scope not registered.")
        scope = ProtectionScope(**raw)
        existing = [b for b in self.store.list_backups(limit=200) if b["scope_id"] == scope_id]
        next_ver = max((int(b["version_number"]) for b in existing), default=0) + 1
        manifest = create_versioned_backup(scope, self.repo_root, next_ver)
        md = manifest.model_dump()
        self.store.save_backup(md)
        rp = RecoveryPointRecord(
            backup_id=manifest.backup_id,
            scope_id=scope_id,
            version_number=next_ver,
            last_verified_ts=time.time(),
            file_count=manifest.file_count,
            total_bytes=manifest.total_bytes,
            status=manifest.integrity_status,
        )
        rpd = rp.model_dump()
        self.store.save_recovery_point(rpd)
        raw["last_backup_id"] = manifest.backup_id
        raw["last_verified_recovery_point_id"] = rp.recovery_point_id
        self.store.save_scope(raw)
        self.store.audit("BACKUP_CREATED", manifest.backup_id, f"scope={scope_id} v={next_ver} files={manifest.file_count}")
        return {"backup": md, "recovery_point": rpd}

    def verify_backup(self, backup_id: str) -> dict[str, Any]:
        raw = self.store.get_backup(backup_id)
        if not raw:
            raise ValueError("Backup not found.")
        return verify_backup_integrity(BackupManifest(**raw))

    def assess_ransomware(
        self,
        scope_id: str,
        *,
        modifications: int,
        renames: int,
        deletions: int,
        evidence_refs: list[str],
        provider_confirmed_threat: bool = False,
    ) -> dict[str, Any]:
        rec = assess_ransomware_behaviour(
            scope_id,
            modifications=modifications,
            renames=renames,
            deletions=deletions,
            evidence_refs=evidence_refs,
            provider_confirmed_threat=provider_confirmed_threat,
        )
        d = rec.model_dump()
        self.store.save_assessment(d)
        self.store.audit("RANSOMWARE_ASSESSED", rec.assessment_id, f"scope={scope_id} posture={rec.posture.value}")
        return d

    def execute_restoration(
        self,
        plan: DataRecoveryPlan,
        *,
        expected_plan_hash: str,
        simulate_failure: bool = False,
    ) -> dict[str, Any]:
        raw_scope = self.store.get_scope(plan.scope_id)
        scope = ProtectionScope(**raw_scope) if raw_scope else None
        raw_bkp = self.store.get_backup(plan.backup_id)
        bkp = BackupManifest(**raw_bkp) if raw_bkp else None
        integrity = verify_backup_integrity(bkp) if bkp else {"ok": False}

        dec = self.guardian.evaluate(
            plan,
            scope,
            expected_plan_hash=expected_plan_hash,
            recovery_point_available=bkp is not None,
            manifest_intact=integrity["ok"],
            content_intact=integrity["ok"],
        )
        self.store.save_plan(plan.model_dump())
        if not dec.allowed:
            self.store.audit("RESTORE_BLOCKED", plan.plan_id, dec.reason)
            return {"allowed": False, "guardian": dec.to_dict()}

        assert bkp is not None
        res = restore_from_verified_backup(
            bkp,
            Path(plan.restore_destination),
            selected_files=plan.affected_files,
            simulate_failure=simulate_failure,
        )
        res["plan_id"] = plan.plan_id
        res["created_ts"] = time.time()
        self.store.save_restoration(res)
        self.store.audit("RESTORE_EXECUTED", plan.plan_id, f"status={res['verification_status']}")
        return {"allowed": True, "guardian": dec.to_dict(), "restoration": res}

    def get_overview(self) -> dict[str, Any]:
        return {
            "safe_mode": True,
            "auto_delete_enabled": False,
            "immutable_backup_available": False,
            "providers": discover_backup_providers(),
            "scopes_count": len(self.store.list_scopes()),
            "backups_count": len(self.store.list_backups()),
            "recovery_points_count": len(self.store.list_recovery_points()),
            "ransomware_assessments_count": len(self.store.list_assessments()),
            "restorations_count": len(self.store.list_restorations()),
        }


_singleton_backup: BackupRecoveryService | None = None


def get_backup_recovery_service() -> BackupRecoveryService:
    global _singleton_backup
    if _singleton_backup is None:
        _singleton_backup = BackupRecoveryService()
    return _singleton_backup
