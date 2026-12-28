"""Unified read-only Threat Intelligence query facade (Phase 9.2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import polars as pl

from shield_rca.v3.threat_intelligence.defensive_coverage import summarize_defensive_coverage
from shield_rca.v3.threat_intelligence.indicator_catalog import defang_indicator, validate_and_normalize_indicator


class ThreatIntelligenceService:
    def __init__(self, dataset_root: Path | None):
        self.dataset_root = Path(dataset_root) if dataset_root else None
        self.pq = (self.dataset_root / "12_processed" / "parquet") if self.dataset_root else None
        self.mf = (self.dataset_root / "12_processed" / "manifests") if self.dataset_root else None

    def _p(self, rel: str) -> Path | None:
        if not self.pq:
            return None
        p = self.pq / rel
        return p if p.exists() else None

    def _cnt(self, rel: str) -> int:
        p = self._p(rel)
        if not p:
            return 0
        try:
            return int(pl.scan_parquet(p).select(pl.len()).collect().item())
        except Exception:
            return 0

    def get_overview(self) -> dict[str, Any]:
        ent_n = self._cnt("security_knowledge/mitre_attack/attack_entities_enterprise.parquet")
        ics_mob_n = self._cnt("security_knowledge/mitre_attack/attack_entities_ics_mobile.parquet")
        d3e_n = self._cnt("security_knowledge/mitre_d3fend/d3fend_entities.parquet")
        d3r_n = self._cnt("security_knowledge/mitre_d3fend/d3fend_relationships.parquet")
        cwe_n = self._cnt("security_knowledge/mitre_cwe/cwe_weaknesses.parquet")
        cap_n = self._cnt("security_knowledge/mitre_capec/capec_patterns.parquet")
        mb_n = self._cnt("threat_intelligence/malwarebazaar/malware_metadata_10k.parquet")
        nvd25_n = self._cnt("vulnerability_intelligence/nvd/nvd_2025_vulnerabilities.parquet")
        return {
            "phase": "9.2",
            "attack_enterprise_entities": ent_n,
            "attack_ics_mobile_entities": ics_mob_n,
            "d3fend_entities": d3e_n,
            "d3fend_relationship_assertions": d3r_n,
            "cwe_weaknesses": cwe_n,
            "capec_patterns": cap_n,
            "malware_metadata_rows": mb_n,
            "nvd_2025_vulns": nvd25_n,
            "safe_mode": True,
            "host_execution_enabled": False,
            "automatic_blocking_enabled": False,
            "automatic_quarantine_enabled": False,
            "automatic_patching_enabled": False,
        }

    def list_attack(self, *, domain: str = "ENTERPRISE", search: str = "", limit: int = 40) -> dict[str, Any]:
        dom = domain.strip().upper()
        rel = "security_knowledge/mitre_attack/attack_entities_enterprise.parquet" if dom == "ENTERPRISE" else "security_knowledge/mitre_attack/attack_entities_ics_mobile.parquet"
        p = self._p(rel)
        if not p:
            return {"domain": dom, "total": 0, "items": []}
        lf = pl.scan_parquet(p)
        if dom in {"ICS", "MOBILE"}:
            lf = lf.filter(pl.col("attack_domain") == dom)
        if search.strip():
            q = search.strip().lower()
            lf = lf.filter(pl.col("name").str.to_lowercase().str.contains(q, literal=True) | pl.col("external_id").fill_null("").str.to_lowercase().str.contains(q, literal=True))
        tot = int(lf.select(pl.len()).collect().item())
        return {"domain": dom, "total": tot, "items": lf.limit(max(1, min(limit, 100))).collect().to_dicts()}

    def list_d3fend(self, *, search: str = "", limit: int = 40) -> dict[str, Any]:
        p = self._p("security_knowledge/mitre_d3fend/d3fend_entities.parquet")
        if not p:
            return {"total": 0, "items": []}
        lf = pl.scan_parquet(p)
        if search.strip():
            q = search.strip().lower()
            lf = lf.filter(pl.col("entity_label").str.to_lowercase().str.contains(q, literal=True) | pl.col("entity_id").str.to_lowercase().str.contains(q, literal=True))
        tot = int(lf.select(pl.len()).collect().item())
        return {"total": tot, "items": lf.limit(max(1, min(limit, 100))).collect().to_dicts()}

    def list_malware_metadata(self, *, search: str = "", limit: int = 40) -> dict[str, Any]:
        p = self._p("threat_intelligence/malwarebazaar/malware_metadata_10k.parquet")
        if not p:
            return {"total": 0, "items": [], "metadata_only": True}
        lf = pl.scan_parquet(p)
        if search.strip():
            q = search.strip().lower()
            lf = lf.filter(pl.col("sha256").str.contains(q, literal=True) | pl.col("family_label").fill_null("").str.to_lowercase().str.contains(q, literal=True))
        tot = int(lf.select(pl.len()).collect().item())
        return {"total": tot, "items": lf.limit(max(1, min(limit, 100))).collect().to_dicts(), "metadata_only": True}

    def lookup_indicator_offline(self, raw_value: str) -> dict[str, Any]:
        norm, itype = validate_and_normalize_indicator(raw_value)
        if not norm or not itype:
            return {"valid": False, "input_defanged": defang_indicator(raw_value, "URL"), "matches": [], "note": "Invalid indicator format; zero external lookups performed."}
        matches: list[dict[str, Any]] = []
        if itype.value in {"SHA256", "SHA1", "MD5"}:
            p = self._p("threat_intelligence/malwarebazaar/malware_metadata_10k.parquet")
            if p:
                col = itype.value.lower()
                df = pl.scan_parquet(p).filter(pl.col(col) == norm).limit(10).collect()
                matches = df.to_dicts()
        return {
            "valid": True,
            "indicator_type": itype.value,
            "normalized": norm,
            "defanged": defang_indicator(norm, itype),
            "matches_count": len(matches),
            "matches": matches,
            "network_lookup_performed": False,
            "confirmed_compromise": False,
            "note": "Offline metadata match only; never establishes confirmed local compromise.",
        }

    def list_capec(self, *, search: str = "", limit: int = 40) -> dict[str, Any]:
        p = self._p("security_knowledge/mitre_capec/capec_patterns.parquet")
        if not p:
            return {"total": 0, "items": []}
        lf = pl.scan_parquet(p)
        if search.strip():
            q = search.strip().lower()
            lf = lf.filter(pl.col("capec_id").str.to_lowercase().str.contains(q, literal=True) | pl.col("name").str.to_lowercase().str.contains(q, literal=True))
        tot = int(lf.select(pl.len()).collect().item())
        return {"total": tot, "items": lf.limit(max(1, min(limit, 100))).collect().to_dicts()}

    def get_defensive_coverage(self) -> dict[str, Any]:
        return summarize_defensive_coverage(self._cnt("security_knowledge/mitre_d3fend/d3fend_entities.parquet"))

    def get_sources_status(self) -> dict[str, Any]:
        return {
            "sources": [
                {"source": "MITRE ATT&CK Enterprise", "scope": "FULL_DATASET", "rows": self._cnt("security_knowledge/mitre_attack/attack_entities_enterprise.parquet"), "freshness": "CURRENT"},
                {"source": "MITRE ATT&CK ICS + Mobile", "scope": "FULL_DATASET", "rows": self._cnt("security_knowledge/mitre_attack/attack_entities_ics_mobile.parquet"), "freshness": "CURRENT"},
                {"source": "MITRE D3FEND", "scope": "FULL_DATASET", "rows": self._cnt("security_knowledge/mitre_d3fend/d3fend_entities.parquet"), "freshness": "CURRENT"},
                {"source": "MITRE CWE", "scope": "FULL_DATASET", "rows": self._cnt("security_knowledge/mitre_cwe/cwe_weaknesses.parquet"), "freshness": "CURRENT"},
                {"source": "MITRE CAPEC", "scope": "FULL_DATASET", "rows": self._cnt("security_knowledge/mitre_capec/capec_patterns.parquet"), "freshness": "CURRENT"},
                {"source": "MalwareBazaar Metadata", "scope": "BOUNDED_SAMPLE", "rows": self._cnt("threat_intelligence/malwarebazaar/malware_metadata_10k.parquet"), "freshness": "PARTIAL"},
                {"source": "NVD 2025 Annual (CVSS/SSVC split)", "scope": "FULL_DATASET", "rows": self._cnt("vulnerability_intelligence/nvd/nvd_2025_vulnerabilities.parquet"), "freshness": "CURRENT"},
                {"source": "NVD 2024 Annual", "scope": "FULL_DATASET", "rows": self._cnt("vulnerability_intelligence/nvd/nvd_2024_vulnerabilities.parquet"), "freshness": "PARTIAL"},
                {"source": "NVD Modified Feed", "scope": "FULL_DATASET", "rows": self._cnt("vulnerability_intelligence/nvd/nvd_modified_vulnerabilities.parquet"), "freshness": "CURRENT"},
                {"source": "CISA KEV", "scope": "FULL_DATASET", "rows": self._cnt("vulnerability_intelligence/cisa_kev/kev_entries.parquet"), "freshness": "CURRENT"},
                {"source": "FIRST EPSS", "scope": "FULL_DATASET", "rows": self._cnt("vulnerability_intelligence/first_epss/epss_scores_full.parquet"), "freshness": "CURRENT"},
            ]
        }

    def get_timeline(self, limit: int = 40) -> dict[str, Any]:
        events: list[dict[str, Any]] = []
        kevp = self._p("vulnerability_intelligence/cisa_kev/kev_entries.parquet")
        if kevp:
            for r in pl.scan_parquet(kevp).sort("date_added", descending=True).limit(min(limit, 25)).collect().to_dicts():
                events.append({"event_type": "KEV_ADDED", "source_event_time": r.get("date_added"), "source": "CISA_KEV", "identifier": r.get("cve_id"), "summary": r.get("vulnerability_name")})
        mbp = self._p("threat_intelligence/malwarebazaar/malware_metadata_10k.parquet")
        if mbp:
            for r in pl.scan_parquet(mbp).sort("first_seen_utc", descending=True).limit(min(limit, 15)).collect().to_dicts():
                events.append({"event_type": "MALWARE_META_FIRST_SEEN", "source_event_time": r.get("first_seen_utc"), "source": "MALWAREBAZAAR_METADATA", "identifier": r["sha256"][:16], "summary": f"{r.get('file_type') or 'unknown'} / {r.get('family_label') or 'unclassified'}"})
        events.sort(key=lambda x: str(x.get("source_event_time") or ""), reverse=True)
        return {"events": events[:limit], "note": "Source event timestamps are kept distinct from local ingestion time."}
