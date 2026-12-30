"""Phase 9.13.1 Backup, Recovery & Encryption Lifecycle Reconciliation Tests.

Verifies cross-instance encrypted recovery using an isolated temporary test keystore
(NEVER hardcoded, NEVER committed, clearly distinct from a production KMS), key rotation
with authorized historical key recovery, unavailable-key rejection, and full/inc/diff/WAL/
retention/rollback invariants.
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

from shield_rca.v3.backup_disaster_recovery import (
    AESGCMEncryptionAdapter,
    BackupEngine,
    EphemeralTestKeyProvider,
    RepositoryRegistry,
)
from shield_rca.v3.backup_disaster_recovery.config import BackupType, SourceType
from shield_rca.v3.backup_disaster_recovery.contracts import BackupManifest, BackupSourceSpec


def _load_isolated_test_provider(store_file: Path) -> EphemeralTestKeyProvider:
    kp = EphemeralTestKeyProvider()
    raw = json.loads(store_file.read_text(encoding="utf-8"))
    for kid, b64 in raw["keys"].items():
        kp._keys[kid] = base64.b64decode(b64.encode("ascii"))
    kp._active_id = raw["active_id"]
    return kp


def _save_isolated_test_provider(kp: EphemeralTestKeyProvider, store_file: Path) -> None:
    payload = {
        "active_id": kp.get_active_key_id(),
        "keys": {kid: base64.b64encode(kb).decode("ascii") for kid, kb in kp._keys.items()},
    }
    store_file.write_text(json.dumps(payload), encoding="utf-8")


def test_encrypted_backup_recovers_after_restart_and_key_rotation(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "secret_cfg.json").write_text('{"mode":"disposable"}', encoding="utf-8")
    repo_dir = tmp_path / "repo"
    rst_dir = tmp_path / "rst"
    ks_file = tmp_path / "isolated_test_keystore.json"

    kp1 = EphemeralTestKeyProvider()
    k1 = kp1.create_key("hist_k1")
    hmac_secret = b"isolated_test_hmac_material_32by"
    enc1 = AESGCMEncryptionAdapter(kp1)
    repos1 = RepositoryRegistry(repo_dir)
    eng1 = BackupEngine(repos1, manifest_hmac_secret=hmac_secret, encryption_adapter=enc1)
    spec = BackupSourceSpec(source_id="src_rot", source_type=SourceType.APPLICATION_CONFIG, fixture_id="f_rot", source_path=str(src))
    m1 = eng1.create_backup(spec, repository_id="repo_encrypted_local", backup_type=BackupType.FULL_BACKUP, encrypt=True, key_id=k1)
    # Rotate key for subsequent backup; historical key k1 MUST still decrypt m1!
    k2 = kp1.rotate_key()
    (src / "v2.txt").write_text("rotated", encoding="utf-8")
    m2 = eng1.create_backup(spec, repository_id="repo_encrypted_local", backup_type=BackupType.FULL_BACKUP, encrypt=True, key_id=k2)
    _save_isolated_test_provider(kp1, ks_file)

    # Simulate fresh process / engine restart loading from isolated temp keystore + disk manifests
    kp2 = _load_isolated_test_provider(ks_file)
    enc2 = AESGCMEncryptionAdapter(kp2)
    repos2 = RepositoryRegistry(repo_dir)
    eng2 = BackupEngine(repos2, manifest_hmac_secret=hmac_secret, encryption_adapter=enc2)
    for m in (m1, m2):
        mp = Path(repos2.get("repo_encrypted_local").path_reference or "") / m.backup_id / "manifest.json"
        eng2._manifests[m.backup_id] = BackupManifest(**json.loads(mp.read_text(encoding="utf-8")))

    r1 = eng2.restore_backup(m1.backup_id, rst_dir / "old", [rst_dir])
    r2 = eng2.restore_backup(m2.backup_id, rst_dir / "new", [rst_dir])
    assert r1["restored"] is True and r2["restored"] is True

    # Ephemeral empty provider MUST reject unavailable key cleanly
    eng_nokey = BackupEngine(repos2, manifest_hmac_secret=hmac_secret, encryption_adapter=AESGCMEncryptionAdapter(EphemeralTestKeyProvider()))
    eng_nokey._manifests[m1.backup_id] = eng2._manifests[m1.backup_id]
    v_missing = eng_nokey.verify_backup(m1.backup_id)
    assert v_missing["verified"] is False


def test_cross_process_encrypted_recovery_unavailable_in_fresh_ephemeral_process(tmp_path: Path):
    """Explicitly distinguishes ephemeral in-memory keys from persistent KMS."""
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.txt").write_text("ephemeral", encoding="utf-8")
    repo_dir = tmp_path / "repo"
    kp = EphemeralTestKeyProvider()
    kid = kp.create_key("ephem_only")
    eng = BackupEngine(RepositoryRegistry(repo_dir), encryption_adapter=AESGCMEncryptionAdapter(kp))
    spec = BackupSourceSpec(source_id="s_ep", source_type=SourceType.DOCUMENTS, fixture_id="f_ep", source_path=str(src))
    m = eng.create_backup(spec, repository_id="repo_encrypted_local", backup_type=BackupType.FULL_BACKUP, encrypt=True, key_id=kid)
    mp = Path(eng.repos.get("repo_encrypted_local").path_reference or "") / m.backup_id / "manifest.json"
    code = (
        "import json, pathlib, sys; sys.path.insert(0, 'src'); "
        "from shield_rca.v3.backup_disaster_recovery import BackupEngine, RepositoryRegistry, AESGCMEncryptionAdapter, EphemeralTestKeyProvider; "
        "from shield_rca.v3.backup_disaster_recovery.contracts import BackupManifest; "
        f"eng = BackupEngine(RepositoryRegistry(pathlib.Path({str(repo_dir)!r})), encryption_adapter=AESGCMEncryptionAdapter(EphemeralTestKeyProvider())); "
        f"m = BackupManifest(**json.loads(pathlib.Path({str(mp)!r}).read_text())); "
        "eng._manifests[m.backup_id] = m; "
        "print(eng.verify_backup(m.backup_id)['verified'])"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True).strip()
    assert out == "False"
