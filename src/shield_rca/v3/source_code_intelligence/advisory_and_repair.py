"""Advisory Normalization (read-only bounded dataset readers), Repair Catalog & Patch Preview."""

from __future__ import annotations

import difflib
import gzip
import hashlib
import json
import time
import zipfile
from pathlib import Path
from typing import Any

from .config import DATASET_ROOT
from .models import AdvisoryRecord, RepairPlan, RepairTemplate, canonical_plan_hash
from .privacy import escape_source_for_preview


def inspect_approved_dataset_metadata(dataset_root: Path | None = None) -> dict[str, Any]:
    """Bounded read-only metadata audit of 04_code_security & 05_vulnerability_intelligence.

    NEVER executes benchmark code and NEVER loads whole archives into RAM.
    """
    root = Path(dataset_root) if dataset_root else DATASET_ROOT
    expected = {
        "04_code_security": ["owasp_benchmark_python", "juliet_java", "juliet_cpp"],
        "05_vulnerability_intelligence": [
            "osv_pypi", "osv_npm", "nvd", "cisa_kev",
            "first_epss", "mitre_cwe", "cisa_vulnrichment", "vex_hub",
        ],
    }
    report: dict[str, Any] = {}
    for grp, subs in expected.items():
        report[grp] = {}
        for s in subs:
            d = root / grp / s
            if not d.exists():
                report[grp][s] = {"available": False, "status": "MISSING"}
                continue
            files = sorted([p for p in d.rglob("*") if p.is_file()])
            total_bytes = sum(p.stat().st_size for p in files)
            first_zip = next((p for p in files if p.suffix == ".zip"), None)
            entry_sample: list[str] = []
            if first_zip:
                try:
                    with zipfile.ZipFile(first_zip, "r") as zf:
                        entry_sample = zf.namelist()[:5]
                except Exception:
                    entry_sample = []
            first_gz = next((p for p in files if p.suffix == ".gz"), None)
            gz_header = ""
            if first_gz:
                try:
                    with gzip.open(first_gz, "rt", encoding="utf-8", errors="ignore") as gf:
                        gz_header = gf.readline().strip()[:80]
                except Exception:
                    gz_header = ""
            report[grp][s] = {
                "available": len(files) > 0,
                "status": "READ_ONLY_VERIFIED" if files else "EMPTY",
                "file_count": len(files),
                "total_mb": round(total_bytes / (1024 * 1024), 2),
                "executed": False,
                "zip_entry_sample": entry_sample,
                "gz_header_sample": gz_header,
            }
    return report


