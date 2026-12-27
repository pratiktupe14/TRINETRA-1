"""Phase 7.4 Automated Test Suite — Code Security & Secure Code Healing."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v2.code_security import (
    CodeSecurityService,
    CodeSecurityStore,
    GuardianCodePolicy,
    PatchProposal,
    export_vulnerability_schema,
)
from shield_rca.v2.code_security.scanners import (
    discover_scanner_capabilities,
    generate_cyclonedx_sbom,
    parse_dependencies,
    scan_repository_sast,
    scan_repository_secrets,
)


def _create_fixture_repo(base: Path) -> tuple[Path, str]:
    repo = base / "fixture_app"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "app.py").write_text(
        "\n".join(
            [
                "import ast",
                "import hashlib",
                "import pickle",
                "import sqlite3",
                "import subprocess",
                "import yaml",
                "",
                "def load_cfg(raw):",
                "    return yaml.load(raw)",
                "",
                "def digest(data):",
                "    return hashlib.md5(data).hexdigest()",
                "",
                "def run_cmd(cmd):",
                "    return subprocess.run(cmd, shell=True)",
                "",
                "def calc(expr):",
                "    return eval(expr)",
                "",
                "def deserialize(blob):",
                "    return pickle.loads(blob)",
                "",
                "def query(conn, name):",
                '    return conn.execute(f"SELECT * FROM users WHERE name = \'{name}\'")',
                "",
            ]
        ),
        encoding="utf-8",
    )
    fake_secret = "FAKE_TEST_PASSWORD_DO_NOT_USE_12345"
    (repo / "config_sample.py").write_text(f'api_secret = "{fake_secret}"\n', encoding="utf-8")
    (repo / "requirements.txt").write_text("fastapi==0.115.0\npyyaml==6.0.2\n# comment\n", encoding="utf-8")
    (repo / "package.json").write_text(json.dumps({"name": "fixture", "dependencies": {"react": "^18.2.0"}}), encoding="utf-8")
    return repo, fake_secret


def _make_service(tmp_path: Path) -> CodeSecurityService:
    db_path = tmp_path / "codesec_test.db"
    return CodeSecurityService(store=CodeSecurityStore(db_path), guardian=GuardianCodePolicy())


def test_repo_registration_authorization_and_root_rejection(tmp_path: Path) -> None:
    repo, _ = _create_fixture_repo(tmp_path)
    svc = _make_service(tmp_path)
    with pytest.raises(PermissionError):
        svc.register_repository("unauth", repo, authorized=False)
    anchor = Path(tmp_path.resolve().anchor)
    with pytest.raises(ValueError):
        svc.register_repository("root", anchor, authorized=True)
    rec = svc.register_repository("fixture", repo, authorized=True)
    assert rec["repo_id"].startswith("REPO-")
    assert rec["scan_authorized"] is True
    assert rec["repair_authorized"] is False


def test_sast_dedup_secrets_redacted_deps_and_sbom(tmp_path: Path) -> None:
    repo, fake_secret = _create_fixture_repo(tmp_path)
    svc = _make_service(tmp_path)
    rec = svc.register_repository("fixture", repo, authorized=True)

    r1 = svc.scan_repository(rec["repo_id"])
    assert r1["new_findings"] >= 6
    assert r1["secrets_redacted"] >= 1
    assert r1["dependencies"] == 3

    # Re-scan must deduplicate existing findings
    r2 = svc.scan_repository(rec["repo_id"])
    assert r2["new_findings"] == 0
    assert r2["duplicate_findings"] == r1["new_findings"]

    rules = {f["rule_id"] for f in svc.store.list_findings()}
    for expected in (
        "PY-UNSAFE-YAML",
        "PY-WEAK-HASH",
        "PY-SHELL-TRUE",
        "PY-EVAL-EXEC",
        "PY-UNSAFE-PICKLE",
        "PY-SQL-CONCAT",
    ):
        assert expected in rules

    # Strict redaction check: raw fake secret must NOT appear anywhere in findings, secrets, or audit
    secrets = svc.store.list_secrets()
    assert secrets
    for s in secrets:
        assert s["redacted_preview"] == "[REDACTED]"
        assert len(s["fingerprint_sha256"]) == 64
        assert fake_secret not in json.dumps(s)
    assert fake_secret not in json.dumps(svc.store.list_findings())
    assert fake_secret not in json.dumps(svc.store.list_audit())

    sboms = svc.store.list_sboms()
    assert len(sboms) >= 1
    assert sboms[0]["bomFormat"] == "CycloneDX"
    assert sboms[0]["specVersion"] == "1.5"
    assert sboms[0]["components_count"] == 3


def test_patch_proposal_isolated_repair_and_rollback(tmp_path: Path) -> None:
    repo, _ = _create_fixture_repo(tmp_path)
    orig_app = (repo / "app.py").read_text(encoding="utf-8")
    svc = _make_service(tmp_path)
    rec = svc.register_repository("fixture", repo, authorized=True)
    svc.scan_repository(rec["repo_id"])

    yaml_finding = next(f for f in svc.store.list_findings() if f["rule_id"] == "PY-UNSAFE-YAML")
    prop = svc.propose_patch_for_finding(yaml_finding["finding_id"])
    assert prop["diagnosis"]["provider"] == "deterministic_local_analyzer"
    patch = prop["patch"]
    assert patch is not None
    assert patch["mode"] == "DETERMINISTIC"
    assert "yaml.safe_load(" in patch["unified_diff"]

    ws = tmp_path / "isolated_ws"
    blocked = svc.validate_patch_isolated(patch["patch_id"], ws, approval_ref=None, idempotency_key="idem-no-approval")
    assert blocked["allowed"] is False
    assert "approval_present" in blocked["guardian"]["reason"]

    ok = svc.validate_patch_isolated(patch["patch_id"], ws, approval_ref="APR-TEST-1", idempotency_key="idem-ok-1")
    assert ok["allowed"] is True
    assert ok["repair_run"]["source_repo_modified"] is False
    assert ok["repair_run"]["pushed_or_merged"] is False
    assert (repo / "app.py").read_text(encoding="utf-8") == orig_app
    assert "yaml.safe_load(" in (ws / "app.py").read_text(encoding="utf-8")

    # Duplicate idempotency must be blocked
    dup = svc.validate_patch_isolated(patch["patch_id"], ws, approval_ref="APR-TEST-1", idempotency_key="idem-ok-1")
    assert dup["allowed"] is False
    assert "not_duplicate_idempotency" in dup["guardian"]["reason"]

    # Rollback removes isolated workspace
    rb = svc.rollback_repair(patch["patch_id"], ws)
    assert rb["status"] == "ROLLED_BACK"
    assert rb["workspace_removed"] is True


def test_guardian_code_policy_fail_closed_checks() -> None:
    policy = GuardianCodePolicy()
    policy.register_repo("REPO-1")

    def _patch(**overrides) -> PatchProposal:
        base = dict(
            finding_ids=["VULN-1"],
            repo_id="REPO-1",
            source_commit="abc123",
            affected_files=["app.py"],
            unified_diff="-yaml.load(x)\n+yaml.safe_load(x)\n",
            explanation="safe yaml",
            expected_security_improvement="CWE-502",
            test_plan=["syntax_ast_check"],
            patch_hash="h1",
        )
        base.update(overrides)
        return PatchProposal(**base)

    # Protected file
    d = policy.evaluate(patch=_patch(affected_files=["models/best_model.pt"]), idempotency_key="k1", current_commit="abc123", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "authorized_file_scope" in d.reason
    # Test disabling
    d = policy.evaluate(patch=_patch(unified_diff="+@pytest.mark.skip\n"), idempotency_key="k2", current_commit="abc123", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "no_test_disabling" in d.reason
    # Auth weakening
    d = policy.evaluate(patch=_patch(unified_diff="+SAFE_MODE=False\n"), idempotency_key="k3", current_commit="abc123", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "no_auth_weakening" in d.reason
    # Scanner suppression
    d = policy.evaluate(patch=_patch(unified_diff="+x = eval(y)  # nosec\n"), idempotency_key="k4", current_commit="abc123", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "no_scanner_suppression" in d.reason
    # Tampered hash
    d = policy.evaluate(patch=_patch(), idempotency_key="k5", current_commit="abc123", expected_patch_hash="WRONG", approval_present=True)
    assert not d.allowed and "patch_hash_intact" in d.reason
    # Stale commit
    d = policy.evaluate(patch=_patch(), idempotency_key="k6", current_commit="stale999", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "source_commit_verified" in d.reason
    # Push/merge
    d = policy.evaluate(patch=_patch(), idempotency_key="k7", current_commit="abc123", expected_patch_hash="h1", approval_present=True, allows_push_or_merge=True)
    assert not d.allowed and "no_git_push_or_merge" in d.reason
    # Unauthorized deps
    d = policy.evaluate(patch=_patch(), idempotency_key="k8", current_commit="abc123", expected_patch_hash="h1", approval_present=True, adds_unauthorized_deps=True)
    assert not d.allowed and "no_unauthorized_deps" in d.reason
    # Dirty working tree
    d = policy.evaluate(patch=_patch(), idempotency_key="k9", current_commit="abc123", expected_patch_hash="h1", approval_present=True, working_tree_clean=False)
    assert not d.allowed and "working_tree_clean" in d.reason
    # Expired / revoked approval
    d = policy.evaluate(patch=_patch(), idempotency_key="k10", current_commit="abc123", expected_patch_hash="h1", approval_present=True, approval_expired=True)
    assert not d.allowed and "approval_not_expired" in d.reason
    d = policy.evaluate(patch=_patch(), idempotency_key="k11", current_commit="abc123", expected_patch_hash="h1", approval_present=True, approval_revoked=True)
    assert not d.allowed and "approval_not_revoked" in d.reason
    # Unauthorized repo
    d = policy.evaluate(patch=_patch(repo_id="REPO-UNAUTH"), idempotency_key="k12", current_commit="abc123", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "authorized_repository" in d.reason
    # Emergency stop
    policy.set_emergency_stop(True)
    d = policy.evaluate(patch=_patch(), idempotency_key="k13", current_commit="abc123", expected_patch_hash="h1", approval_present=True)
    assert not d.allowed and "not_emergency_stopped" in d.reason


def test_store_integrity_and_schema_export(tmp_path: Path) -> None:
    db_path = tmp_path / "integrity.db"
    store = CodeSecurityStore(db_path)
    store.audit("INIT", "REPO-X", "ok")
    with sqlite3.connect(str(db_path)) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    schema = export_vulnerability_schema(tmp_path / "schema.json")
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert (tmp_path / "schema.json").is_file()


def test_api_routes_auth_and_overview(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TRINETRA_CODESEC_DB_PATH", str(tmp_path / "api_codesec.db"))
    import shield_rca.v2.code_security.service as svc_mod
    svc_mod._singleton_codesec = None

    from api.main import app
    client = TestClient(app)

    r_ov = client.get("/api/v1/code-security/overview")
    assert r_ov.status_code == 200
    body = r_ov.json()
    assert body["safe_mode"] is True
    assert body["auto_push_or_merge_enabled"] is False

    for path, payload in (
        ("/api/v1/code-security/repositories/register", {"display_name": "x", "local_path": str(tmp_path), "authorized": False}),
        ("/api/v1/code-security/scan", {"repo_id": "REPO-NONE"}),
        ("/api/v1/code-security/patches/propose", {"finding_id": "VULN-NONE"}),
        ("/api/v1/code-security/repairs/validate-isolated", {"patch_id": "P-1", "workspace_dir": str(tmp_path / "w"), "idempotency_key": "k"}),
        ("/api/v1/code-security/repairs/P-1/rollback", {"workspace_dir": str(tmp_path / "w")}),
    ):
        resp = client.post(path, json=payload)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated POST {path}, got {resp.status_code}"


def test_protected_artifacts_sha256_preserved() -> None:
    manifest_path = ROOT / "docs" / "TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest["protected_artifacts"]
    assert isinstance(entries, dict) and len(entries) == 9
    for rel_path, meta in entries.items():
        p = ROOT / rel_path
        assert p.is_file(), f"Missing protected artifact: {p}"
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        assert digest == meta["sha256"], f"SHA-256 mismatch on {p}"
