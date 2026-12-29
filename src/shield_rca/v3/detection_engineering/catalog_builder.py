"""Idempotent catalog builder uniting SigmaHQ, Elastic TOML/YARA, and YARA Community (Phase 9.3)."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.detection_engineering.elastic_engine import find_elastic_archive, ingest_elastic_archive
from shield_rca.v3.detection_engineering.models import RuleFormat
from shield_rca.v3.detection_engineering.repository import DetectionRepository
from shield_rca.v3.detection_engineering.sigma_engine import (
    PYSIGMA_VERSION,
    find_sigma_root,
    ingest_sigma_tree,
)
from shield_rca.v3.detection_engineering.yara_engine import (
    YARA_VERSION,
    compile_elastic_yara_sample,
    find_yara_archive,
    ingest_yara_community_archive,
)


def _now_utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_detection_catalog(
    dataset_root: Path,
    repo: DetectionRepository,
    *,
    max_sigma_ast: int = 3500,
    max_yara_compile: int = 600,
) -> dict[str, Any]:
    """Ingest all available detection rule sources into isolated SQLite DB."""
    t0 = time.perf_counter()
    now = _now_utc()
    all_rules: list[dict[str, Any]] = []
    all_links: list[tuple[str, str, str, str]] = []
    sources: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}

    # Load verified registry manifest hashes where present
    reg_hashes: dict[str, str] = {}
    reg_path = dataset_root / "13_reports" / "pre_phase9_final" / "TRINETRA_V3_FINAL_DATASET_REGISTRY.json"
    if reg_path.exists():
        try:
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            for item in reg.get("datasets", []):
                if item.get("dataset_id") and item.get("sha256"):
                    reg_hashes[str(item["dataset_id"])] = str(item["sha256"])
        except Exception:
            pass

    # 1. SigmaHQ
    sigma_root = find_sigma_root(dataset_root)
    if sigma_root:
        sr = ingest_sigma_tree(sigma_root, max_ast_validate=max_sigma_ast)
        all_rules.extend(sr["records"])
        all_links.extend(sr["attack_links"])
        st = sr["stats"]
        sources.append({
            "source_id": "sigma_hq",
            "display_name": "SigmaHQ Detection Rules",
            "rule_format": RuleFormat.SIGMA_YAML.value,
            "source_path": sigma_root.relative_to(dataset_root).as_posix(),
            "license": "DRL 1.1",
            "commercial_use_status": "CHECK_DRL",
            "integrity_status": "FULL_LOCAL_YAML_VERIFIED",
            "sha256_or_tree_hash": reg_hashes.get("sigma_hq", "TREE_HASH_PENDING"),
            "archive_size_bytes": 45003775,
            "rule_files_total": st["parsed_files"],
            "unique_rule_count": st["unique_ids"],
            "duplicate_count": st["duplicate_ids"],
            "compiled_count": st["pysigma_ast_validated"],
            "skipped_unsupported_count": st["pysigma_ast_warnings"],
            "engine_name": "pySigma",
            "engine_version": PYSIGMA_VERSION,
            "snapshot_info": "Extracted sigma-master tree (incl. emerging, hunting, compliance, placeholder, deprecated)",
            "safety_notes": "Read-only yaml.safe_load + pySigma AST; helper scripts never executed.",
            "updated_at": now,
        })
        summary["sigma_hq"] = st

    # 2. Elastic Protection Artifacts (QUARANTINED when only .crdownload is available!)
    el_path = find_elastic_archive(dataset_root)
    if el_path:
        er = ingest_elastic_archive(el_path)
        is_cr = el_path.suffix.lower() == ".crdownload"
        if is_cr:
            # Section 05: DISABLE further runtime compilation from unconfirmed .crdownload sources
            ey_comp = {"compiled_ok": 0, "compiled_errors": 0, "tested": 0, "statuses": {}}
        else:
            ey_comp = compile_elastic_yara_sample(el_path, max_compile_test=max_yara_compile)
            for rec in er["yara_records"]:
                st_flag = ey_comp["statuses"].get(rec["relative_path"])
                if st_flag:
                    rec["compile_status"] = st_flag
        all_rules.extend(er["toml_records"])
        all_rules.extend(er["yara_records"])
        all_links.extend(er["attack_links"])
        el_sha = _sha256_file(el_path)
        st = er["stats"]
        trust_st = "QUARANTINED_UNCONFIRMED_SOURCE" if is_cr else "ARCHIVE_ZIP_CRC_OK"
        sources.append({
            "source_id": "elastic_protection_toml",
            "display_name": "Elastic Protection Behavior Rules (TOML/EQL — Quarantined)",
            "rule_format": RuleFormat.ELASTIC_TOML_EQL.value,
            "source_path": el_path.relative_to(dataset_root).as_posix(),
            "license": "Elastic License 2.0",
            "commercial_use_status": "RESTRICTED",
            "integrity_status": trust_st,
            "sha256_or_tree_hash": el_sha,
            "archive_size_bytes": el_path.stat().st_size,
            "rule_files_total": st["toml_total"],
            "unique_rule_count": st["toml_unique_ids"],
            "duplicate_count": st["toml_duplicate_ids"],
            "compiled_count": 0 if is_cr else (st["toml_total"] - st["toml_parse_errors"]),
            "skipped_unsupported_count": st["toml_total"] if is_cr else st["toml_parse_errors"],
            "engine_name": "python-tomllib",
            "engine_version": "stdlib-3.12",
            "snapshot_info": "QUARANTINED: unconfirmed .crdownload copy (metadata inventory only; 9 dup pairs)",
            "safety_notes": f"UNCONFIRMED_DOWNLOAD quarantined from trusted rule set; {st['kill_process_actions_suppressed']} kill_process actions SUPPRESSED; .crdownload preserved.",
            "updated_at": now,
        })
        sources.append({
            "source_id": "elastic_protection_yara",
            "display_name": "Elastic Protection YARA Signatures (Quarantined)",
            "rule_format": RuleFormat.ELASTIC_YARA.value,
            "source_path": el_path.relative_to(dataset_root).as_posix(),
            "license": "Elastic License 2.0",
            "commercial_use_status": "RESTRICTED",
            "integrity_status": trust_st,
            "sha256_or_tree_hash": el_sha,
            "archive_size_bytes": el_path.stat().st_size,
            "rule_files_total": st["yara_files"],
            "unique_rule_count": st["yara_rule_defs"],
            "duplicate_count": 0,
            "compiled_count": ey_comp["compiled_ok"],
            "skipped_unsupported_count": st["yara_files"] if is_cr else ey_comp["compiled_errors"],
            "engine_name": "yara-python",
            "engine_version": YARA_VERSION,
            "snapshot_info": f"QUARANTINED: runtime compilation disabled on unconfirmed .crdownload (max lm={st['yara_max_last_modified']})" if is_cr else f"Max last_modified={st['yara_max_last_modified']} ({ey_comp['tested']} compiled)",
            "safety_notes": "Runtime compilation DISABLED until official confirmed ZIP is verified; ZERO host scan.",
            "updated_at": now,
        })
        summary["elastic_protection"] = {**st, "quarantined": is_cr, "yara_sample_compile": {k: v for k, v in ey_comp.items() if k != "statuses"}}

    # 3. YARA Community
    yc_path = find_yara_archive(dataset_root)
    if yc_path:
        yr = ingest_yara_community_archive(yc_path, max_compile_test=max_yara_compile)
        all_rules.extend(yr["records"])
        yc_sha = _sha256_file(yc_path)
        st = yr["stats"]
        sources.append({
            "source_id": "yara_community",
            "display_name": "YARA Community Rules (Yara-Rules/rules)",
            "rule_format": RuleFormat.YARA_COMMUNITY.value,
            "source_path": yc_path.relative_to(dataset_root).as_posix(),
            "license": "GPL-2.0",
            "commercial_use_status": "COPYLEFT_GPL2",
            "integrity_status": "ARCHIVE_ZIP_CRC_OK",
            "sha256_or_tree_hash": yc_sha,
            "archive_size_bytes": yc_path.stat().st_size,
            "rule_files_total": st["non_index_files"],
            "unique_rule_count": st["total_rule_defs"],
            "duplicate_count": 0,
            "compiled_count": st["compiled_ok"],
            "skipped_unsupported_count": st["skipped_unsupported_module"] + st["compiled_errors"],
            "engine_name": "yara-python",
            "engine_version": YARA_VERSION,
            "snapshot_info": "Index generated 12-04-2022; rule dates 2012-2021; 13 index files excluded from rule count",
            "safety_notes": "index_gen.sh & 3 .eml files never executed/opened; androguard/cuckoo imports isolated.",
            "updated_at": now,
        })
        summary["yara_community"] = st

    repo.upsert_sources(sources)
    repo.replace_rules(all_rules, all_links)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    repo.set_meta("last_build_elapsed_ms", str(elapsed_ms))
    return {
        "sources_registered": len(sources),
        "rules_indexed": len(all_rules),
        "attack_links_indexed": len(all_links),
        "elapsed_ms": elapsed_ms,
        "summary": summary,
    }
