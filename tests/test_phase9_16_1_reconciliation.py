"""Phase 9.16.1 Reconciliation Tests for IG01-IG60 & Synthetic Identity Isolation."""

from __future__ import annotations

import hashlib
import tempfile
from collections import Counter
from pathlib import Path

from shield_rca.v3.identity_governance.access_and_zero_trust import (
    evaluate_session_posture,
    resolve_effective_access,
)
from shield_rca.v3.identity_governance.certification_twin_guardian import IdentityDigitalTwin
from shield_rca.v3.identity_governance.experiments_ig01_ig60 import run_ig01_to_ig60
from shield_rca.v3.identity_governance.providers_and_lifecycle import import_sanitized_directory_records
from shield_rca.v3.identity_intelligence.privacy import pseudonymize_identity


def test_p9161_ig01_ig60_mutually_exclusive_audit():
    res = run_ig01_to_ig60()
    rows = res["scenarios"]
    assert len(rows) == 60
    cnt = Counter(r["evidence_class"] for r in rows)
    assert sum(cnt.values()) == 60
    assert cnt["POLICY_REJECTION"] == 19
    assert all(r["expected"] and r["actual"] for r in rows)


def test_p9161_synthetic_isolation_and_before_after_recovery(tmp_path: Path):
    # Cross-tenant pseudonymization strictly isolated
    assert pseudonymize_identity("admin", namespace="ns1") != pseudonymize_identity("admin", namespace="ns2")
    imp = import_sanitized_directory_records(
        [{"username": "op_fake", "mfa_state": "REGISTERED", "password": "drop_me", "token": "drop_me"}],
        tenant_namespace="syn_only",
    )
    assert imp["passwords_stored"] == 0
    assert imp["records"][0]["mfa_enforced"] is False
    assert evaluate_session_posture({"user": "op_fake"})["status"] == "SESSION_RECONSTRUCTION_UNSUPPORTED"

    # Explicit deny overrides allow + circular membership safely bounded
    ea = resolve_effective_access(
        "u1",
        [{"permission": "p:admin", "effect": "DENY"}],
        {"u1": ["g1"], "g1": ["g2"], "g2": ["g1"]},
        {"g2": [{"permission": "p:admin", "effect": "ALLOW"}, {"permission": "p:read", "effect": "ALLOW"}]},
    )
    assert "p:admin" not in ea["effective_permissions"]
    assert "p:read" in ea["effective_permissions"]
    assert ea["circular_group_detected"] is True

    # Before & after checksum-verified identity fixture recovery
    fx = tmp_path / "fx"
    fx.mkdir()
    orig = fx / "identities.json"
    orig.write_text('{"tenant":"syn_only","count":1}', encoding="utf-8")
    before_sha = hashlib.sha256(orig.read_bytes()).hexdigest()
    rst = IdentityDigitalTwin.backup_and_verify_fixture_recovery(fx, tmp_path / "bkp", tmp_path / "rst")
    after_sha = hashlib.sha256((tmp_path / "rst" / "restored" / "identities.json").read_bytes()).hexdigest()
    assert rst["backup_verified"] is True and rst["restored"] is True
    assert before_sha == after_sha
