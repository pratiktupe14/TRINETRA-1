"""Phase 9.15.1 Expanded Quarantine & EP01-EP50 Mutual-Exclusivity Reconciliation Tests."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from shield_rca.v3.endpoint_protection import (
    GuardianProtectionBridge,
    ReversibleFixtureQuarantine,
)
from shield_rca.v3.endpoint_protection.config import ContainmentProposalType
from shield_rca.v3.endpoint_protection.experiments_ep01_ep50 import run_ep01_to_ep50


def test_p9151_ep01_ep50_mutually_exclusive_partition():
    res = run_ep01_to_ep50()
    rows = res["scenarios"]
    assert len(rows) == 50
    by_class: dict[str, int] = {}
    for r in rows:
        ec = r["evidence_class"]
        by_class[ec] = by_class.get(ec, 0) + 1
    # Every scenario has EXACTLY ONE primary evidence_class -> sum MUST equal 50
    assert sum(by_class.values()) == 50
    assert by_class.get("POLICY_REJECTION", 0) == 16
    assert by_class.get("SIMULATED", 0) == 9


def test_p9151_expanded_fixture_quarantine_edge_cases(tmp_path: Path):
    fx = tmp_path / "fx"
    fx.mkdir()
    vault = tmp_path / "vault"
    qr = ReversibleFixtureQuarantine(fx, vault)
    unrelated = fx / "user_keep.txt"
    unrelated.write_bytes(b"UNRELATED_KEEP")
    keep_sha = hashlib.sha256(unrelated.read_bytes()).hexdigest()

    # 1. Empty benign fixture
    f_empty = fx / "empty.txt"
    f_empty.write_bytes(b"")
    q_e = qr.quarantine(f_empty, proposal_id="p_empty", approved=True)
    assert q_e["quarantined"] is True
    assert qr.restore(q_e["record"]["quarantine_id"])["restored"] is True

    # 2. Unicode filename fixture
    f_uni = fx / "benign_éàü_fixture.txt"
    f_uni.write_text("unicode content", encoding="utf-8")
    q_u = qr.quarantine(f_uni, proposal_id="p_uni", approved=True)
    assert q_u["quarantined"] is True
    assert qr.restore(q_u["record"]["quarantine_id"])["restored"] is True

    # 3. Duplicate content fixture
    f_d1 = fx / "dup1.txt"
    f_d2 = fx / "dup2.txt"
    f_d1.write_text("SAME", encoding="utf-8")
    f_d2.write_text("SAME", encoding="utf-8")
    q_d1 = qr.quarantine(f_d1, proposal_id="p_d1", approved=True)
    assert q_d1["quarantined"] is True and f_d2.exists()

    # 4. Bounded larger fixture (2 MB)
    f_big = fx / "big_2mb.bin"
    f_big.write_bytes(b"A" * (2 * 1024 * 1024))
    q_b = qr.quarantine(f_big, proposal_id="p_big", approved=True)
    assert q_b["quarantined"] is True
    assert qr.restore(q_b["record"]["quarantine_id"])["restored"] is True

    # 5. Tampered vault fails integrity verification on restore
    f_tam = fx / "tamper.txt"
    f_tam.write_text("GOOD", encoding="utf-8")
    q_t = qr.quarantine(f_tam, proposal_id="p_tam", approved=True)
    (vault / q_t["record"]["vault_file"]).write_bytes(b"CORRUPTED")
    r_tam = qr.restore(q_t["record"]["quarantine_id"])
    assert r_tam["restored"] is False and r_tam["status"] == "CHECKSUM_MISMATCH_ESCALATED"

    # 6. Missing vault file escalated cleanly
    (vault / q_t["record"]["vault_file"]).unlink()
    r_miss = qr.restore(q_t["record"]["quarantine_id"])
    assert r_miss["restored"] is False and r_miss["status"] == "CORRUPTED_OR_MISSING_VAULT"

    # 7. Unregistered target outside fixture root rejected
    outside = tmp_path / "outside.txt"
    outside.write_text("OUT", encoding="utf-8")
    q_out = qr.quarantine(outside, proposal_id="p_out", approved=True)
    assert q_out["quarantined"] is False and q_out["status"] == "REJECTED_PATH"

    # 8. Expired authorization denied by Guardian
    g = GuardianProtectionBridge()
    p_exp = g.build_proposal(proposal_type=ContainmentProposalType.FIXTURE_QUARANTINE, target_fixture_id="f", expected_benefit="b", ttl_s=-10)
    assert g.evaluate(p_exp, expected_hash=p_exp.plan_hash, operator="alice", approved=True)["allowed"] is False

    # 9. Unrelated file strictly untouched!
    assert hashlib.sha256(unrelated.read_bytes()).hexdigest() == keep_sha
