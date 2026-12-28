"""Versioned semantic knowledge schemas & ecosystem-aware version helpers (Phase 9.0E).

Strictly preserves isolation from legacy v1/v2 Domain A (280-D) and Domain B (65-D CTU-13).
All knowledge records are advisory only — never authorize host remediation or bypass Guardian.
"""

from __future__ import annotations

import re
from typing import Any

SEMANTIC_SCHEMA_VERSION = "3.1.0"

SEMANTIC_SCHEMAS: dict[str, dict[str, Any]] = {
    "d3fend_entities": {
        "schema_id": "d3fend_entities",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "SECURITY_KNOWLEDGE",
        "primary_key": "entity_id",
        "required": ["entity_id", "entity_type", "entity_label", "ontology_namespace", "source_dataset"],
        "columns": [
            ("entity_id", "string"),
            ("entity_type", "string"),
            ("entity_label", "string"),
            ("entity_description", "string"),
            ("def_tech_id", "string"),
            ("ontology_namespace", "string"),
            ("ontology_version", "string"),
            ("source_ref", "string"),
            ("source_dataset", "string"),
        ],
    },
    "d3fend_relationships": {
        "schema_id": "d3fend_relationships",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "SECURITY_KNOWLEDGE",
        "primary_key": "relationship_id",
        "required": ["relationship_id", "source_entity_id", "predicate", "target_entity_id", "relationship_type"],
        "columns": [
            ("relationship_id", "string"),
            ("source_entity_id", "string"),
            ("predicate", "string"),
            ("target_entity_id", "string"),
            ("relationship_type", "string"),
            ("source_ref", "string"),
            ("ontology_version", "string"),
            ("evidence_provenance", "string"),
            ("source_dataset", "string"),
        ],
    },
    "attack_entities": {
        "schema_id": "attack_entities",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "SECURITY_KNOWLEDGE",
        "primary_key": "stix_id",
        "required": ["stix_id", "entity_type", "attack_domain", "name"],
        "columns": [
            ("stix_id", "string"),
            ("external_id", "string"),
            ("entity_type", "string"),
            ("attack_domain", "string"),
            ("name", "string"),
            ("description", "string"),
            ("is_subtechnique", "bool"),
            ("revoked", "bool"),
            ("deprecated", "bool"),
            ("source_version", "string"),
            ("source_dataset", "string"),
        ],
    },
    "attack_relationships": {
        "schema_id": "attack_relationships",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "SECURITY_KNOWLEDGE",
        "primary_key": "stix_id",
        "required": ["stix_id", "source_ref", "relationship_type", "target_ref", "attack_domain"],
        "columns": [
            ("stix_id", "string"),
            ("source_ref", "string"),
            ("relationship_type", "string"),
            ("target_ref", "string"),
            ("attack_domain", "string"),
            ("revoked", "bool"),
            ("deprecated", "bool"),
            ("source_version", "string"),
            ("source_dataset", "string"),
        ],
    },
    "cwe_weaknesses": {
        "schema_id": "cwe_weaknesses",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "cwe_id",
        "required": ["cwe_id", "name", "abstraction"],
        "columns": [
            ("cwe_id", "string"),
            ("name", "string"),
            ("abstraction", "string"),
            ("status", "string"),
            ("description", "string"),
            ("platforms", "string"),
            ("catalog_version", "string"),
            ("source_dataset", "string"),
        ],
    },
    "cwe_relationships": {
        "schema_id": "cwe_relationships",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "relationship_id",
        "required": ["relationship_id", "source_cwe_id", "nature", "target_cwe_id"],
        "columns": [
            ("relationship_id", "string"),
            ("source_cwe_id", "string"),
            ("nature", "string"),
            ("target_cwe_id", "string"),
            ("view_id", "string"),
            ("source_dataset", "string"),
        ],
    },
    "capec_patterns": {
        "schema_id": "capec_patterns",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "SECURITY_KNOWLEDGE",
        "primary_key": "capec_id",
        "required": ["capec_id", "name"],
        "columns": [
            ("capec_id", "string"),
            ("name", "string"),
            ("abstraction", "string"),
            ("status", "string"),
            ("description", "string"),
            ("related_cwes", "string"),
            ("catalog_version", "string"),
            ("source_dataset", "string"),
        ],
    },
    "capec_relationships": {
        "schema_id": "capec_relationships",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "SECURITY_KNOWLEDGE",
        "primary_key": "relationship_id",
        "required": ["relationship_id", "source_id", "predicate", "target_id"],
        "columns": [
            ("relationship_id", "string"),
            ("source_id", "string"),
            ("predicate", "string"),
            ("target_id", "string"),
            ("target_type", "string"),
            ("source_dataset", "string"),
        ],
    },
    "nvd_vulnerabilities": {
        "schema_id": "nvd_vulnerabilities",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "cve_id",
        "required": ["cve_id", "vuln_status"],
        "columns": [
            ("cve_id", "string"),
            ("source_identifier", "string"),
            ("published_at", "string"),
            ("modified_at", "string"),
            ("vuln_status", "string"),
            ("cwe_ids", "string"),
            ("cpe_count", "int64"),
            ("reference_count", "int64"),
            ("assessment_count", "int64"),
            ("source_dataset", "string"),
        ],
    },
    "nvd_assessments": {
        "schema_id": "nvd_assessments",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "assessment_id",
        "required": ["assessment_id", "cve_id", "cvss_version", "source"],
        "columns": [
            ("assessment_id", "string"),
            ("cve_id", "string"),
            ("cvss_version", "string"),
            ("assessment_type", "string"),
            ("source", "string"),
            ("base_score", "float64"),
            ("base_severity", "string"),
            ("vector_string", "string"),
            ("source_dataset", "string"),
        ],
    },
    "osv_vulnerabilities": {
        "schema_id": "osv_vulnerabilities",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "osv_id",
        "required": ["osv_id", "ecosystem"],
        "columns": [
            ("osv_id", "string"),
            ("ecosystem", "string"),
            ("aliases", "string"),
            ("published_at", "string"),
            ("modified_at", "string"),
            ("withdrawn_at", "string"),
            ("summary", "string"),
            ("schema_version", "string"),
            ("source_dataset", "string"),
        ],
    },
    "osv_affected_packages": {
        "schema_id": "osv_affected_packages",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "record_id",
        "required": ["record_id", "osv_id", "ecosystem", "package_name"],
        "columns": [
            ("record_id", "string"),
            ("osv_id", "string"),
            ("ecosystem", "string"),
            ("package_name", "string"),
            ("range_type", "string"),
            ("introduced_version", "string"),
            ("fixed_version", "string"),
            ("source_dataset", "string"),
        ],
    },
    "kev_entries": {
        "schema_id": "kev_entries",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "cve_id",
        "required": ["cve_id", "vendor_project", "product", "date_added"],
        "columns": [
            ("cve_id", "string"),
            ("vendor_project", "string"),
            ("product", "string"),
            ("vulnerability_name", "string"),
            ("date_added", "string"),
            ("due_date", "string"),
            ("required_action", "string"),
            ("known_ransomware_use", "string"),
            ("cwes", "string"),
            ("notes", "string"),
            ("source_dataset", "string"),
        ],
    },
    "epss_scores": {
        "schema_id": "epss_scores",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "cve_id",
        "required": ["cve_id", "epss_score", "percentile", "score_date"],
        "columns": [
            ("cve_id", "string"),
            ("epss_score", "float64"),
            ("percentile", "float64"),
            ("score_date", "string"),
            ("model_version", "string"),
            ("is_probability_estimate", "bool"),
            ("source_dataset", "string"),
        ],
    },
    "vulnrichment_entries": {
        "schema_id": "vulnrichment_entries",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "cve_id",
        "required": ["cve_id", "state"],
        "columns": [
            ("cve_id", "string"),
            ("state", "string"),
            ("ssvc_exploitation", "string"),
            ("ssvc_automatable", "string"),
            ("ssvc_technical_impact", "string"),
            ("cwe_ids", "string"),
            ("cvss_score", "float64"),
            ("date_updated", "string"),
            ("source_dataset", "string"),
        ],
    },
    "vex_statements": {
        "schema_id": "vex_statements",
        "version": SEMANTIC_SCHEMA_VERSION,
        "domain": "VULNERABILITY_INTELLIGENCE",
        "primary_key": "statement_id",
        "required": ["statement_id", "vuln_id", "product_id", "status"],
        "columns": [
            ("statement_id", "string"),
            ("vuln_id", "string"),
            ("product_id", "string"),
            ("status", "string"),
            ("justification", "string"),
            ("document_version", "string"),
            ("timestamp", "string"),
            ("source_dataset", "string"),
        ],
    },
}