def load_bounded_kev_sample(dataset_root: Path | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Stream-read a bounded sample of CISA KEV metadata (read-only)."""
    root = Path(dataset_root) if dataset_root else DATASET_ROOT
    kev_dir = root / "05_vulnerability_intelligence" / "cisa_kev"
    if not kev_dir.exists():
        return []
    jf = next((p for p in kev_dir.glob("*.json") if "schema" not in p.name.lower()), None)
    if not jf:
        return []
    try:
        data = json.loads(jf.read_text(encoding="utf-8"))
        vulns = data.get("vulnerabilities") or []
        return [
            {
                "cveID": v.get("cveID"),
                "vendorProject": v.get("vendorProject"),
                "product": v.get("product"),
                "dateAdded": v.get("dateAdded"),
                "dueDate": v.get("dueDate"),
                "knownRansomwareCampaignUse": v.get("knownRansomwareCampaignUse"),
            }
            for v in vulns[:limit]
        ]
    except Exception:
        return []


def normalize_advisory(raw: dict[str, Any]) -> AdvisoryRecord:
    """Normalize advisory record without EVER fabricating fixed versions.

    Separates severity, exploitation likelihood, applicability, and remediation urgency.
    """
    cvss = raw.get("cvss_score")
    epss = raw.get("epss_score")
    kev = bool(raw.get("kev_status", False))
    withdrawn = bool(raw.get("withdrawn", False))
    fixed_raw = raw.get("fixed_version")
    fixed_ver = str(fixed_raw).strip() if (fixed_raw and str(fixed_raw).strip().lower() not in {"none", "unknown", ""}) else None

    if cvss is None:
        sev = "UNKNOWN"
    elif cvss >= 9.0:
        sev = "CRITICAL"
    elif cvss >= 7.0:
        sev = "HIGH"
    elif cvss >= 4.0:
        sev = "MEDIUM"
    else:
        sev = "LOW"

    if kev:
        exp_band = "ACTIVELY_EXPLOITED_KEV"
    elif epss is not None and epss >= 0.5:
        exp_band = "HIGH_EPSS"
    elif epss is not None and epss >= 0.1:
        exp_band = "MODERATE_EPSS"
    elif epss is not None:
        exp_band = "LOW_EPSS"
    else:
        exp_band = "UNKNOWN"

    app = str(raw.get("applicability") or "UNKNOWN")
    if withdrawn:
        urg = "NO_ACTION_WITHDRAWN"
    elif kev and fixed_ver:
        urg = "IMMEDIATE_PATCH_REVIEW"
    elif kev and not fixed_ver:
        urg = "MITIGATE_NO_FIX_AVAILABLE"
    elif sev in {"CRITICAL", "HIGH"} and fixed_ver:
        urg = "PRIORITY_REVIEW"
    elif not fixed_ver:
        urg = "ESCALATE_MISSING_FIX_VERSION"
    else:
        urg = "SCHEDULED_MAINTENANCE"

    notes = []
    if not fixed_ver:
        notes.append("No verified fixed version available; never fabricated.")
    if raw.get("conflicting_records"):
        notes.append("Conflicting upstream advisory records detected.")
    if withdrawn:
        notes.append("Advisory withdrawn upstream.")

    return AdvisoryRecord(
        advisory_id=str(raw.get("advisory_id") or "UNKNOWN"),
        aliases=list(raw.get("aliases") or []),
        cwe_refs=list(raw.get("cwe_refs") or []),
        vendor_refs=list(raw.get("vendor_refs") or []),
        ecosystem=str(raw.get("ecosystem") or "unknown"),
        package_name=str(raw.get("package_name") or "unknown"),
        affected_range=str(raw.get("affected_range") or "UNKNOWN"),
        fixed_version=fixed_ver,
        withdrawn=withdrawn,
        conflicting_records=bool(raw.get("conflicting_records", False)),
        vex_status=str(raw.get("vex_status") or "UNDER_INVESTIGATION"),
        kev_status=kev,
        epss_score=float(epss) if epss is not None else None,
        cvss_score=float(cvss) if cvss is not None else None,
        severity_band=sev,
        exploitability_band=exp_band,
        applicability=app,
        remediation_urgency=urg,
        uncertainty_note=" ".join(notes),
    )


def get_repair_catalog() -> list[RepairTemplate]:
    """Reviewed deterministic repair templates (NEVER claimed as AI-generated)."""
    return [
        RepairTemplate(template_id="TPL_DEP_VERSION_UPDATE", category="DEPENDENCY", title="Pin verified dependency version update", supported_language="python", description="Updates a declared dependency pin in disposable requirements.txt."),
        RepairTemplate(template_id="TPL_LOCKFILE_CONSISTENCY", category="LOCKFILE", title="Reconcile lockfile metadata mismatch", supported_language="javascript", description="Aligns package.json and package-lock.json fixture versions."),
        RepairTemplate(template_id="TPL_DEPRECATED_API", category="API", title="Replace deprecated function call", supported_language="python", description="Deterministic replacement of deprecated fixture helper call."),
        RepairTemplate(template_id="TPL_CONFIG_CORRECTION", category="CONFIG", title="Fix malformed fixture configuration", supported_language="python", description="Restores valid JSON/YAML fixture configuration schema."),
        RepairTemplate(template_id="TPL_INPUT_VALIDATION", category="VALIDATION", title="Add explicit input type/bound guard", supported_language="python", description="Inserts benign input validation check in disposable fixture."),
        RepairTemplate(template_id="TPL_ERROR_HANDLING", category="RELIABILITY", title="Narrow broad exception handling", supported_language="python", description="Replaces bare except with typed ValueError handler in fixture."),
        RepairTemplate(template_id="TPL_RESOURCE_CLEANUP", category="RESOURCE", title="Wrap file handle with context manager", supported_language="python", description="Ensures deterministic file close via with-statement."),
        RepairTemplate(template_id="TPL_NULL_HANDLING", category="SAFETY", title="Add explicit None guard", supported_language="python", description="Guards nullable fixture attribute before dereference."),
        RepairTemplate(template_id="TPL_COMPAT_ADJUST", category="COMPATIBILITY", title="Adjust Python version compatibility", supported_language="python", description="Replaces legacy alias with standard library equivalent."),
        RepairTemplate(template_id="TPL_TEST_FIXTURE", category="TESTING", title="Fix broken assertion in fixture test", supported_language="python", description="Corrects stale expected value in self-authored fixture."),
    ]


def build_patch_preview(rel_file: str, before_text: str, after_text: str) -> dict[str, Any]:
    """Generate escaped side-by-side + unified diff preview (zero code execution)."""
    b_lines = before_text.splitlines()
    a_lines = after_text.splitlines()
    udiff = list(difflib.unified_diff(b_lines, a_lines, fromfile=f"a/{rel_file}", tofile=f"b/{rel_file}", lineterm=""))
    added = sum(1 for ln in udiff if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in udiff if ln.startswith("-") and not ln.startswith("---"))
    max_len = max(len(b_lines), len(a_lines), 1)
    side_by_side = [
        {
            "line_no": i + 1,
            "before": escape_source_for_preview(b_lines[i] if i < len(b_lines) else ""),
            "after": escape_source_for_preview(a_lines[i] if i < len(a_lines) else ""),
            "changed": (b_lines[i] if i < len(b_lines) else "") != (a_lines[i] if i < len(a_lines) else ""),
        }
        for i in range(max_len)
    ]
    return {
        "file": rel_file,
        "added_lines": added,
        "removed_lines": removed,
        "unified_diff_escaped": escape_source_for_preview("\n".join(udiff)),
        "unified_diff_raw": "\n".join(udiff),
        "side_by_side": side_by_side,
        "before_sha256": hashlib.sha256(before_text.encode("utf-8")).hexdigest(),
        "after_sha256": hashlib.sha256(after_text.encode("utf-8")).hexdigest(),
        "code_executed": False,
        "draft_pr_markdown": f"## Draft Local Repair Proposal\n\n- File: `{rel_file}`\n- Added: `{added}` · Removed: `{removed}`\n- Mode: `LOCAL_DRAFT_ONLY_NO_AUTO_PR`\n",
    }


def build_repair_plan(
    *,
    project_id: str,
    fixture_id: str,
    finding_id: str,
    template_id: str,
    affected_file: str,
    before_text: str,
    after_text: str,
    evidence_refs: list[str] | None = None,
    ttl_s: float = 900.0,
) -> tuple[RepairPlan, dict[str, Any]]:
    tpl_map = {t.template_id: t for t in get_repair_catalog()}
    if template_id not in tpl_map:
        raise ValueError(f"UNSUPPORTED_REPAIR_TEMPLATE:{template_id}")
    tpl = tpl_map[template_id]
    preview = build_patch_preview(affected_file, before_text, after_text)
    pid = f"sciplan_{hashlib.sha256(f'{project_id}|{template_id}|{time.time_ns()}'.encode()).hexdigest()[:10]}"
    plan = RepairPlan(
        plan_id=pid,
        project_id=project_id,
        fixture_id=fixture_id,
        finding_id=finding_id,
        template_id=template_id,
        evidence_refs=list(evidence_refs or []),
        affected_files=[affected_file],
        proposed_change_summary=tpl.title,
        before_hashes={affected_file: preview["before_sha256"]},
        after_hashes={affected_file: preview["after_sha256"]},
        expected_outcome="PASS_ALLOWLISTED_FIXTURE_VALIDATION",
        compatibility_risk=tpl.compatibility_risk,
        test_requirements=[tpl.test_requirement],
        deterministic_template_used=True,
        ai_generated=False,
        expires_at=time.time() + ttl_s,
    )
    plan.plan_hash = canonical_plan_hash(plan.model_dump())
    return plan, preview
