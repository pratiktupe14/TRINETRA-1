"""Dataset-specific adapter catalog across all TRINETRA v3.0 domains (Phase 9.0D)."""

from __future__ import annotations

from typing import Any

DATASET_ADAPTERS: list[dict[str, Any]] = [
    # Network Security
    {"adapter_id": "net_ciciot2023", "dataset": "CICIoT2023", "domain": "NETWORK_SECURITY", "schema": "v3_network_flow", "format": "RAR(CSV)", "role": "ML_SUBSET", "mode": "BOUNDED_SAMPLE_ONLY"},
    {"adapter_id": "net_edge_iiotset", "dataset": "Edge-IIoTset", "domain": "NETWORK_SECURITY", "schema": "v3_network_flow", "format": "RAR(CSV)", "role": "ML_SUBSET", "mode": "BOUNDED_SAMPLE_ONLY"},
    {"adapter_id": "net_ctu13", "dataset": "CTU-13 (Scenario 1)", "domain": "NETWORK_SECURITY", "schema": "v3_network_flow", "format": "BiNetFlow", "role": "ML_SAMPLE", "mode": "STREAMING"},
    {"adapter_id": "net_cicids_ext", "dataset": "CIC-IDS2017 / CSE-CIC-IDS2018", "domain": "NETWORK_SECURITY", "schema": "v1_domain_a_280d", "format": "ZIP/CSV", "role": "EXTERNAL_REF", "mode": "LEGACY_READ_ONLY"},
    # Identity Intelligence
    {"adapter_id": "id_lanl_auth", "dataset": "LANL Authentication", "domain": "IDENTITY_SECURITY", "schema": "v3_identity_event", "format": "GZ(TXT)", "role": "ML_STREAM", "mode": "STREAMING"},
    {"adapter_id": "id_lanl_proc", "dataset": "LANL Process", "domain": "IDENTITY_SECURITY", "schema": "v3_identity_event", "format": "GZ(TXT)", "role": "ML_STREAM", "mode": "STREAMING"},
    {"adapter_id": "id_lanl_flows", "dataset": "LANL Network Flows", "domain": "IDENTITY_SECURITY", "schema": "v3_network_flow", "format": "GZ(TXT)", "role": "ML_STREAM", "mode": "STREAMING"},
    {"adapter_id": "id_lanl_dns", "dataset": "LANL DNS", "domain": "IDENTITY_SECURITY", "schema": "v3_identity_event", "format": "GZ(TXT)", "role": "SUPPORTING", "mode": "STREAMING"},
    {"adapter_id": "id_lanl_redteam", "dataset": "LANL Red Team Labels", "domain": "IDENTITY_SECURITY", "schema": "v3_identity_event", "format": "GZ(TXT)", "role": "LABELS", "mode": "STREAMING"},
    # System Intelligence
    {"adapter_id": "sys_loghub_windows", "dataset": "LogHub Windows", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "TAR.GZ+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_linux", "dataset": "LogHub Linux", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "TAR.GZ+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_apache", "dataset": "LogHub Apache", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "TAR.GZ+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_openssh", "dataset": "LogHub OpenSSH", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "TAR.GZ+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_openstack", "dataset": "LogHub OpenStack", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "TAR.GZ+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_hdfs", "dataset": "LogHub HDFS", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "ZIP+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_hadoop", "dataset": "LogHub Hadoop", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "ZIP+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_loghub_bgl", "dataset": "LogHub BGL", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "ZIP+TXT", "role": "ML_LOG", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "sys_aiops_2020", "dataset": "AIOps Challenge 2020", "domain": "SYSTEM_INTELLIGENCE", "schema": "v3_system_log", "format": "ZIP", "role": "ML_FAILURE_PRED", "mode": "BOUNDED_SAMPLE_ONLY"},
    # Vulnerability Intelligence
    {"adapter_id": "vuln_nvd", "dataset": "NIST NVD CVE 2.0", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_vuln_advisory", "format": "ZIP/GZ(JSON)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    {"adapter_id": "vuln_osv_pypi", "dataset": "OSV PyPI", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_vuln_advisory", "format": "ZIP(JSON)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    {"adapter_id": "vuln_osv_npm", "dataset": "OSV npm", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_vuln_advisory", "format": "ZIP(JSON)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    {"adapter_id": "vuln_cisa_kev", "dataset": "CISA KEV", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_vuln_advisory", "format": "JSON/CSV", "role": "KNOWLEDGE_BASE", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "vuln_first_epss", "dataset": "FIRST EPSS", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_vuln_advisory", "format": "GZ(CSV)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    {"adapter_id": "vuln_cisa_vulnrichment", "dataset": "CISA Vulnrichment", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_vuln_advisory", "format": "ZIP(JSON)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    # Security Knowledge
    {"adapter_id": "ti_mitre_attack", "dataset": "MITRE ATT&CK (3 domains)", "domain": "THREAT_INTELLIGENCE", "schema": "v3_threat_knowledge", "format": "JSON(STIX)", "role": "KNOWLEDGE_BASE", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "ti_mitre_d3fend", "dataset": "MITRE D3FEND", "domain": "THREAT_INTELLIGENCE", "schema": "v3_threat_knowledge", "format": "JSON/CSV/OWL", "role": "KNOWLEDGE_BASE", "mode": "SAMPLE_PARQUET_READY"},
    {"adapter_id": "ti_mitre_cwe", "dataset": "MITRE CWE", "domain": "VULNERABILITY_INTELLIGENCE", "schema": "v3_threat_knowledge", "format": "ZIP(XML)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    {"adapter_id": "ti_mitre_capec", "dataset": "MITRE CAPEC", "domain": "THREAT_INTELLIGENCE", "schema": "v3_threat_knowledge", "format": "ZIP(XML)", "role": "KNOWLEDGE_BASE", "mode": "STREAMING"},
    # Code Security (isolated source data — NEVER executed)
    {"adapter_id": "code_owasp_py", "dataset": "OWASP Benchmark Python", "domain": "CODE_SECURITY", "schema": "ISOLATED_SOURCE", "format": "ZIP", "role": "CONTROLLED_BENCHMARK", "mode": "NO_EXECUTION"},
    {"adapter_id": "code_juliet", "dataset": "NIST Juliet C/C++ & Java", "domain": "CODE_SECURITY", "schema": "ISOLATED_SOURCE", "format": "ZIP", "role": "CONTROLLED_BENCHMARK", "mode": "NO_EXECUTION"},
]
