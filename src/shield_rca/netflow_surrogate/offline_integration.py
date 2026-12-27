"""Authorized Offline Native NetFlow / Argus Surrogate Integration (Phase 4.2).

Strict Engineering & Scientific Invariants:
1. 100% OFFLINE (SAFE_MODE=True): Zero live socket listeners, zero NetFlow collector
   daemons, zero active network capture. Only reads authorized local `.binetflow`/CSV
   files or local archived `.binetflow` entries (e.g., CTU13.zip).
2. SCHEMA ISOLATION: Native 14-column Argus NetFlow is converted causally into
   31 behavioral features (`NetFlowFeatureExtractor`) and scored with `NetFlowSurrogateModel`.
   It is NEVER fed directly to the 280-D CIC-IDS2017 World Model (`best_model.pt`).
3. STRICT CAUSALITY & ZERO LEAKAGE: Chronological train/validation/evaluation split
   for `.binetflow` runs; raw IPs are NEVER included as model features.
4. HONEST UNAVAILABLE HANDLING: Missing files or unsupported schemas return explicit
   structured `UNAVAILABLE` / `SCHEMA_INCOMPATIBLE` results rather than mock values.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import os
import time
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .feature_extractor import NetFlowFeatureExtractor
from .surrogate_model import NetFlowSurrogateModel

logger = logging.getLogger(__name__)

SAFE_MODE: bool = os.getenv("SAFE_MODE", "true").lower() in ("true", "1", "yes")

REQUIRED_ARGUS_NETFLOW_COLUMNS = (
    "Dur",
    "Proto",
    "SrcAddr",
    "DstAddr",
    "TotPkts",
    "TotBytes",
    "SrcBytes",
)

RECOMMENDED_ARGUS_NETFLOW_COLUMNS = (
    "StartTime",
    "Dur",
    "Proto",
    "SrcAddr",
    "Sport",
    "Dir",
    "DstAddr",
    "Dport",
    "State",
    "sTos",
    "dTos",
    "TotPkts",
    "TotBytes",
    "SrcBytes",
)


@dataclass
class HostNetFlowFinding:
    """Host-level aggregated behavioral finding from Native NetFlow scoring."""

    host_ip: str
    flow_count: int
    anomalous_flow_count: int
    anomaly_rate: float
    max_flow_score: float
    mean_topk_score: float
    unique_dst_ips: int
    unique_dports: int
    total_bytes: float
    src_bytes: float
    flows_per_sec: float
    unusual_port_detected: bool
    flagged: bool
    provenance: str = "NATIVE_ARGUS_NETFLOW_31D_SURROGATE"
    model_type: str = "NetFlow_HistGBM"
    correlated_case_id: str | None = None
    threat_assessment_category: str | None = None
    cyberheal_incident_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class HostLevelNetFlowAggregator:
    """Aggregates flow-level NetFlow surrogate scores cleanly to SrcAddr host entities."""

    UNUSUAL_PORTS = frozenset({4444, 5555, 6667, 6697, 1337, 31337, 8081, 9001, 2323})

    @classmethod
    def aggregate(
        cls,
        df: pd.DataFrame,
        scores: np.ndarray,
        threshold: float,
        *,
        model_type: str = "NetFlow_HistGBM",
        top_k: int = 5,
    ) -> list[HostNetFlowFinding]:
        if df.empty or len(scores) != len(df):
            return []

        work = df.copy()
        work["_score"] = np.asarray(scores, dtype=np.float64)
        work["_is_anom"] = work["_score"] >= float(threshold)
        findings: list[HostNetFlowFinding] = []

        for src_ip, grp in work.groupby("SrcAddr", sort=False):
            ip_str = str(src_ip or "").strip()
            if not ip_str:
                continue
            sc = np.sort(grp["_score"].to_numpy(dtype=np.float64))[::-1]
            k_slice = sc[: min(top_k, len(sc))]
            mean_topk = float(np.mean(k_slice)) if len(k_slice) else 0.0
            max_sc = float(sc[0]) if len(sc) else 0.0
            n_flows = int(len(grp))
            n_anom = int(grp["_is_anom"].sum())
            anom_rate = float(n_anom / n_flows) if n_flows > 0 else 0.0

            uniq_dst = int(grp["DstAddr"].nunique()) if "DstAddr" in grp.columns else 0
            if "Dport" in grp.columns:
                dports = pd.to_numeric(grp["Dport"], errors="coerce").dropna().astype(int)
                uniq_dp = int(dports.nunique())
                unusual = bool(any(int(p) in cls.UNUSUAL_PORTS for p in dports.unique()))
            else:
                uniq_dp = 0
                unusual = False

            dur_sum = float(pd.to_numeric(grp["Dur"], errors="coerce").fillna(0.0).sum()) if "Dur" in grp.columns else 0.0
            fps = float(n_flows / max(dur_sum, 1.0))
            tot_b = float(pd.to_numeric(grp["TotBytes"], errors="coerce").fillna(0.0).sum()) if "TotBytes" in grp.columns else 0.0
            src_b = float(pd.to_numeric(grp["SrcBytes"], errors="coerce").fillna(0.0).sum()) if "SrcBytes" in grp.columns else 0.0

            flagged = bool(mean_topk >= float(threshold) and (n_anom >= 2 or max_sc >= min(0.99, float(threshold) + 0.15)))
            findings.append(
                HostNetFlowFinding(
                    host_ip=ip_str,
                    flow_count=n_flows,
                    anomalous_flow_count=n_anom,
                    anomaly_rate=round(anom_rate, 4),
                    max_flow_score=round(max_sc, 4),
                    mean_topk_score=round(mean_topk, 4),
                    unique_dst_ips=uniq_dst,
                    unique_dports=uniq_dp,
                    total_bytes=round(tot_b, 2),
                    src_bytes=round(src_b, 2),
                    flows_per_sec=round(fps, 3),
                    unusual_port_detected=unusual,
                    flagged=flagged,
                    model_type=model_type,
                )
            )

        findings.sort(key=lambda f: (f.flagged, f.mean_topk_score, f.max_flow_score), reverse=True)
        return findings


def discover_offline_netflow_sources(repo_root: Path | None = None) -> list[dict[str, Any]]:
    """Discover authorized offline NetFlow / Argus sources without external network I/O."""
    from ..config_paths import get_ctu13_dir, get_ctu13_zip_path

    root = (repo_root or Path(".")).resolve()
    sources: list[dict[str, Any]] = []

    search_dirs = [
        get_ctu13_dir(root),
        root / "artifacts" / "datasets",
        root / "tests" / "fixtures",
    ]
    seen_dirs: list[Path] = []
    for sdir in search_dirs:
        sdir_resolved = sdir.resolve()
        if sdir_resolved in seen_dirs:
            continue
        seen_dirs.append(sdir_resolved)
        if not sdir.is_dir():
            continue
        for f in sorted(sdir.rglob("*")):
            if not f.is_file():
                continue
            ext = f.suffix.lower()
            if ext in (".binetflow", ".netflow") or (ext == ".csv" and "netflow" in f.name.lower()):
                try:
                    rel = f.resolve().relative_to(root).as_posix()
                except ValueError:
                    rel = f.resolve().as_posix()
                sources.append({
                    "id": hashlib.md5(rel.encode("utf-8")).hexdigest()[:10],
                    "name": f.name,
                    "source_type": "LOCAL_FILE",
                    "path": rel,
                    "zip_member": None,
                    "format": "ARGUS_BINETFLOW" if ext in (".binetflow", ".netflow") else "CSV",
                    "size_bytes": f.stat().st_size,
                    "compatible": True,
                })

    # Inspect authorized offline CTU-13 zip archive if present
    ctu_zip = get_ctu13_zip_path()
    if ctu_zip.is_file():
        try:
            with zipfile.ZipFile(ctu_zip, "r") as zf:
                for info in sorted(zf.infolist(), key=lambda i: i.filename):
                    if info.is_dir():
                        continue
                    if info.filename.lower().endswith(".binetflow"):
                        sources.append({
                            "id": hashlib.md5(f"{ctu_zip}::{info.filename}".encode("utf-8")).hexdigest()[:10],
                            "name": Path(info.filename).name,
                            "source_type": "LOCAL_ZIP_ARCHIVE",
                            "path": str(ctu_zip),
                            "zip_member": info.filename,
                            "format": "ARGUS_BINETFLOW",
                            "size_bytes": info.file_size,
                            "compatible": True,
                        })
        except Exception as exc:
            logger.warning("Failed inspecting %s: %s", ctu_zip, exc)

    return sources


class NativeNetFlowPipeline:
    """Offline-only pipeline connecting 14-D Native NetFlow -> 31-D Surrogate -> Host Aggregation -> Correlation/CyberHeal."""

    def __init__(self, model_type: str = "NetFlow_HistGBM") -> None:
        self.model_type = model_type

    @staticmethod
    def validate_schema(df: pd.DataFrame) -> tuple[bool, list[str]]:
        cols = set(df.columns)
        missing = [c for c in REQUIRED_ARGUS_NETFLOW_COLUMNS if c not in cols]
        return (len(missing) == 0, missing)

    @staticmethod
    def load_offline_dataframe(
        source_path: str,
        *,
        zip_member: str | None = None,
        max_rows: int = 12000,
    ) -> tuple[pd.DataFrame | None, dict[str, Any]]:
        """Read bounded rows from an authorized offline file or local zip member."""
        p = Path(source_path)
        if not p.is_file():
            return None, {
                "status": "UNAVAILABLE",
                "reason": f"Offline NetFlow source not found: {source_path}",
            }

        try:
            if p.suffix.lower() == ".zip":
                with zipfile.ZipFile(p, "r") as zf:
                    members = [m for m in zf.namelist() if m.lower().endswith(".binetflow")]
                    chosen = zip_member or (members[0] if members else None)
                    if not chosen or chosen not in zf.namelist():
                        return None, {
                            "status": "UNAVAILABLE",
                            "reason": f"Zip member '{zip_member}' not found in {source_path}",
                        }
                    raw_lines: list[bytes] = []
                    with zf.open(chosen, "r") as fh:
                        for idx, line in enumerate(fh):
                            raw_lines.append(line)
                            if idx >= max_rows:
                                break
                    buf = io.BytesIO(b"".join(raw_lines))
                    df = pd.read_csv(buf, low_memory=False)
                    meta = {
                        "status": "LOADED",
                        "source_path": str(p),
                        "zip_member": chosen,
                        "rows_loaded": int(len(df)),
                    }
                    return df, meta

            df = pd.read_csv(p, nrows=max_rows, low_memory=False)
            return df, {
                "status": "LOADED",
                "source_path": str(p),
                "zip_member": None,
                "rows_loaded": int(len(df)),
            }
        except Exception as exc:
            return None, {
                "status": "UNAVAILABLE",
                "reason": f"Failed reading offline NetFlow source '{source_path}': {exc}",
            }

    def analyze_dataframe(
        self,
        df: pd.DataFrame,
        *,
        source_label: str = "offline_netflow",
        surrogate: NetFlowSurrogateModel | None = None,
        correlate_hosts: bool = True,
        route_to_cyberheal: bool = False,
        target_fpr: float = 0.02,
    ) -> dict[str, Any]:
        """Extract 31 causal features, score flows, aggregate hosts, and optionally correlate."""
        if not SAFE_MODE:
            raise RuntimeError("SAFE_MODE=True is strictly enforced for NativeNetFlowPipeline.")

        valid_schema, missing_cols = self.validate_schema(df)
        if not valid_schema:
            return {
                "status": "SCHEMA_INCOMPATIBLE",
                "reason": f"Missing required 14-D Argus NetFlow columns: {missing_cols}",
                "schema_compatibility": {
                    "schema_family": "UNKNOWN",
                    "required_columns": list(REQUIRED_ARGUS_NETFLOW_COLUMNS),
                    "missing_columns": missing_cols,
                    "world_model_280d_compatible": False,
                },
            }

        work = df.copy().reset_index(drop=True)
        extractor = NetFlowFeatureExtractor()
        X, feat_names = extractor.extract_features(work, update_state=True)

        # Determine chronological evaluation split if fitting an offline surrogate cleanly
        scoring_mode = "PREFITTED_SURROGATE"
        eval_start = 0
        trained_model = surrogate

        if trained_model is None:
            if "Label" in work.columns:
                labels = work["Label"].astype(str).str.contains("Botnet|Attack|Malware|C&C", case=False, na=False).astype(int).to_numpy()
                n = len(work)
                split_train = max(20, int(0.45 * n))
                split_val = max(split_train + 10, int(0.65 * n))
                if len(np.unique(labels[:split_train])) >= 2 and split_val < n:
                    val_mask = labels[split_train:split_val] == 0
                    X_val_benign = X[split_train:split_val][val_mask] if val_mask.any() else None
                    y_val_benign = np.zeros(len(X_val_benign), dtype=int) if X_val_benign is not None else None
                    trained_model = NetFlowSurrogateModel(model_type=self.model_type)
                    trained_model.fit(
                        X[:split_train],
                        labels[:split_train],
                        feature_names=feat_names,
                        X_val=X_val_benign,
                        y_val=y_val_benign,
                        target_fpr=target_fpr,
                    )
                    eval_start = split_val
                    scoring_mode = "CHRONOLOGICAL_TRAIN_VAL_HOLDOUT_SURROGATE"

        if trained_model is not None and len(getattr(trained_model, "feature_names", [])) > 0:
            X_eval = X[eval_start:]
            df_eval = work.iloc[eval_start:].reset_index(drop=True)
            scores = trained_model.predict_scores(X_eval)
            threshold = float(getattr(trained_model, "calibrated_threshold", 0.5))
            model_used = trained_model.model_type
        else:
            # No fitted surrogate and insufficient labeled train slice -> honest rule-based 31-D behavioral fallback
            scoring_mode = "UNSUPERVISED_31D_BEHAVIORAL_SCORING_NO_SURROGATE_CHECKPOINT"
            df_eval = work
            f_idx = {name: i for i, name in enumerate(feat_names)}
            fanout = np.clip(X[:, f_idx["host_fanout_unique_dst"]] / 15.0, 0.0, 1.0)
            dport_div = np.clip(X[:, f_idx["host_fanout_unique_dport"]] / 15.0, 0.0, 1.0)
            unans = np.clip(X[:, f_idx["host_unanswered_ratio"]], 0.0, 1.0)
            rates = np.clip(np.log1p(np.maximum(0.0, X[:, f_idx["host_flow_rate"]])) / 5.0, 0.0, 1.0)
            scores = np.clip(0.35 * fanout + 0.25 * dport_div + 0.20 * unans + 0.20 * rates, 0.0, 1.0)
            threshold = 0.65
            model_used = "Causal31DBehavioralFallback"

        host_findings = HostLevelNetFlowAggregator.aggregate(
            df_eval,
            scores,
            threshold=threshold,
            model_type=model_used,
        )

        # Correlation & optional guarded CyberHeal submission for top flagged hosts
        correlated_cases: list[str] = []
        created_incidents: list[str] = []
        if correlate_hosts:
            from ..threat_intel.engine import correlation_engine
            from ..threat_intel.cyberheal_bridge import cyberheal_bridge

            for hf in [h for h in host_findings if h.flagged][:5]:
                assessment = correlation_engine.correlate_event(
                    target_ip=hf.host_ip,
                    protocol="NETFLOW",
                    sentinel_detected=True,
                    sentinel_rule_id="NETFLOW_SURROGATE_31D",
                    sentinel_signature=f"Native NetFlow Host Anomaly ({model_used})",
                    sentinel_confidence=min(0.95, max(0.55, hf.mean_topk_score)),
                    detector_scores={"NetFlowSurrogate": hf.mean_topk_score},
                    flows_per_sec=hf.flows_per_sec,
                    distinct_dst_ips=hf.unique_dst_ips,
                    unusual_port_detected=hf.unusual_port_detected,
                    metadata={
                        "provenance": "NATIVE_ARGUS_NETFLOW_31D_SURROGATE",
                        "source_label": source_label,
                        "world_model_280d_compatible": False,
                    },
                )
                hf.correlated_case_id = assessment.case_id
                hf.threat_assessment_category = assessment.category.value
                correlated_cases.append(assessment.case_id)

                if route_to_cyberheal and assessment.category.value == "HIGH_CONFIDENCE_THREAT":
                    try:
                        asyncio.get_running_loop()
                        import concurrent.futures as _cf
                        with _cf.ThreadPoolExecutor(max_workers=1) as _pool:
                            st = _pool.submit(asyncio.run, cyberheal_bridge.route_assessment(assessment)).result(timeout=20.0)
                    except RuntimeError:
                        st = asyncio.run(cyberheal_bridge.route_assessment(assessment))
                    if st is not None:
                        hf.cyberheal_incident_id = st.incident_id
                        created_incidents.append(st.incident_id)

        flagged_count = sum(1 for h in host_findings if h.flagged)
        return {
            "status": "COMPLETED_OFFLINE",
            "safe_mode": True,
            "live_capture_active": False,
            "source_label": source_label,
            "scoring_mode": scoring_mode,
            "model_used": model_used,
            "threshold_used": round(float(threshold), 4),
            "flows_total_loaded": int(len(work)),
            "flows_evaluated": int(len(df_eval)),
            "hosts_evaluated": int(len(host_findings)),
            "hosts_flagged": int(flagged_count),
            "correlated_cases": correlated_cases,
            "cyberheal_incidents_created": created_incidents,
            "schema_compatibility": {
                "schema_family": "NATIVE_ARGUS_NETFLOW_14D",
                "extracted_feature_dim": len(feat_names),
                "feature_names": feat_names,
                "world_model_280d_compatible": False,
                "compatibility_note": (
                    "14-D Argus NetFlow flows use the dedicated 31-D NetFlowSurrogate + HostAggregator pipeline "
                    "and remain cleanly separated from the 280-D CIC-IDS2017 World Model (best_model.pt)."
                ),
            },
            "host_findings": [h.to_dict() for h in host_findings[:30]],
            "analyzed_ts": time.time(),
        }

    def analyze_offline_source(
        self,
        source_path: str,
        *,
        zip_member: str | None = None,
        max_rows: int = 8000,
        correlate_hosts: bool = True,
        route_to_cyberheal: bool = False,
    ) -> dict[str, Any]:
        df, load_meta = self.load_offline_dataframe(source_path, zip_member=zip_member, max_rows=max_rows)
        if df is None:
            return {
                "status": load_meta.get("status", "UNAVAILABLE"),
                "reason": load_meta.get("reason", "Offline NetFlow source unavailable"),
                "safe_mode": True,
                "live_capture_active": False,
            }
        res = self.analyze_dataframe(
            df,
            source_label=load_meta.get("zip_member") or load_meta.get("source_path") or source_path,
            correlate_hosts=correlate_hosts,
            route_to_cyberheal=route_to_cyberheal,
        )
        res["load_metadata"] = load_meta
        return res


native_netflow_pipeline = NativeNetFlowPipeline()
