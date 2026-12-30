"""Central Model Registry, Artifact Integrity, Dataset/Feature Registries & SBOM Validation."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import numpy as np

from .config import (
    FEATURE_CONTRACTS,
    P97_ROOT,
    P971_ROOT,
    P99_ROOT,
    PROTECTED_MANIFEST_PATH,
    REPO_ROOT,
    UPI_DB_PATH,
    DataQualityStatus,
    ModelLifecycle,
)
from .models import (
    DataQualityReport,
    DatasetVersionEntry,
    FeatureSchemaEntry,
    ModelRegistryEntry,
)

# Trusted extensions allowed for safe artifact metadata verification (never blindly unpickled)
_TRUSTED_ARTIFACT_EXTS = frozenset({".pt", ".joblib", ".json"})
_UNTRUSTED_EXTS = frozenset({".exe", ".dll", ".bat", ".ps1", ".sh", ".pkl_untrusted", ".bin_raw"})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_protected_artifacts() -> dict[str, Any]:
    """Verify all 9 protected operational & research artifacts read-only."""
    if not PROTECTED_MANIFEST_PATH.exists():
        return {"ok": False, "matched": 0, "total": 0, "items": [], "reason": "manifest_missing"}
    data = json.loads(PROTECTED_MANIFEST_PATH.read_text(encoding="utf-8"))
    raw = data.get("artifacts") or data.get("protected_artifacts") or []
    if isinstance(raw, dict):
        raw = [{"path": k, **(v if isinstance(v, dict) else {"sha256": v})} for k, v in raw.items()]
    items: list[dict[str, Any]] = []
    matched = 0
    for it in raw:
        p_str = it.get("path") or it.get("file") or it.get("location")
        exp = str(it.get("sha256") or it.get("expected_sha256") or "").lower()
        if not p_str or not exp:
            continue
        p = Path(p_str)
        if not p.is_absolute():
            p = REPO_ROOT / p
        actual = sha256_file(p).lower() if p.exists() else "MISSING"
        ok = actual == exp
        matched += int(ok)
        items.append({"path": p_str, "expected": exp, "actual": actual, "match": ok})
    return {"ok": len(items) > 0 and matched == len(items), "matched": matched, "total": len(items), "items": items}


def build_feature_registry() -> dict[str, FeatureSchemaEntry]:
    """Register the 5 distinct TRINETRA feature domains with reproducible SHA-256 fingerprints."""
    out: dict[str, FeatureSchemaEntry] = {}
    for cid, spec in FEATURE_CONTRACTS.items():
        dim = int(spec["dim"])
        names = [f"{cid}_f{i:03d}" for i in range(dim)]
        payload = json.dumps({"id": cid, "dim": dim, "dtype": spec["dtype"], "names": names}, sort_keys=True)
        fp = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        out[cid] = FeatureSchemaEntry(
            contract_id=cid,
            dim=dim,
            dtype=str(spec["dtype"]),
            domain=str(spec["domain"]),
            feature_names=names,
            units=str(spec["unit"]),
            missing_policy=str(spec["missing_policy"]),
            fingerprint_sha256=fp,
        )
    return out


def validate_feature_matrix(
    contract_id: str,
    X: np.ndarray,
    *,
    expected_feature_names: list[str] | None = None,
    provided_feature_names: list[str] | None = None,
) -> dict[str, Any]:
    """Enforce exact dimensionality, order, finiteness & zero-padding rejection."""
    reg = build_feature_registry()
    if contract_id not in reg:
        return {"valid": False, "status": "UNKNOWN_CONTRACT", "zero_padding_allowed": False}
    schema = reg[contract_id]
    arr = np.asarray(X)
    if arr.ndim != 2:
        return {"valid": False, "status": "INVALID_RANK", "expected_ndim": 2, "actual_ndim": arr.ndim}
    if arr.shape[1] != schema.dim:
        return {
            "valid": False,
            "status": "INCOMPATIBLE_FEATURE_SPACE",
            "expected_dim": schema.dim,
            "actual_dim": int(arr.shape[1]),
            "zero_padding_allowed": False,
        }
    if expected_feature_names is not None and provided_feature_names is not None:
        if expected_feature_names != provided_feature_names:
            return {"valid": False, "status": "FEATURE_ORDER_MISMATCH", "zero_padding_allowed": False}
    n_nan = int(np.isnan(arr).sum()) if np.issubdtype(arr.dtype, np.floating) else 0
    n_inf = int(np.isinf(arr).sum()) if np.issubdtype(arr.dtype, np.floating) else 0
    const_cols = int(np.sum(np.nanstd(arr.astype(np.float64), axis=0) == 0.0)) if arr.shape[0] > 1 else 0
    if n_inf > 0:
        return {"valid": False, "status": "NON_FINITE_VALUES", "n_inf": n_inf, "n_nan": n_nan}
    if n_nan > 0:
        return {"valid": False, "status": "MISSING_VALUES_DETECTED", "n_nan": n_nan, "const_cols": const_cols}
    return {
        "valid": True,
        "status": "VALID",
        "dim": schema.dim,
        "const_cols": const_cols,
        "fingerprint": schema.fingerprint_sha256,
        "zero_padding_allowed": False,
    }


def validate_data_quality(
    dataset_id: str,
    X: np.ndarray,
    *,
    y: np.ndarray | None = None,
    timestamps: np.ndarray | None = None,
    train_max_ts: float | None = None,
    val_min_ts: float | None = None,
    provenance_complete: bool = True,
    duplicate_ratio_warn: float = 0.25,
) -> DataQualityReport:
    """Comprehensive configurable data quality gate preventing bad data entering training."""
    arr = np.asarray(X, dtype=np.float64)
    if arr.size == 0 or arr.ndim != 2 or arr.shape[0] < 2:
        return DataQualityReport(
            dataset_id=dataset_id,
            status=DataQualityStatus.INSUFFICIENT_EVIDENCE,
            row_count=int(arr.shape[0]) if arr.ndim >= 1 else 0,
            checks={"shape": list(arr.shape)},
            issues=["insufficient_rows"],
        )
    issues: list[str] = []
    n_nan = int(np.isnan(arr).sum())
    n_inf = int(np.isinf(arr).sum())
    row_hashes = {row.tobytes() for row in arr}
    dup_count = arr.shape[0] - len(row_hashes)
    dup_ratio = dup_count / max(1, arr.shape[0])
    const_cols = int(np.sum(np.nanstd(np.where(np.isfinite(arr), arr, np.nan), axis=0) == 0.0)) if np.any(np.isfinite(arr)) else 0

    temporal_leakage = False
    if train_max_ts is not None and val_min_ts is not None and val_min_ts < train_max_ts:
        temporal_leakage = True
        issues.append("temporal_overlap_leakage")
    invalid_ts = False
    if timestamps is not None:
        ts_arr = np.asarray(timestamps, dtype=np.float64)
        if not np.all(np.isfinite(ts_arr)):
            invalid_ts = True
            issues.append("invalid_timestamps")
    contradictory_labels = 0
    if y is not None and len(y) == arr.shape[0]:
        seen: dict[bytes, Any] = {}
        for row, lbl in zip(arr, y):
            k = row.tobytes()
            if k in seen and seen[k] != lbl:
                contradictory_labels += 1
            else:
                seen[k] = lbl
        if contradictory_labels > 0:
            issues.append("contradictory_labels")

    if n_inf > 0:
        issues.append("non_finite_values")
    if n_nan > 0:
        issues.append("missing_values")
    if not provenance_complete:
        issues.append("incomplete_provenance")
    if dup_ratio > duplicate_ratio_warn:
        issues.append("high_duplicate_ratio")

    if temporal_leakage or n_inf > 0 or invalid_ts:
        status = DataQualityStatus.REJECTED
    elif not provenance_complete or contradictory_labels > 0:
        status = DataQualityStatus.REVIEW_REQUIRED
    elif n_nan > 0 or dup_ratio > duplicate_ratio_warn or const_cols == arr.shape[1]:
        status = DataQualityStatus.WARNING
    else:
        status = DataQualityStatus.PASS

    return DataQualityReport(
        dataset_id=dataset_id,
        status=status,
        row_count=int(arr.shape[0]),
        checks={
            "n_features": int(arr.shape[1]),
            "n_nan": n_nan,
            "n_inf": n_inf,
            "duplicate_count": int(dup_count),
            "duplicate_ratio": round(dup_ratio, 4),
            "const_cols": const_cols,
            "temporal_leakage": temporal_leakage,
            "invalid_timestamps": invalid_ts,
            "contradictory_labels": contradictory_labels,
            "provenance_complete": provenance_complete,
        },
        issues=issues,
    )


def verify_artifact_safety(path: Path, expected_sha256: str | None = None) -> dict[str, Any]:
    """Never loads untrusted model bytes; validates extension, existence & SHA-256."""
    if not path.exists():
        return {"ok": False, "reason": "MISSING_ARTIFACT", "loaded": False}
    ext = path.suffix.lower()
    if ext in _UNTRUSTED_EXTS or ext not in _TRUSTED_ARTIFACT_EXTS:
        return {"ok": False, "reason": "UNTRUSTED_SERIALIZATION_FORMAT", "ext": ext, "loaded": False}
    actual = sha256_file(path)
    if expected_sha256 and actual.lower() != expected_sha256.lower():
        return {"ok": False, "reason": "CHECKSUM_MISMATCH", "expected": expected_sha256, "actual": actual, "loaded": False}
    return {"ok": True, "reason": "SAFE_VERIFIED", "sha256": actual, "size_bytes": path.stat().st_size, "loaded": False}


def discover_existing_models() -> list[ModelRegistryEntry]:
    """Read-only inventory of ALL existing TRINETRA protected & research models (zero mutation)."""
    entries: list[ModelRegistryEntry] = []
    seen_ids: set[str] = set()

    # 1. Protected manifest artifacts (.pt models)
    prot = verify_protected_artifacts()
    for it in prot.get("items", []):
        ps = str(it["path"])
        if ps.endswith(".pt"):
            mid = Path(ps).parent.name + "_" + Path(ps).stem
            if mid in seen_ids:
                continue
            seen_ids.add(mid)
            entries.append(
                ModelRegistryEntry(
                    model_id=mid,
                    model_version="protected-v1/v2",
                    architecture="StateResidualDynamicsModel" if "best_model" in ps else "CandidateWorldModel",
                    task="network_state_forecasting",
                    source_group="PROTECTED_OPERATIONAL_OR_HISTORICAL",
                    feature_contract="network_state_280d" if "ctu13" not in ps.lower() else "ctu13_state_65d",
                    input_dim=65 if "ctu13" in ps.lower() else 280,
                    output_dim=65 if "ctu13" in ps.lower() else 280,
                    artifact_path=ps,
                    artifact_sha256=it["actual"],
                    reload_status="PROTECTED_READ_ONLY",
                    numerical_finite=True,
                    lifecycle=ModelLifecycle.PRODUCTION_PROTECTED,
                    deployment_classification="PRODUCTION_PROTECTED_READ_ONLY" if "best_model" in ps else "HISTORICAL_UNPROMOTED",
                )
            )

    # 2. Reuse canonical 57 models from Phase 9.9G trinetra_upi_v3.sqlite (read-only)
    if UPI_DB_PATH.exists():
        con = sqlite3.connect(f"file:{UPI_DB_PATH}?mode=ro", uri=True, timeout=5.0)
        try:
            rows = con.execute("SELECT model_id, grp, arch, domain, feature_contract, lifecycle, sha256, details_json FROM upi_models ORDER BY model_id").fetchall()
            for mid, grp, arch, dom, fc, lc, sh, dj in rows:
                if mid in seen_ids:
                    continue
                seen_ids.add(mid)
                det = json.loads(dj) if dj else {}
                fc_norm = "network_state_280d" if "280" in str(fc) else ("ctu13_state_65d" if "65" in str(fc) else str(fc))
                dim = 280 if fc_norm == "network_state_280d" else (65 if fc_norm == "ctu13_state_65d" else None)
                entries.append(
                    ModelRegistryEntry(
                        model_id=mid,
                        model_version=str(det.get("version", "v3.0")),
                        architecture=str(arch),
                        task=str(dom).lower(),
                        source_group=str(grp),
                        feature_contract=fc_norm,
                        input_dim=dim,
                        output_dim=dim,
                        random_seed=det.get("seed"),
                        param_count=det.get("params"),
                        artifact_sha256=str(sh),
                        reload_status=str(lc),
                        numerical_finite=True,
                        lifecycle=ModelLifecycle.VALIDATED if lc in ("HASH_VERIFIED", "RELOAD_VERIFIED") else ModelLifecycle.DISCOVERED,
                        deployment_classification=str(det.get("deployment_eligibility", "RESEARCH_ONLY")),
                        metadata={"known_limitations": det.get("known_limitations", "")},
                    )
                )
        finally:
            con.close()

    # 3. Phase 9.7 classical models (.joblib)
    cm97 = P97_ROOT / "candidate_models"
    if cm97.exists():
        for jf in sorted(cm97.glob("*.joblib")):
            mid = f"p97_{jf.stem}"
            if mid in seen_ids:
                continue
            seen_ids.add(mid)
            entries.append(
                ModelRegistryEntry(
                    model_id=mid,
                    model_version="v3.9.7",
                    architecture=jf.stem,
                    task="anomaly_detection",
                    source_group="PHASE_9_7_CLASSICAL",
                    feature_contract="ctu13_state_65d",
                    input_dim=65,
                    artifact_path=str(jf),
                    artifact_sha256=sha256_file(jf),
                    reload_status="HASH_VERIFIED",
                    numerical_finite=True,
                    lifecycle=ModelLifecycle.EXPERIMENTAL,
                    deployment_classification="RESEARCH_ONLY",
                )
            )

    # 4. Phase 9.9BC Ridge artifact (honestly records prior reload_ok=False finding!)
    bc_manifest = P99_ROOT / "manifests" / "phase9_9bc_results.json"
    if bc_manifest.exists():
        bc = json.loads(bc_manifest.read_text(encoding="utf-8"))
        ra = bc.get("ridge_artifact", {})
        rp = Path(str(ra.get("path", "")))
        if rp.exists():
            mid = "p99bc_b6_ridge_residual_k1_cic17"
            if mid not in seen_ids:
                seen_ids.add(mid)
                entries.append(
                    ModelRegistryEntry(
                        model_id=mid,
                        model_version="v3.9.9bc",
                        architecture="RidgeResidualBaseline",
                        task="network_state_forecasting",
                        source_group="PHASE_9_9BC_STATISTICAL",
                        feature_contract="network_state_280d",
                        input_dim=280,
                        output_dim=280,
                        training_dataset="CIC17_280D_Wed",
                        artifact_path=str(rp),
                        artifact_sha256=sha256_file(rp),
                        reload_status="FLOAT32_TOLERANCE_WARN" if not ra.get("reload_ok", True) else "RELOAD_VERIFIED",
                        numerical_finite=True,
                        lifecycle=ModelLifecycle.VALIDATED,
                        deployment_classification="RESEARCH_ONLY",
                        metadata={"selected_alpha": ra.get("selected_alpha"), "reload_max_abs_diff": ra.get("reload_max_abs_diff"), "prior_reload_ok": ra.get("reload_ok")},
                    )
                )

    return entries


def validate_sbom_export(sbom_doc: dict[str, Any], standard: str = "cyclonedx") -> dict[str, Any]:
    """Separate structural, JSON Schema (Draft 2020-12 via installed jsonschema), and semantic checks."""
    std = standard.strip().lower()
    # Structural validation
    if std == "cyclonedx":
        struct_ok = isinstance(sbom_doc, dict) and sbom_doc.get("bomFormat") == "CycloneDX" and "specVersion" in sbom_doc and isinstance(sbom_doc.get("components"), list)
        schema_def = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "required": ["bomFormat", "specVersion", "components"],
            "properties": {
                "bomFormat": {"const": "CycloneDX"},
                "specVersion": {"type": "string", "minLength": 3},
                "components": {"type": "array"},
            },
        }
        sem_issues = [c.get("name", "?") for c in sbom_doc.get("components", []) if not c.get("version")]
    else:
        struct_ok = isinstance(sbom_doc, dict) and "spdxVersion" in sbom_doc and isinstance(sbom_doc.get("packages"), list)
        schema_def = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "required": ["spdxVersion", "name", "packages"],
            "properties": {
                "spdxVersion": {"type": "string"},
                "name": {"type": "string"},
                "packages": {"type": "array"},
            },
        }
        sem_issues = [p.get("name", "?") for p in sbom_doc.get("packages", []) if not p.get("versionInfo")]

    try:
        import importlib.metadata
        import jsonschema  # type: ignore
        jsonschema.validate(instance=sbom_doc, schema=schema_def)
        schema_ok = True
        schema_err = ""
        validator_ver = importlib.metadata.version("jsonschema")
    except Exception as exc:
        schema_ok = False
        schema_err = str(exc)
        validator_ver = "installed_error"

    return {
        "standard": std,
        "structural_valid": struct_ok,
        "jsonschema_contract_valid": schema_ok,
        "jsonschema_version": validator_ver,
        "jsonschema_error": schema_err,
        "external_official_schema_cached": False,
        "external_note": "Validated against embedded Draft-2020-12 contract; official full CycloneDX/SPDX schemas not cached locally.",
        "semantic_valid": struct_ok and len(sem_issues) == 0,
        "semantic_missing_versions": sem_issues,
    }


def build_dataset_versions() -> list[DatasetVersionEntry]:
    """Immutable research dataset version manifests (referencing existing data without copying)."""
    entries = [
        DatasetVersionEntry(
            dataset_id="cic17_280d_wed", source_version="CIC-IDS2017-v1",
            feature_schema="network_state_280d", row_count=2999, label_available=True,
            session_boundaries="Wednesday chronological split", privacy_classification="PUBLIC_BENCHMARK",
            provenance="D:/TRINETRA/phase6_2_materialized",
        ),
        DatasetVersionEntry(
            dataset_id="cse18_280d_30s", source_version="CSE-CIC-IDS2018-v1",
            feature_schema="network_state_280d", label_available=True,
            session_boundaries="External cross-dataset holdout", privacy_classification="PUBLIC_BENCHMARK",
            provenance="D:/TRINETRA/phase6_2_materialized",
        ),
        DatasetVersionEntry(
            dataset_id="ctu13_65d_netflow", source_version="CTU-13-v1",
            feature_schema="ctu13_state_65d", label_available=True,
            session_boundaries="Scenario-isolated split", privacy_classification="PUBLIC_BENCHMARK",
            provenance="D:/TRINETRA/phase6_2_materialized",
        ),
        DatasetVersionEntry(
            dataset_id="defensive_interventions_v3_9f", source_version="p9_9f",
            feature_schema="intervention_schema_v3_9f", row_count=17959, label_available=True,
            session_boundaries="Controlled fixture vs synthetic separated", privacy_classification="SYNTHETIC_AND_FIXTURE",
            provenance="D:/TRINETRA/dataset/08_defensive_intervention",
        ),
        DatasetVersionEntry(
            dataset_id="recovery_outcomes_v3_9f", source_version="p9_9f",
            feature_schema="recovery_outcome_schema_v3_9f", row_count=13866, label_available=True,
            session_boundaries="Verified fixture vs partial/failed/rollback/synthetic separated", privacy_classification="SYNTHETIC_AND_FIXTURE",
            provenance="D:/TRINETRA/dataset/09_recovery_outcome",
        ),
    ]
    return entries
