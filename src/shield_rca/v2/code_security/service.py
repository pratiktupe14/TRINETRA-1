"""Code Security & Secure Code Healing Orchestration Service (Phase 7.4)."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from .guardian_code import GuardianCodePolicy
from .models import PatchProposal, RepositoryRecord, VulnerabilityFinding
from .repair import apply_patch_in_isolated_git, diagnose_finding, generate_deterministic_patch, rollback_isolated_repair
from .scanners import (
    discover_scanner_capabilities,
    generate_cyclonedx_sbom,
    parse_dependencies,
    scan_repository_sast,
    scan_repository_secrets,
)
from .store import CodeSecurityStore


class CodeSecurityService:
    def __init__(self, store: CodeSecurityStore | None = None, guardian: GuardianCodePolicy | None = None) -> None:
        self.store = store or CodeSecurityStore()
        self.guardian = guardian or GuardianCodePolicy()

    def register_repository(self, display_name: str, local_path: str | Path, *, authorized: bool = False) -> dict[str, Any]:
        if not authorized:
            raise PermissionError("Explicit user authorization required to register a repository.")
        p = Path(local_path).resolve()
        if not p.is_dir():
            raise ValueError(f"Repository path does not exist: {local_path}")
        if p == Path(p.anchor):
            raise ValueError("Refusing to register a root drive.")
        git_dir = (p / ".git").exists()
        branch, sha = "UNKNOWN", "UNKNOWN"
        if git_dir:
            try:
                branch = subprocess.check_output(["git", "-C", str(p), "branch", "--show-current"], text=True, timeout=3).strip() or "DETACHED"
                sha = subprocess.check_output(["git", "-C", str(p), "rev-parse", "--short", "HEAD"], text=True, timeout=3).strip() or "UNKNOWN"
            except Exception:
                pass
        rec = RepositoryRecord(
            display_name=display_name,
            authorized_path=str(p),
            repo_type="LOCAL_GIT" if git_dir else "LOCAL_DIR",
            git_available=git_dir,
            branch=branch,
            commit_sha=sha,
            languages=["python", "javascript"],
        )
        self.store.save_repository(rec.model_dump())
        self.guardian.register_repo(rec.repo_id)
        self.store.audit("REPO_REGISTERED", rec.repo_id, f"name={display_name} git={git_dir}")
        return rec.model_dump()

    def scan_repository(self, repo_id: str) -> dict[str, Any]:
        repo = self.store.get_repository(repo_id)
        if not repo:
            raise ValueError("Repository not registered.")
        root = Path(repo["authorized_path"]).resolve()
        findings = scan_repository_sast(repo_id, root, commit_sha=repo.get("commit_sha", "UNKNOWN"))
        new_f, dup_f = 0, 0
        for f in findings:
            _, is_dup = self.store.save_finding(f.model_dump())
            if is_dup:
                dup_f += 1
            else:
                new_f += 1
        secrets = scan_repository_secrets(repo_id, root)
        for s in secrets:
            self.store.save_secret(s.model_dump())
        deps = parse_dependencies(repo_id, root)
        self.store.replace_dependencies(repo_id, [d.model_dump() for d in deps])
        sbom = generate_cyclonedx_sbom(repo_id, deps)
        self.store.save_sbom(sbom)
        repo["last_scan_ts"] = time.time()
        self.store.save_repository(repo)
        self.store.audit("REPO_SCANNED", repo_id, f"findings={new_f} dup={dup_f} secrets={len(secrets)} deps={len(deps)}")
        return {"repo_id": repo_id, "new_findings": new_f, "duplicate_findings": dup_f, "secrets_redacted": len(secrets), "dependencies": len(deps), "sbom_id": sbom["sbom_id"]}

    def propose_patch_for_finding(self, finding_id: str) -> dict[str, Any]:
        raw = self.store.get_finding(finding_id)
        if not raw:
            raise ValueError("Finding not found.")
        f = VulnerabilityFinding(**raw)
        repo = self.store.get_repository(f.repo_id)
        if not repo:
            raise ValueError("Repository not registered.")
        diag = diagnose_finding(f)
        patch = generate_deterministic_patch(Path(repo["authorized_path"]), f)
        if patch is None:
            return {"diagnosis": diag, "patch": None, "reason": "No deterministic repair template for this rule."}
        self.store.save_patch(patch.model_dump())
        self.store.audit("PATCH_PROPOSED", patch.patch_id, f"finding={finding_id} mode=DETERMINISTIC")
        return {"diagnosis": diag, "patch": patch.model_dump()}

    def validate_patch_isolated(self, patch_id: str, workspace_dir: Path, *, approval_ref: str | None, idempotency_key: str) -> dict[str, Any]:
        raw_p = self.store.get_patch(patch_id)
        if not raw_p:
            raise ValueError("Patch not found.")
        patch = PatchProposal(**raw_p)
        repo = self.store.get_repository(patch.repo_id)
        if not repo:
            raise ValueError("Repository not registered.")
        dec = self.guardian.evaluate(
            patch=patch,
            idempotency_key=idempotency_key,
            current_commit=repo.get("commit_sha", "UNKNOWN"),
            expected_patch_hash=patch.patch_hash,
            approval_present=bool(approval_ref),
        )
        if not dec.allowed:
            self.store.audit("PATCH_BLOCKED", patch_id, dec.reason)
            return {"allowed": False, "guardian": dec.to_dict()}
        run = apply_patch_in_isolated_git(Path(repo["authorized_path"]), workspace_dir, patch)
        self.store.save_repair_run(run)
        self.store.audit("PATCH_VALIDATED_ISOLATED", patch_id, f"status={run['status']}")
        return {"allowed": True, "guardian": dec.to_dict(), "repair_run": run}

    def rollback_repair(self, patch_id: str, workspace_dir: Path) -> dict[str, Any]:
        rb = rollback_isolated_repair(workspace_dir, patch_id)
        self.store.save_rollback(rb)
        self.store.audit("PATCH_ROLLED_BACK", patch_id, rb["status"])
        return rb

    def get_overview(self) -> dict[str, Any]:
        repos = self.store.list_repositories()
        findings = self.store.list_findings(limit=200)
        secrets = self.store.list_secrets(limit=200)
        patches = self.store.list_patches(limit=100)
        return {
            "safe_mode": True,
            "auto_push_or_merge_enabled": False,
            "repositories_count": len(repos),
            "findings_count": len(findings),
            "secrets_redacted_count": len(secrets),
            "dependencies_count": len(self.store.list_dependencies(limit=300)),
            "patches_count": len(patches),
            "scanners": discover_scanner_capabilities(),
        }


_singleton_codesec: CodeSecurityService | None = None


def get_code_security_service() -> CodeSecurityService:
    global _singleton_codesec
    if _singleton_codesec is None:
        _singleton_codesec = CodeSecurityService()
    return _singleton_codesec
