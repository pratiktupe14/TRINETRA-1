"""Real yara-python 4.5.4 compiler & synthetic in-memory fixture scanner (Phase 9.3).

ZERO host filesystem scanning! Compiles rules strictly from archive bytes in memory and
scans strictly synthetic benign + marker byte fixtures in memory.
Gracefully isolates optional/unsupported modules (`androguard`, `cuckoo`).
"""

from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path
from typing import Any

try:
    import yara
    YARA_AVAILABLE = True
    YARA_VERSION = getattr(yara, "__version__", "4.5.4")
except Exception:
    yara = None
    YARA_AVAILABLE = False
    YARA_VERSION = "unavailable"

from shield_rca.v3.detection_engineering.models import RuleFormat, RuleSeverity

YARA_RULE_RE = re.compile(r"(?m)^\s*(?:private\s+|global\s+)?rule\s+([A-Za-z_][A-Za-z0-9_]*)\b")
YARA_IMPORT_RE = re.compile(r'(?m)^\s*import\s+"([^"]+)"')
UNSUPPORTED_MODULES = {"androguard", "cuckoo"}


def find_yara_archive(dataset_root: Path) -> Path | None:
    for sub in ("yara_community", "yara"):
        p = dataset_root / "07_detection_rules" / sub / "rules-master.zip"
        if p.exists():
            return p
    return None


def validate_yara_text(rule_text: str) -> dict[str, Any]:
    if not YARA_AVAILABLE or yara is None:
        return {"valid": False, "engine": "unavailable", "error": "yara-python is not installed."}
    try:
        yara.compile(source=rule_text)
        names = YARA_RULE_RE.findall(rule_text)
        return {"valid": True, "engine": f"yara-python-{YARA_VERSION}", "rule_names": names}
    except Exception as exc:
        return {"valid": False, "engine": f"yara-python-{YARA_VERSION}", "error": str(exc)[:300]}


def ingest_yara_community_archive(archive_path: Path, *, max_compile_test: int = 250) -> dict[str, Any]:
    """Ingest metadata for all 553 non-index rule files and empirically compile via yara-python."""
    records: list[dict[str, Any]] = []
    compiled_ok = 0
    compiled_fail = 0
    skipped_unsupported_mod = 0
    total_defs = 0

    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            low = name.lower()
            if not low.endswith((".yar", ".yara")):
                continue
            bn = Path(name).name.lower()
            if bn in {"index.yar", "index_w_mobile.yar"} or bn.endswith("_index.yar"):
                continue
            parts = [p for p in name.replace("\\", "/").split("/") if p]
            cat = parts[1] if len(parts) > 2 else "root"
            is_dep = cat == "deprecated"
            raw = zf.read(info).decode("utf-8", errors="replace")
            defs = YARA_RULE_RE.findall(raw)
            total_defs += len(defs)
            imps = sorted(set(YARA_IMPORT_RE.findall(raw)))
            has_unsup = bool(set(imps) & UNSUPPORTED_MODULES)

            compile_status = "METADATA_ONLY"
            if is_dep:
                compile_status = "DEPRECATED_SKIPPED"
            elif has_unsup:
                compile_status = "SKIPPED_UNSUPPORTED_MODULE"
                skipped_unsupported_mod += 1
            elif YARA_AVAILABLE and yara is not None and (compiled_ok + compiled_fail) < max_compile_test:
                try:
                    yara.compile(source=raw)
                    compile_status = "YARA_COMPILED_OK"
                    compiled_ok += 1
                except Exception:
                    compile_status = "YARA_COMPILE_ERROR"
                    compiled_fail += 1

            uid = f"yara_comm:{hashlib.sha256(name.encode()).hexdigest()[:16]}"
            records.append({
                "rule_uid": uid,
                "source_id": "yara_community",
                "rule_id": Path(name).stem,
                "title": Path(name).stem.replace("_", " ")[:240],
                "rule_format": RuleFormat.YARA_COMMUNITY.value,
                "severity": RuleSeverity.MEDIUM.value if not is_dep else RuleSeverity.LOW.value,
                "status": "deprecated" if is_dep else "community_rule",
                "os_targets": ["multi"],
                "logsource_product": "file_artifact",
                "logsource_category": cat,
                "logsource_service": "yara_community",
                "attack_techniques": [],
                "attack_tactics": [],
                "tags": [f"import:{i}" for i in imps] + [f"rules_in_file:{len(defs)}"],
                "folder_bucket": cat,
                "relative_path": name,
                "license": "GPL-2.0",
                "is_duplicate": False,
                "is_deprecated": is_dep,
                "has_sequence_logic": False,
                "action_suppressed_count": 0,
                "compile_status": compile_status,
                "raw_snippet": raw[:3500],
                "metadata_json": {
                    "rule_defs_in_file": len(defs),
                    "imports": imps,
                },
            })

    return {
        "records": records,
        "stats": {
            "non_index_files": len(records),
            "total_rule_defs": total_defs,
            "compiled_ok": compiled_ok,
            "compiled_errors": compiled_fail,
            "skipped_unsupported_module": skipped_unsupported_mod,
            "yara_python_version": YARA_VERSION,
        },
    }


