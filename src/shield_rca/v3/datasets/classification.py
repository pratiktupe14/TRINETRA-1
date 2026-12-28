"""Dataset classification helpers for TRINETRA v3.0."""

from __future__ import annotations

EXCLUDED_DIRS = frozenset({"99_unclassified", "13_reports", "11_metadata", "12_processed"})

CATEGORY_MAP: dict[str, str] = {
    "01_network_security": "NETWORK_SECURITY",
    "02_identity_security": "IDENTITY_SECURITY",
    "03_system_intelligence": "SYSTEM_INTELLIGENCE",
    "04_code_security": "CODE_SECURITY",
    "05_vulnerability_intelligence": "VULNERABILITY_INTELLIGENCE",
    "06_threat_intelligence": "THREAT_INTELLIGENCE",
    "07_detection_rules": "DETECTION_RULES",
    "08_defensive_intervention": "DEFENSIVE_INTERVENTION",
    "09_recovery_outcome": "RECOVERY_OUTCOME",
    "10_authorized_telemetry": "AUTHORIZED_TELEMETRY",
}


def classify_dataset_type(category: str, dataset_id: str, verification_status: str) -> str:
    vs = (verification_status or "").upper()
    did = (dataset_id or "").lower()
    if "EXTERNAL" in vs:
        return "EXTERNAL_REFERENCE"
    if "PLANNED" in vs:
        return "PLANNED"
    if category == "VULNERABILITY_INTELLIGENCE" or did in {"mitre_attack_enterprise", "mitre_attack_mobile", "mitre_attack_ics", "mitre_d3fend", "mitre_capec"}:
        return "KNOWLEDGE_BASE"
    if category == "DETECTION_RULES":
        return "RULE_COLLECTION"
    if did in {"cic_iot2023", "edge_iiotset"}:
        return "PREPROCESSED"
    if did == "ctu13":
        return "SAMPLE"
    if category == "CODE_SECURITY":
        return "CONTROLLED_FIXTURE"
    if did == "malwarebazaar_metadata":
        return "DERIVED"
    return "ORIGINAL_RAW"
