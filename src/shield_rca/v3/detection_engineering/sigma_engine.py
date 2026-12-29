"""SigmaHQ YAML parser, pySigma 1.5.1 validator & offline event matcher (Phase 9.3).

Strictly read-only via yaml.safe_load + pySigma SigmaRule.from_dict().
NEVER executes helper scripts (.sh/.py) inside the SigmaHQ folder.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

try:
    import sigma
    from sigma.rule import SigmaRule
    PYSIGMA_AVAILABLE = True
    PYSIGMA_VERSION = getattr(sigma, "__version__", "1.5.1")
except Exception:
    SigmaRule = None
    PYSIGMA_AVAILABLE = False
    PYSIGMA_VERSION = "unavailable"

from shield_rca.v3.detection_engineering.models import RuleFormat, normalize_severity

ATTACK_TECH_RE = re.compile(r"^attack\.(t\d{4}(?:\.\d{3})?)$", re.I)
ATTACK_TACTIC_NAMES = {
    "reconnaissance", "resource_development", "initial_access", "execution",
    "persistence", "privilege_escalation", "defense_evasion", "credential_access",
    "discovery", "lateral_movement", "collection", "command_and_control",
    "exfiltration", "impact",
}


def find_sigma_root(dataset_root: Path) -> Path | None:
    candidates = [
        dataset_root / "07_detection_rules" / "sigma" / "sigma-master" / "sigma-master",
        dataset_root / "07_detection_rules" / "sigma" / "sigma-master",
        dataset_root / "07_detection_rules" / "sigma",
    ]
    for c in candidates:
        if c.exists() and (c / "rules").is_dir():
            return c
    return None


def validate_sigma_yaml(yaml_text: str) -> dict[str, Any]:
    """Validate a single Sigma YAML rule using yaml.safe_load + pySigma AST parser."""
    try:
        doc = yaml.safe_load(yaml_text)
    except Exception as exc:
        return {"valid": False, "engine": "pyyaml", "error": f"YAML parse error: {exc}"}
    if not isinstance(doc, dict) or "detection" not in doc or "title" not in doc:
        return {"valid": False, "engine": "schema", "error": "Missing required Sigma keys (title, detection)."}
    if PYSIGMA_AVAILABLE and SigmaRule is not None:
        try:
            rule = SigmaRule.from_dict(doc)
            return {
                "valid": True,
                "engine": f"pySigma-{PYSIGMA_VERSION}",
                "title": rule.title,
                "rule_id": str(rule.id) if rule.id else None,
                "level": rule.level.name if rule.level else "UNKNOWN",
                "logsource": {
                    "product": rule.logsource.product,
                    "category": rule.logsource.category,
                    "service": rule.logsource.service,
                },
            }
        except Exception as exc:
            return {"valid": False, "engine": f"pySigma-{PYSIGMA_VERSION}", "error": str(exc)[:300]}
    return {"valid": True, "engine": "pyyaml-only", "title": doc.get("title")}


def ingest_sigma_tree(sigma_root: Path, *, max_ast_validate: int = 300) -> dict[str, Any]:
    """Parse all SigmaHQ rule folders read-only & AST-validate a bounded sample via pySigma."""
    rule_dirs = [
        ("rules", False),
        ("rules-emerging-threats", False),
        ("rules-threat-hunting", False),
        ("rules-compliance", False),
        ("rules-placeholder", False),
        ("deprecated", True),
    ]
    records: list[dict[str, Any]] = []
    attack_links: list[tuple[str, str, str, str]] = []
    id_counts: Counter[str] = Counter()
    parsed_files = 0
    ast_ok = 0
    ast_fail = 0
    parse_errors = 0

    for folder, is_dep in rule_dirs:
        dpath = sigma_root / folder
        if not dpath.is_dir():
            continue
        for yp in sorted(dpath.rglob("*.yml")):
            rel = yp.relative_to(sigma_root).as_posix()
            try:
                raw = yp.read_text(encoding="utf-8", errors="replace")
                doc = yaml.safe_load(raw)
            except Exception:
                parse_errors += 1
                continue
            if not isinstance(doc, dict) or "detection" not in doc:
                continue
            parsed_files += 1
            rid = str(doc.get("id") or hashlib.sha256(rel.encode()).hexdigest()[:36])
            id_counts[rid] += 1
            ls = doc.get("logsource") if isinstance(doc.get("logsource"), dict) else {}
            prod = str(ls.get("product") or "")
            cat = str(ls.get("category") or "")
            svc = str(ls.get("service") or "")
            tags = [str(t) for t in (doc.get("tags") or []) if isinstance(t, str)]
            techs = sorted({ATTACK_TECH_RE.match(t.strip()).group(1).upper() for t in tags if ATTACK_TECH_RE.match(t.strip())})
            tacs = sorted({t.split(".", 1)[1].lower() for t in tags if t.lower().startswith("attack.") and t.split(".", 1)[1].lower() in ATTACK_TACTIC_NAMES})
            os_targets = [prod] if prod in {"windows", "linux", "macos"} else []

            compile_status = "YAML_PARSED"
            if (not is_dep) and PYSIGMA_AVAILABLE and SigmaRule is not None and (ast_ok + ast_fail) < max_ast_validate:
                try:
                    SigmaRule.from_dict(doc)
                    ast_ok += 1
                    compile_status = "PYSIGMA_VALIDATED"
                except Exception:
                    ast_fail += 1
                    compile_status = "PYSIGMA_WARN"

            uid = f"sigma:{hashlib.sha256((folder + ':' + rel).encode()).hexdigest()[:16]}"
            records.append({
                "rule_uid": uid,
                "source_id": "sigma_hq",
                "rule_id": rid,
                "title": str(doc.get("title") or yp.stem)[:240],
                "rule_format": RuleFormat.SIGMA_YAML.value,
                "severity": normalize_severity(doc.get("level")).value,
                "status": str(doc.get("status") or ("deprecated" if is_dep else "unknown")),
                "os_targets": os_targets,
                "logsource_product": prod,
                "logsource_category": cat,
                "logsource_service": svc,
                "attack_techniques": techs,
                "attack_tactics": tacs,
                "tags": tags[:25],
                "folder_bucket": folder,
                "relative_path": rel,
                "license": "DRL 1.1",
                "is_duplicate": False,
                "is_deprecated": is_dep,
                "has_sequence_logic": False,
                "action_suppressed_count": 0,
                "compile_status": compile_status,
                "raw_snippet": raw[:3500],
                "metadata_json": {
                    "author": str(doc.get("author") or ""),
                    "date": str(doc.get("date") or ""),
                    "modified": str(doc.get("modified") or ""),
                    "references_count": len(doc.get("references") or []),
                },
            })
            for t in techs:
                attack_links.append((uid, t, "sigma_hq", RuleFormat.SIGMA_YAML.value))

    dup_ids = {k for k, v in id_counts.items() if v > 1}
    for r in records:
        if r["rule_id"] in dup_ids:
            r["is_duplicate"] = True

    return {
        "records": records,
        "attack_links": attack_links,
        "stats": {
            "parsed_files": parsed_files,
            "unique_ids": len(id_counts),
            "duplicate_ids": len(dup_ids),
            "parse_errors": parse_errors,
            "pysigma_ast_validated": ast_ok,
            "pysigma_ast_warnings": ast_fail,
            "pysigma_version": PYSIGMA_VERSION,
        },
    }


def _match_value_pattern(field_val: Any, pattern: Any, modifier: str) -> bool:
    if field_val is None:
        return False
    f_str = str(field_val).lower()
    p_str = str(pattern).lower()
    if modifier == "contains":
        return p_str in f_str
    if modifier == "startswith":
        return f_str.startswith(p_str)
    if modifier == "endswith":
        return f_str.endswith(p_str)
    if modifier == "re":
        try:
            return re.search(str(pattern), str(field_val), re.I) is not None
        except re.error:
            return False
    # Exact or wildcard
    if "*" in p_str:
        rx = "^" + re.escape(p_str).replace(r"\*", ".*") + "$"
        return re.match(rx, f_str) is not None
    return f_str == p_str


def match_sigma_selection(selection: dict[str, Any], event_fields: dict[str, Any]) -> bool:
    """Deterministic safe subset evaluator for Sigma dict selections."""
    if not isinstance(selection, dict):
        return False
    lower_fields = {k.lower(): v for k, v in event_fields.items()}
    for raw_key, expected in selection.items():
        parts = raw_key.split("|")
        fname = parts[0].lower()
        mods = [m.lower() for m in parts[1:]]
        mod = "contains" if "contains" in mods else ("startswith" in mods and "startswith") or ("endswith" in mods and "endswith") or ("re" in mods and "re") or ""
        need_all = "all" in mods
        val = lower_fields.get(fname)
        if isinstance(expected, list):
            hits = [_match_value_pattern(val, p, mod) for p in expected]
            if need_all and not all(hits):
                return False
            if not need_all and not any(hits):
                return False
        else:
            if not _match_value_pattern(val, expected, mod):
                return False
    return True


def evaluate_sigma_rule_on_event(rule_yaml: str, event_fields: dict[str, Any]) -> bool:
    """Evaluate safe Sigma subset (selection*, filter*, 1 of / all of / and not)."""
    try:
        doc = yaml.safe_load(rule_yaml)
    except Exception:
        return False
    if not isinstance(doc, dict):
        return False
    det = doc.get("detection")
    if not isinstance(det, dict):
        return False
    cond = str(det.get("condition") or "").lower().strip()
    selections: dict[str, bool] = {}
    for k, v in det.items():
        if k == "condition":
            continue
        if isinstance(v, dict):
            selections[k] = match_sigma_selection(v, event_fields)
        elif isinstance(v, list):
            selections[k] = any(match_sigma_selection(item, event_fields) for item in v if isinstance(item, dict))
    if not selections:
        return False
    sel_keys = [k for k in selections if k.lower().startswith("selection")]
    flt_keys = [k for k in selections if k.lower().startswith("filter")]
    base_hit = any(selections[k] for k in sel_keys) if sel_keys else any(selections.values())
    if "all of selection" in cond and sel_keys:
        base_hit = all(selections[k] for k in sel_keys)
    if flt_keys and ("not filter" in cond or "and not 1 of filter" in cond):
        if any(selections[k] for k in flt_keys):
            return False
    return base_hit
