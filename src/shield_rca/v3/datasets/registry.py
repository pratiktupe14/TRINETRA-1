"""Operational read-only Dataset Registry service for TRINETRA v3.0 (Phase 9.0B).

Reads existing `TRINETRA_V3_FINAL_DATASET_REGISTRY.json` & SHA-256 manifest,
reconciles against disk without hardcoded counts, and separates physical
availability from scientific ML training eligibility.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.core.config import V3Config
from shield_rca.v3.datasets.classification import CATEGORY_MAP, classify_dataset_type
from shield_rca.v3.datasets.discovery import discover_dataset_files


def _map_status(ver_status: str) -> str:
    vs = (ver_status or "").upper()
    if vs == "PLANNED_NOT_GENERATED":
        return "PLANNED_NOT_GENERATED"
    if "MISSING" in vs:
        return "MISSING"
    if "EXTERNAL" in vs:
        return "EXTERNAL_REFERENCE"
    if "CRDOWNLOAD" in vs:
        return "UNCONFIRMED_DOWNLOAD"
    if "CORRUPT" in vs or "FAIL" in vs:
        return "CORRUPTED"
    if "FULL" in vs or "PUBLISHER_MD5_VERIFIED" in vs or "CRC_OK" in vs:
        return "VERIFIED"
    if "HEADER" in vs or "LOCAL_SHA256" in vs:
        return "PARTIALLY_VERIFIED"
    return "AVAILABLE"


class V3DatasetRegistryService:
    """Thread-safe, TTL-cached Dataset Registry backed by read-only JSON manifests."""

    def __init__(self, config: V3Config):
        self.config = config
        self._lock = threading.Lock()
        self._records: list[dict[str, Any]] | None = None
        self._summary: dict[str, Any] | None = None
        self._integrity_findings: dict[str, Any] = {}
        self._loaded_at: float = 0.0
        self._registry_status: str = "UNCONFIGURED"

    def _find_registry_file(self) -> Path | None:
        if not self.config.dataset_root:
            return None
        candidates = [
            self.config.dataset_root / "13_reports" / "pre_phase9_final" / "TRINETRA_V3_FINAL_DATASET_REGISTRY.json",
            self.config.dataset_root / "13_reports" / "TRINETRA_V3_DATASET_REGISTRY.json",
        ]
        for c in candidates:
            if c.exists():
                return c
        return None

    def _find_sha_manifest(self) -> Path | None:
        if not self.config.dataset_root:
            return None
        p = self.config.dataset_root / "13_reports" / "pre_phase9_final" / "TRINETRA_V3_FINAL_SHA256_MANIFEST.json"
        return p if p.exists() else None

    def load(self, *, force_refresh: bool = False) -> list[dict[str, Any]]:
        ttl = max(1, int(self.config.registry_cache_ttl_s))
        now = time.monotonic()
        with self._lock:
            if not force_refresh and self._records is not None and (now - self._loaded_at) < ttl:
                return list(self._records)

        if not self.config.dataset_root:
            self._set_cache([], "UNCONFIGURED", {"registry_status": "UNCONFIGURED", "recognized_datasets": 0, "available_datasets": 0, "missing_datasets": 0})
            return []
        if not self.config.dataset_root.exists():
            self._set_cache([], "MISSING", {"registry_status": "MISSING", "recognized_datasets": 0, "available_datasets": 0, "missing_datasets": 0})
            return []

        reg_file = self._find_registry_file()
        raw_items: list[dict[str, Any]] = []
        if reg_file:
            from shield_rca.v3.infrastructure.storage_interfaces import JsonManifestAdapter

            adapter = JsonManifestAdapter(reg_file)
            payload = adapter.read() or {}
            raw_items = list(payload.get("datasets", []))

        disc = discover_dataset_files(self.config.dataset_root)
        sha_file = self._find_sha_manifest()
        sha_meta: dict[str, Any] = {}
        if sha_file:
            try:
                sha_meta = json.loads(sha_file.read_text(encoding="utf-8"))
            except Exception:
                sha_meta = {}

        checked_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        records: list[dict[str, Any]] = []
        for item in raw_items:
            cat_dir = str(item.get("category", ""))
            cat = CATEGORY_MAP.get(cat_dir, cat_dir.upper() or "UNKNOWN")
            did = str(item.get("dataset_id", ""))
            ver_st = str(item.get("verification_status", "UNKNOWN"))
            avail = _map_status(ver_st)
            rel_path = str(item.get("organized_path", "")).replace("\\", "/")

            # Verify live presence on disk when local path is expected
            if avail not in {"EXTERNAL_REFERENCE", "PLANNED_NOT_GENERATED", "MISSING"} and rel_path:
                target = self.config.dataset_root / rel_path
                if not target.exists():
                    avail = "MISSING"

            records.append(
                {
                    "dataset_id": did,
                    "display_name": str(item.get("dataset_name", did)),
                    "category": cat,
                    "classification": classify_dataset_type(cat, did, ver_st),
                    "version": str(item.get("version", "UNKNOWN")),
                    "source_name": str(item.get("source_url", "UNKNOWN")),
                    "provenance": str(item.get("original_path", "UNKNOWN")),
                    "relative_path": rel_path,
                    "format": str(item.get("file_format", "UNKNOWN")),
                    "compressed_size_bytes": item.get("file_size_bytes") if isinstance(item.get("file_size_bytes"), int) else None,
                    "extracted_size_bytes": None,
                    "record_count": None,
                    "feature_count": None,
                    "timestamp_available": None,
                    "label_available": item.get("label_status") not in {None, "", "UNLABELED_SYSTEM_LOGS", "PLANNED", "KNOWLEDGE_BASE", "DETECTION_RULES"},
                    "label_quality": str(item.get("label_status", "UNKNOWN")),
                    "checksum_sha256": None if item.get("sha256") in {None, "N/A", "SEE_CHECKSUMS_CSV", "EXCLUDED_EXTERNAL"} else str(item.get("sha256")),
                    "checksum_source": "PRE_PHASE9_MANIFEST" if sha_file else "UNKNOWN",
                    "archive_integrity_status": ver_st,
                    "schema_validation_status": "SAMPLED_VERIFIED" if avail in {"VERIFIED", "PARTIALLY_VERIFIED"} else "UNKNOWN",
                    "license_status": str(item.get("license", "UNKNOWN")),
                    "research_use_status": "ALLOWED" if "RESTRICTED" not in str(item.get("commercial_use_status", "")) else "CHECK_TERMS",
                    "commercial_use_status": str(item.get("commercial_use_status", "UNKNOWN")),
                    "training_eligible": bool(item.get("training_eligible", False)) and avail in {"VERIFIED", "PARTIALLY_VERIFIED"},
                    "validation_eligible": bool(item.get("validation_eligible", False)) and avail in {"VERIFIED", "PARTIALLY_VERIFIED"},
                    "testing_eligible": bool(item.get("validation_eligible", False)) and avail in {"VERIFIED", "PARTIALLY_VERIFIED"},
                    "associated_modules": [str(item.get("intended_module", ""))] if item.get("intended_module") else [],
                    "last_checked_at": checked_at,
                    "availability_status": avail,
                    "limitations": str(item.get("known_limitations", "")),
                    "verification_evidence": str(reg_file.name) if reg_file else "",
                }
            )

        summary = {
            "registry_status": "AVAILABLE" if reg_file else "PARTIALLY_VERIFIED",
            "recognized_datasets": len(records),
            "available_datasets": sum(1 for r in records if r["availability_status"] in {"VERIFIED", "PARTIALLY_VERIFIED", "AVAILABLE"}),
            "verified_datasets": sum(1 for r in records if r["availability_status"] == "VERIFIED"),
            "missing_datasets": sum(1 for r in records if r["availability_status"] == "MISSING"),
            "planned_datasets": sum(1 for r in records if r["availability_status"] == "PLANNED_NOT_GENERATED"),
            "external_references": sum(1 for r in records if r["availability_status"] == "EXTERNAL_REFERENCE"),
            "unconfirmed_downloads": sum(1 for r in records if r["availability_status"] == "UNCONFIRMED_DOWNLOAD"),
            "training_eligible_datasets": sum(1 for r in records if r["training_eligible"]),
            "knowledge_sources": sum(1 for r in records if r["classification"] == "KNOWLEDGE_BASE"),
            "detection_rule_sets": sum(1 for r in records if r["classification"] == "RULE_COLLECTION"),
            "physical_files_discovered": disc["physical_files"],
            "quarantined_files": disc["quarantined_files"],
            "incomplete_download_files": disc["incomplete_downloads"],
            "unconfirmed_download_files": disc["unconfirmed_downloads"],
            "manifest_files_count": sha_meta.get("dataset_files_count"),
            "manifest_total_gib": sha_meta.get("total_gib"),
            "last_checked_at": checked_at,
        }
        self._set_cache(records, summary["registry_status"], summary)
        return list(records)

    def _set_cache(self, records: list[dict[str, Any]], reg_status: str, summary: dict[str, Any]) -> None:
        with self._lock:
            self._records = records
            self._registry_status = reg_status
            self._summary = summary
            self._loaded_at = time.monotonic()

    def get_summary(self, *, force_refresh: bool = False) -> dict[str, Any]:
        self.load(force_refresh=force_refresh)
        with self._lock:
            return dict(self._summary or {})

    def list_datasets(
        self,
        *,
        search: str = "",
        category: str = "",
        status: str = "",
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        records = self.load()
        q = search.strip().lower()
        cat = category.strip().upper()
        st = status.strip().upper()
        filtered = [
            r
            for r in records
            if (not q or q in r["dataset_id"].lower() or q in r["display_name"].lower() or q in r["limitations"].lower())
            and (not cat or r["category"].upper() == cat)
            and (not st or r["availability_status"].upper() == st)
        ]
        total = len(filtered)
        page = max(1, page)
        page_size = max(1, min(page_size, 100))
        start = (page - 1) * page_size
        return {
            "items": filtered[start : start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
        }

    def get_dataset(self, dataset_id: str) -> dict[str, Any] | None:
        for r in self.load():
            if r["dataset_id"] == dataset_id:
                return r
        return None
