"""Deterministic Diagnosis, Patch Generation & Isolated Git Repair (Phase 7.4)."""

from __future__ import annotations

import ast
import difflib
import hashlib
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from .models import PatchProposal, RepairLifecycleState, VulnerabilityFinding
from .scanners import scan_repository_sast

_DETERMINISTIC_RULES: dict[str, tuple[str, str, str]] = {
    "PY-UNSAFE-YAML": ("yaml.load(", "yaml.safe_load(", "Replace unsafe yaml.load with yaml.safe_load."),
    "PY-WEAK-HASH": ("hashlib.md5(", "hashlib.sha256(", "Upgrade weak MD5 hash to SHA-256."),
    "PY-SHELL-TRUE": ("shell=True", "shell=False", "Disable shell=True to prevent command injection."),
    "PY-EVAL-EXEC": ("eval(", "ast.literal_eval(", "Replace eval() with safe literal evaluation."),
}


def diagnose_finding(finding: VulnerabilityFinding) -> dict[str, Any]:
    return {
        "finding_id": finding.finding_id,
        "root_cause": f"Detected {finding.category} ({finding.rule_id}) in {finding.file_ref}:{finding.line_start}.",
        "impact": f"Severity={finding.severity}; CWE={finding.cwe or 'UNSPECIFIED'}.",
        "strategy": finding.remediation or "Apply minimal deterministic fix and run regression tests.",
        "uncertainty_note": "Static pattern finding requires test validation; untrusted code comments ignored.",
        "provider": "deterministic_local_analyzer",
    }


def generate_deterministic_patch(repo_root: Path, finding: VulnerabilityFinding) -> PatchProposal | None:
    rule = _DETERMINISTIC_RULES.get(finding.rule_id)
    if not rule:
        return None
    old_tok, new_tok, explanation = rule
    target = (repo_root / finding.file_ref).resolve()
    try:
        target.relative_to(repo_root.resolve())
    except ValueError:
        return None
    if not target.is_file():
        return None
    orig = target.read_text(encoding="utf-8")
    if old_tok not in orig:
        return None
    updated = orig.replace(old_tok, new_tok, 1)
    diff = "".join(difflib.unified_diff(
        orig.splitlines(keepends=True), updated.splitlines(keepends=True),
        fromfile=f"a/{finding.file_ref}", tofile=f"b/{finding.file_ref}",
    ))
    phash = hashlib.sha256(diff.encode("utf-8")).hexdigest()
    return PatchProposal(
        finding_ids=[finding.finding_id],
        repo_id=finding.repo_id,
        source_commit=finding.commit_sha,
        affected_files=[finding.file_ref],
        mode="DETERMINISTIC",
        unified_diff=diff,
        explanation=explanation,
        expected_security_improvement=f"Remediates {finding.rule_id} ({finding.cwe}).",
        test_plan=["syntax_ast_check", "security_rescan", "scope_check"],
        risk_classification="LOW" if finding.severity in ("LOW", "MEDIUM") else "MEDIUM",
        patch_hash=phash,
        replacement_map={finding.file_ref: [{"old": old_tok, "new": new_tok}]},
    )


def apply_patch_in_isolated_git(source_repo: Path, workspace_dir: Path, patch: PatchProposal) -> dict[str, Any]:
    """Copy repo to isolated workspace, apply deterministic patch, syntax-check & rescan."""
    if workspace_dir.exists():
        shutil.rmtree(workspace_dir, ignore_errors=True)
    shutil.copytree(source_repo, workspace_dir)
    applied_files: list[str] = []
    for rel, edits in patch.replacement_map.items():
        fp = (workspace_dir / rel).resolve()
        fp.relative_to(workspace_dir.resolve())
        txt = fp.read_text(encoding="utf-8")
        for ed in edits:
            if ed["old"] not in txt:
                return {"status": RepairLifecycleState.FAILED.value, "error": f"Patch conflict in {rel}", "workspace": str(workspace_dir)}
            txt = txt.replace(ed["old"], ed["new"], 1)
        if fp.suffix == ".py":
            try:
                ast.parse(txt, filename=rel)
            except SyntaxError as exc:
                return {"status": RepairLifecycleState.FAILED.value, "error": f"Syntax error after patch: {exc}", "workspace": str(workspace_dir)}
        fp.write_text(txt, encoding="utf-8")
        applied_files.append(rel)

    rescan = scan_repository_sast(patch.repo_id, workspace_dir, commit_sha=patch.source_commit)
    remaining_same = [f for f in rescan if f.file_ref in applied_files and any(old in f.rule_id for old in ("PY-UNSAFE-YAML", "PY-WEAK-HASH", "PY-SHELL-TRUE", "PY-EVAL-EXEC"))]
    # Compare against original finding rule_id
    status = RepairLifecycleState.VERIFIED.value if len(remaining_same) == 0 else RepairLifecycleState.READY_FOR_HUMAN_REVIEW.value
    return {
        "run_id": f"REPRUN-{uuid.uuid4().hex[:8].upper()}",
        "patch_id": patch.patch_id,
        "status": status,
        "applied_files": applied_files,
        "remaining_findings_count": len(rescan),
        "workspace": str(workspace_dir),
        "source_repo_modified": False,
        "pushed_or_merged": False,
    }


def rollback_isolated_repair(workspace_dir: Path, patch_id: str) -> dict[str, Any]:
    if workspace_dir.exists():
        shutil.rmtree(workspace_dir, ignore_errors=True)
    return {"rollback_id": f"CRB-{uuid.uuid4().hex[:8].upper()}", "patch_id": patch_id, "status": "ROLLED_BACK", "workspace_removed": not workspace_dir.exists()}
