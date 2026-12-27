"""TRINETRA v2.0 Phase 7.7 — Backup Intelligence, Ransomware Assessment & Data Recovery."""

from .engine import (
    assess_ransomware_behaviour,
    create_versioned_backup,
    restore_from_verified_backup,
    verify_backup_integrity,
)
from .guardian_backup import BackupGuardianDecision, GuardianDataRecoveryPolicy
from .models import (
    BackupManifest,
    BackupProviderState,
    DataRecoveryPlan,
    DataVerificationStatus,
    ProtectionScope,
    RansomwareAssessment,
    RansomwarePosture,
    RecoveryPointRecord,
    RecoveryPointStatus,
    compute_data_recovery_plan_hash,
    export_protected_data_schema,
)
from .providers import discover_backup_providers
from .service import BackupRecoveryService, get_backup_recovery_service
from .store import BackupRecoveryStore

__all__ = [
    "BackupGuardianDecision",
    "BackupManifest",
    "BackupProviderState",
    "BackupRecoveryService",
    "BackupRecoveryStore",
    "DataRecoveryPlan",
    "DataVerificationStatus",
    "GuardianDataRecoveryPolicy",
    "ProtectionScope",
    "RansomwareAssessment",
    "RansomwarePosture",
    "RecoveryPointRecord",
    "RecoveryPointStatus",
    "assess_ransomware_behaviour",
    "compute_data_recovery_plan_hash",
    "create_versioned_backup",
    "discover_backup_providers",
    "export_protected_data_schema",
    "get_backup_recovery_service",
    "restore_from_verified_backup",
    "verify_backup_integrity",
]
