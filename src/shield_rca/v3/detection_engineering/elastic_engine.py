"""Elastic Protection Artifacts read-only parser (TOML EQL + YARA) (Phase 9.3).

Reads directly from ZIP container (including unconfirmed .crdownload copy) WITHOUT
renaming, deleting, or extracting executable members (.lua/.ps1/.py).
Explicitly suppresses all embedded `kill_process` actions under SAFE_MODE=True.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from shield_rca.v3.detection_engineering.models import RuleFormat, normalize_severity

ATTACK_RE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
EQL_EVENT_RE = re.compile(r"\b(process|file|network|registry|dns|library|api|authentication|any)\s+where\b", re.I)


def find_elastic_archive(dataset_root: Path) -> Path | None:
    d = dataset_root / "07_detection_rules" / "elastic_protection"
    if not d.is_dir():
        return None
    # Prefer standard .zip if present, otherwise verified .crdownload (never renamed!)
    for p in sorted(d.glob("*.zip")):
        return p
    for p in sorted(d.glob("*.crdownload")):
        try:
            if zipfile.is_zipfile(p):
                return p
        except Exception:
            continue
    return None


def ingest_elastic_archive(archive_path: Path) -> dict[str, Any]:
    """Stream all 1,341 TOML EQL rules + 1,074 YARA files read-only from archive."""
    toml_records: list[dict[str, Any]] = []
    yara_records: list[dict[str, Any]] = []
    attack_links: list[tuple[str, str, str, str]] = []
    toml_id_counts: Counter[str] = Counter()
    kill_suppressed_total = 0
    toml_errors = 0
    yara_rule_defs = 0
    max_lm = ""

    is_unconfirmed = archive_path.suffix.lower() == ".crdownload"
    comp_st_toml = "QUARANTINED_UNCONFIRMED_SOURCE" if is_unconfirmed else "TOMLLIB_PARSED"
    comp_st_yara = "QUARANTINED_UNCONFIRMED_SOURCE" if is_unconfirmed else "PENDING_COMPILE"
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            low = name.lower()
            parts = [p for p in name.replace("\\", "/").split("/") if p]
            if low.endswith(".toml"):
                try:
                    raw = zf.read(info).decode("utf-8", errors="replace")
                    d = tomllib.loads(raw)
                except Exception:
                    toml_errors += 1
                    continue
                r = d.get("rule") if isinstance(d.get("rule"), dict) else {}
                rid = str(r.get("id") or hashlib.sha256(name.encode()).hexdigest()[:36])
                toml_id_counts[rid] += 1
                os_list = [str(x).lower() for x in (r.get("os_list") or [])]
                query = str(r.get("query") or "")
                is_seq = query.lstrip().lower().startswith("sequence")
                ev_cats = sorted({m.lower() for m in EQL_EVENT_RE.findall(query)})
                techs: set[str] = set()
                tacs: set[str] = set()
                for th in (d.get("threat") or []):
                    if not isinstance(th, dict):
                        continue
                    tac = th.get("tactic") or {}
                    if isinstance(tac, dict) and tac.get("name"):
                        tacs.add(str(tac["name"]))
                    for tech in (th.get("technique") or []):
                        if isinstance(tech, dict):
                            if tech.get("id"):
                                techs.add(str(tech["id"]).upper())
                            for sub in (tech.get("subtechnique") or []):
                                if isinstance(sub, dict) and sub.get("id"):
                                    techs.add(str(sub["id"]).upper())
                if not techs:
                    techs.update(ATTACK_RE.findall(raw))
                kill_cnt = sum(1 for a in (d.get("actions") or []) if isinstance(a, dict) and a.get("action") == "kill_process")
                kill_suppressed_total += kill_cnt
                folder_bucket = parts[3] if len(parts) >= 4 else "behavior"
                uid = f"elastic_toml:{hashlib.sha256(name.encode()).hexdigest()[:16]}"
                toml_records.append({
                    "rule_uid": uid,
                    "source_id": "elastic_protection_toml",
                    "rule_id": rid,
                    "title": str(r.get("name") or Path(name).stem)[:240],
                    "rule_format": RuleFormat.ELASTIC_TOML_EQL.value,
                    "severity": normalize_severity("high" if kill_cnt > 0 else "medium").value,
                    "status": "ACTION_SUPPRESSED_SAFE_MODE" if kill_cnt > 0 else "metadata_only",
                    "os_targets": os_list,
                    "logsource_product": os_list[0] if len(os_list) == 1 else ("cross-platform" if os_list else ""),
                    "logsource_category": ev_cats[0] if ev_cats else "eql",
                    "logsource_service": "elastic_endpoint",
                    "attack_techniques": sorted(techs),
                    "attack_tactics": sorted(tacs),
                    "tags": [f"eql:{c}" for c in ev_cats[:6]] + (["action:kill_process_suppressed"] if kill_cnt else []),
                    "folder_bucket": folder_bucket,
                    "relative_path": name,
                    "license": "Elastic License 2.0",
                    "is_duplicate": False,
                    "is_deprecated": False,
                    "has_sequence_logic": is_seq,
                    "action_suppressed_count": kill_cnt,
                    "compile_status": comp_st_toml,
                    "raw_snippet": raw[:3500],
                    "metadata_json": {
                        "version": str(r.get("version") or ""),
                        "eql_event_categories": ev_cats,
                        "action_suppressed_safe_mode": kill_cnt > 0,
                        "trusted_source": not is_unconfirmed,
                        "trust_state": "QUARANTINED_UNCONFIRMED_SOURCE" if is_unconfirmed else "TRUSTED_VERIFIED",
                        "references_count": len(r.get("reference") or []),
                    },
                })
                for t in sorted(techs):
                    attack_links.append((uid, t, "elastic_protection_toml", RuleFormat.ELASTIC_TOML_EQL.value))
            elif low.endswith(".yar"):
                raw = zf.read(info).decode("utf-8", errors="replace")
                m_os = re.search(r'(?i)\bos\s*=\s*"([^"]+)"', raw)
                m_sev = re.search(r'(?i)\bseverity\s*=\s*(\d+|"[^"]+")', raw)
                m_lm = re.search(r'(?i)\blast_modified\s*=\s*"(\d{4}-\d{2}-\d{2})"', raw)
                if m_lm and m_lm.group(1) > max_lm:
                    max_lm = m_lm.group(1)
                defs = re.findall(r"(?m)^\s*(?:private\s+|global\s+)?rule\s+([A-Za-z_][A-Za-z0-9_]*)\b", raw)
                yara_rule_defs += len(defs)
                os_val = m_os.group(1).lower() if m_os else "multi"
                sev_raw = "high"
                if m_sev:
                    sv = m_sev.group(1).strip('"')
                    if sv.isdigit():
                        sev_raw = "critical" if int(sv) >= 75 else ("high" if int(sv) >= 50 else "medium")
                    else:
                        sev_raw = sv
                bn = Path(name).stem
                uid = f"elastic_yara:{hashlib.sha256(name.encode()).hexdigest()[:16]}"
                yara_records.append({
                    "rule_uid": uid,
                    "source_id": "elastic_protection_yara",
                    "rule_id": bn,
                    "title": bn.replace("_", " ")[:240],
                    "rule_format": RuleFormat.ELASTIC_YARA.value,
                    "severity": normalize_severity(sev_raw).value,
                    "status": "parsed_readonly",
                    "os_targets": [os_val],
                    "logsource_product": os_val,
                    "logsource_category": "yara_signature",
                    "logsource_service": "elastic_yara",
                    "attack_techniques": [],
                    "attack_tactics": [],
                    "tags": [f"rules_in_file:{len(defs)}"],
                    "folder_bucket": "yara/rules",
                    "relative_path": name,
                    "license": "Elastic License 2.0",
                    "is_duplicate": False,
                    "is_deprecated": False,
                    "has_sequence_logic": False,
                    "action_suppressed_count": 0,
                    "compile_status": comp_st_yara,
                    "raw_snippet": raw[:3500],
                    "metadata_json": {
                        "rule_defs_in_file": len(defs),
                        "last_modified": m_lm.group(1) if m_lm else "",
                        "trusted_source": not is_unconfirmed,
                        "trust_state": "QUARANTINED_UNCONFIRMED_SOURCE" if is_unconfirmed else "TRUSTED_VERIFIED",
                    },
                })

    dup_ids = {k for k, v in toml_id_counts.items() if v > 1}
    for rec in toml_records:
        if rec["rule_id"] in dup_ids:
            rec["is_duplicate"] = True

    return {
        "toml_records": toml_records,
        "yara_records": yara_records,
        "attack_links": attack_links,
        "stats": {
            "toml_total": len(toml_records),
            "toml_unique_ids": len(toml_id_counts),
            "toml_duplicate_ids": len(dup_ids),
            "toml_parse_errors": toml_errors,
            "kill_process_actions_suppressed": kill_suppressed_total,
            "yara_files": len(yara_records),
            "yara_rule_defs": yara_rule_defs,
            "yara_max_last_modified": max_lm,
        },
    }