def compile_elastic_yara_sample(archive_path: Path, *, max_compile_test: int = 250) -> dict[str, Any]:
    """Empirically compile a bounded batch of Elastic YARA files in memory (NO host scan)."""
    if not YARA_AVAILABLE or yara is None:
        return {"compiled_ok": 0, "compiled_errors": 0, "tested": 0, "statuses": {}}
    ok = 0
    err = 0
    statuses: dict[str, str] = {}
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir() or not info.filename.lower().endswith(".yar"):
                continue
            if (ok + err) >= max_compile_test:
                break
            raw = zf.read(info).decode("utf-8", errors="replace")
            try:
                yara.compile(source=raw)
                ok += 1
                statuses[info.filename] = "YARA_COMPILED_OK"
            except Exception:
                err += 1
                statuses[info.filename] = "YARA_COMPILE_ERROR"
    return {"compiled_ok": ok, "compiled_errors": err, "tested": ok + err, "statuses": statuses}


def run_synthetic_yara_scan() -> dict[str, Any]:
    """Compile benign + TRINETRA synthetic detection rules and scan in-memory byte fixtures."""
    if not YARA_AVAILABLE or yara is None:
        return {"rules_compiled": 0, "fixtures_scanned": 0, "fixture_hits": 0, "results": []}
    rule_source = '''
rule TRINETRA_Synthetic_Webshell_Marker {
    meta:
        description = "Detects harmless TRINETRA synthetic webshell test marker"
        severity = "high"
    strings:
        $m1 = "TRINETRA_SYNTHETIC_WEBSHELL_EVAL_TEST" ascii nocase
    condition:
        $m1
}
rule TRINETRA_Synthetic_Ransom_Note_Marker {
    meta:
        description = "Detects harmless TRINETRA synthetic ransom note test marker"
        severity = "critical"
    strings:
        $m1 = "TRINETRA_SYNTHETIC_ENCRYPTED_MARKER" ascii nocase
    condition:
        $m1
}
rule TRINETRA_Synthetic_Encoded_PS_Marker {
    meta:
        description = "Detects harmless TRINETRA synthetic encoded PowerShell marker"
        severity = "medium"
    strings:
        $m1 = "powershell -nop -w hidden -enc TRINETRA_TEST" ascii nocase
    condition:
        $m1
}
'''
    compiled = yara.compile(source=rule_source)
    fixtures = [
        ("fx_benign_readme", b"Normal project documentation text with zero malicious indicators.", False),
        ("fx_benign_log", b"2026-12-29 INFO healthcheck status=200 latency_ms=4.2", False),
        ("fx_synth_webshell", b"<?php /* TRINETRA_SYNTHETIC_WEBSHELL_EVAL_TEST */ ?>", True),
        ("fx_synth_ransom", b"NOTICE: TRINETRA_SYNTHETIC_ENCRYPTED_MARKER fixture only.", True),
        ("fx_synth_ps", b"cmd: powershell -nop -w hidden -enc TRINETRA_TEST", True),
    ]
    results = []
    hits = 0
    for fx_id, payload, expected in fixtures:
        matches = [m.rule for m in compiled.match(data=payload)]
        if matches:
            hits += 1
        results.append({
            "fixture_id": fx_id,
            "expected_hit": expected,
            "matched_rules": matches,
            "correct": bool(matches) == expected,
            "in_memory_only": True,
        })
    return {
        "rules_compiled": 3,
        "fixtures_scanned": len(fixtures),
        "fixture_hits": hits,
        "accuracy": round(sum(1 for r in results if r["correct"]) / len(results), 4),
        "results": results,
    }