def list_semantic_schemas() -> list[dict[str, Any]]:
    return list(SEMANTIC_SCHEMAS.values())


# Ecosystem-aware version parsing (NOT naive lexicographical string comparison!)
_PRE_RE = re.compile(r"[-.]?(alpha|a|beta|b|rc|pre|dev|post)([0-9]*)", re.I)
_PART_RE = re.compile(r"[0-9]+|[A-Za-z]+")
_PEP440_STAGE = {"dev": -3, "alpha": -2, "a": -2, "beta": -1, "b": -1, "rc": 0, "pre": 0, "post": 1}


def parse_version_key(version: str, ecosystem: str = "generic") -> tuple[Any, ...]:
    """Return a structured comparable key respecting PyPI (PEP 440-style) vs npm (SemVer) rules."""
    raw = (version or "").strip().lstrip("vV")
    eco = (ecosystem or "generic").strip().lower()
    if not raw:
        return (0, (), (0, 0), "")

    # Epoch handling for PyPI
    epoch = 0
    if eco in {"pypi", "python"} and "!" in raw:
        ep, rest = raw.split("!", 1)
        if ep.isdigit():
            epoch = int(ep)
            raw = rest

    # Strip build metadata (+...) for SemVer / PEP 440 ordering
    if "+" in raw:
        raw = raw.split("+", 1)[0]

    pre_match = _PRE_RE.search(raw)
    core_str = raw[: pre_match.start()] if pre_match else raw
    nums = tuple(int(tok) for tok in _PART_RE.findall(core_str) if tok.isdigit())
    # Pad/compare core numerically without trailing zeros breaking 1.2 == 1.2.0
    core_norm = list(nums)
    while len(core_norm) > 1 and core_norm[-1] == 0:
        core_norm.pop()

    if not pre_match:
        stage_rank = (1, 0)  # stable release > pre-release (0, ...), < post-release (2, ...)
    else:
        st_lbl = pre_match.group(1).lower()
        st_num = int(pre_match.group(2)) if pre_match.group(2).isdigit() else 0
        if eco in {"pypi", "python"}:
            mapped = _PEP440_STAGE.get(st_lbl, -1)
            stage_rank = (2 if mapped > 0 else 0, mapped * 10000 + st_num)
        else:
            # SemVer: any pre-release precedes stable release
            stage_rank = (0, {"alpha": -3000, "a": -3000, "beta": -2000, "b": -2000, "rc": -1000}.get(st_lbl, -500) + st_num)

    return (epoch, tuple(core_norm), stage_rank, raw)


def compare_versions_ecosystem(v1: str, v2: str, ecosystem: str = "generic") -> int:
    """Compare two package versions under ecosystem-aware semantics (-1, 0, +1)."""
    k1 = parse_version_key(v1, ecosystem)
    k2 = parse_version_key(v2, ecosystem)
    # Compare epoch, padded numeric core, stage rank
    ep1, c1, s1, _ = k1
    ep2, c2, s2, _ = k2
    if ep1 != ep2:
        return -1 if ep1 < ep2 else 1
    mlen = max(len(c1), len(c2))
    p1 = c1 + (0,) * (mlen - len(c1))
    p2 = c2 + (0,) * (mlen - len(c2))
    if p1 != p2:
        return -1 if p1 < p2 else 1
    if s1 != s2:
        return -1 if s1 < s2 else 1
    return 0
