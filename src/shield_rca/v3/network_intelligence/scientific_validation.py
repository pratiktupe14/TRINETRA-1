"""Scientific validation, temporal audit, baseline harness & feature compatibility (Phase 9.5.1).

Strictly causal, zero future leakage, zero fabricated anomalies or attack claims.
"""

from __future__ import annotations

import math
import statistics
from typing import Any

from shield_rca.netflow_surrogate.feature_extractor import NetFlowFeatureExtractor
from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES
from shield_rca.telemetry.feature_schema import CANONICAL_FEATURES
from shield_rca.telemetry.packet_feature_schema import PACKET_FEATURE_NAMES


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson 95% score interval for binomial proportion k/n."""
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def compute_binary_metrics(y_true: list[int], y_pred: list[int]) -> dict[str, Any]:
    assert len(y_true) == len(y_pred)
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    bal = 0.5 * (rec + spec)
    return {
        "denominator": len(y_true),
        "TP": tp,
        "FP": fp,
        "TN": tn,
        "FN": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "specificity": round(spec, 4),
        "fpr": round(fpr, 4),
        "balanced_accuracy": round(bal, 4),
        "recall_ci95": wilson_ci(tp, tp + fn),
        "specificity_ci95": wilson_ci(tn, tn + fp),
    }


def evaluate_baseline_method(
    series: list[float | None],
    *,
    method: str = "mad",
    warmup_min: int = 8,
    threshold: float = 3.5,
    freeze_after: int | None = None,
    cooldown_steps: int = 0,
    alpha: float = 0.3,
) -> dict[str, Any]:
    """Strictly causal baseline evaluator with zero-MAD, warm-up, freeze, cooldown & missing handling."""
    preds: list[int] = []
    abstained = 0
    cooldown_left = 0
    frozen_ref: tuple[float, float] | None = None
    history: list[float] = []

    for idx, val in enumerate(series):
        if val is None or not math.isfinite(float(val)):
            preds.append(0)
            abstained += 1
            continue
        x = float(val)
        if len(history) < warmup_min:
            preds.append(0)
            abstained += 1
            history.append(x)
            continue

        if freeze_after is not None and idx >= freeze_after and frozen_ref is None:
            ref_slice = history[:freeze_after] if len(history) >= freeze_after else history
            m = statistics.mean(ref_slice) if method == "mean" else statistics.median(ref_slice)
            s = (statistics.pstdev(ref_slice) if method == "mean" else 1.4826 * statistics.median([abs(v - m) for v in ref_slice]))
            frozen_ref = (m, max(s, 1.0))

        if method == "mean":
            ref, scale = frozen_ref if frozen_ref else (statistics.mean(history), max(statistics.pstdev(history), 1.0))
            score = abs(x - ref) / scale
        elif method == "mad":
            med = frozen_ref[0] if frozen_ref else statistics.median(history)
            mad = statistics.median([abs(v - med) for v in history]) if not frozen_ref else frozen_ref[1] / 1.4826
            # Robust zero-MAD handling: fall back to max(1.4826*MAD, 0.5*std, 1.0)
            std_fallback = 0.5 * statistics.pstdev(history)
            scale = max(1.4826 * mad, std_fallback, 1.0)
            score = abs(x - med) / scale
        elif method == "median":
            med = statistics.median(history)
            scale = max(abs(med) * 0.25, 1.0)
            score = abs(x - med) / scale
        elif method == "ewma":
            ewma = history[0]
            for v in history[1:]:
                ewma = alpha * v + (1.0 - alpha) * ewma
            scale = max(statistics.pstdev(history), 1.0)
            score = abs(x - ewma) / scale
        elif method == "p95":
            hs = sorted(history)
            p95 = hs[min(len(hs) - 1, max(0, math.ceil(0.95 * len(hs)) - 1))]
            score = (x / max(p95, 1.0)) if x > p95 else 0.0
        else:
            raise ValueError(f"Unknown method: {method}")

        if cooldown_left > 0:
            preds.append(0)
            cooldown_left -= 1
        elif score >= threshold:
            preds.append(1)
            if cooldown_steps > 0:
                cooldown_left = cooldown_steps
        else:
            preds.append(0)

        if freeze_after is None or idx < freeze_after:
            history.append(x)

    return {
        "method": method,
        "predictions": preds,
        "abstained": abstained,
        "abstention_rate": round(abstained / max(1, len(series)), 4),
    }


def generate_benign_change_scenarios() -> list[dict[str, Any]]:
    """10 deterministic synthetic scenarios separating benign changes from attacks."""
    return [
        {"id": "S01", "name": "Stable historical traffic", "series": [100.0 + (i % 3 - 1) for i in range(40)], "labels": [0] * 40, "expected_change": False},
        {"id": "S02", "name": "Gradual traffic growth", "series": [100.0 + i * 2.0 for i in range(40)], "labels": [0] * 40, "expected_change": False},
        {"id": "S03", "name": "Temporary utilization spike", "series": [100.0] * 20 + [260.0, 270.0, 250.0] + [100.0] * 17, "labels": [0] * 20 + [1, 1, 1] + [0] * 17, "expected_change": True},
        {"id": "S04", "name": "Normal daily variation", "series": [100.0 + 18.0 * math.sin(2 * math.pi * i / 12) for i in range(40)], "labels": [0] * 40, "expected_change": False},
        {"id": "S05", "name": "Planned backup activity", "series": [90.0] * 18 + [220.0, 215.0, 210.0, 205.0] + [90.0] * 18, "labels": [0] * 18 + [1, 1, 1, 1] + [0] * 18, "expected_change": True},
        {"id": "S06", "name": "Benign service startup", "series": [50.0] * 15 + [140.0, 95.0, 60.0] + [50.0] * 22, "labels": [0] * 15 + [1, 0, 0] + [0] * 22, "expected_change": True},
        {"id": "S07", "name": "Temporary connection failure increase", "series": [2.0] * 20 + [35.0, 40.0, 30.0] + [2.0] * 17, "labels": [0] * 20 + [1, 1, 1] + [0] * 17, "expected_change": True},
        {"id": "S08", "name": "Collector interruption (zeros)", "series": [100.0] * 15 + [0.0, 0.0, 0.0] + [100.0] * 22, "labels": [0] * 15 + [1, 1, 1] + [0] * 22, "expected_change": True},
        {"id": "S09", "name": "Missing observations (None)", "series": [100.0] * 15 + [None, None, None] + [100.0] * 22, "labels": [0] * 40, "expected_change": False},
        {"id": "S10", "name": "Zero-MAD constant + spike + recovery", "series": [10.0] * 20 + [50.0, 50.0] + [10.0] * 18, "labels": [0] * 20 + [1, 1] + [0] * 18, "expected_change": True},
    ]


def build_feature_compatibility_matrix() -> list[dict[str, str]]:
    """Field-level compatibility audit across 78-D flow, 18-D packet, 280-D state & 31-D CTU-13."""
    rows: list[dict[str, str]] = []
    phase95_direct = {
        "dst_port": ("EXACT", "NetworkFlowRecord.dst_port", "int|None"),
        "src_port": ("EXACT", "NetworkFlowRecord.src_port", "int|None"),
        "protocol": ("SEMANTICALLY_EQUIVALENT", "NetworkFlowRecord.protocol (string label -> int ID required)", "str"),
        "flow_duration_us": ("DERIVABLE_WITH_EVIDENCE", "duration_s * 1e6 when duration_s present", "float|None"),
        "tot_fwd_pkts": ("INCOMPATIBLE", "Only aggregate packets available in LANL; CTU-13 lacks directional split", "int|None"),
        "tot_bwd_pkts": ("MISSING", "Not present in LANL/CTU-13 metadata schema", "missing"),
        "tot_fwd_bytes": ("DERIVABLE_WITH_EVIDENCE", "CTU-13 SrcBytes only; missing in LANL", "int|None"),
        "tot_bwd_bytes": ("DERIVABLE_WITH_EVIDENCE", "CTU-13 TotBytes-SrcBytes; missing in LANL", "int|None"),
    }
    for feat in CANONICAL_FEATURES:
        if feat in phase95_direct:
            cls, src, dtype = phase95_direct[feat]
        else:
            cls, src, dtype = ("MISSING", "Not extractable from flow-level metadata without raw PCAP / CICFlowMeter", "missing")
        rows.append({
            "schema": "CICFlowMeter_78D",
            "feature_name": feat,
            "mapping_status": cls,
            "phase9_5_source": src,
            "dtype": dtype,
            "missingness_policy": "NEVER_ZERO_PAD",
            "conversion_feasible": "YES" if cls in ("EXACT", "SEMANTICALLY_EQUIVALENT", "DERIVABLE_WITH_EVIDENCE") else "NO",
        })
    for feat in PACKET_FEATURE_NAMES:
        rows.append({
            "schema": "Packet_18D",
            "feature_name": feat,
            "mapping_status": "MISSING",
            "phase9_5_source": "Requires raw packet headers (TTL, TCP seq/retrans, per-packet IAT)",
            "dtype": "missing",
            "missingness_policy": "NEVER_ZERO_PAD",
            "conversion_feasible": "NO",
        })
    ctu_map = {
        "log_dur": ("DERIVABLE_WITH_EVIDENCE", "log1p(duration_s)"),
        "log_tot_pkts": ("DERIVABLE_WITH_EVIDENCE", "log1p(packets)"),
        "log_tot_bytes": ("DERIVABLE_WITH_EVIDENCE", "log1p(bytes_total)"),
        "log_src_bytes": ("DERIVABLE_WITH_EVIDENCE", "log1p(bytes_out) — CTU-13 only"),
        "log_dst_bytes": ("DERIVABLE_WITH_EVIDENCE", "log1p(bytes_in) — CTU-13 only"),
        "is_tcp": ("EXACT", "protocol == 'TCP'"),
        "is_udp": ("EXACT", "protocol == 'UDP'"),
        "is_icmp": ("EXACT", "protocol == 'ICMP'"),
    }
    for feat in NetFlowFeatureExtractor.FEATURE_NAMES:
        cls, src = ctu_map.get(feat, ("INCOMPATIBLE", "Requires 14-col Argus chronological stream + stateful LRU"))
        rows.append({
            "schema": "Native_CTU13_31D",
            "feature_name": feat,
            "mapping_status": cls,
            "phase9_5_source": src,
            "dtype": "float32",
            "missingness_policy": "EXPLICIT_MASK",
            "conversion_feasible": "YES" if cls in ("EXACT", "DERIVABLE_WITH_EVIDENCE") else "NO",
        })
    rows.append({
        "schema": "NetworkState_280D",
        "feature_name": f"ALL_{len(STATE_FEATURE_NAMES)}_FEATURES",
        "mapping_status": "INCOMPATIBLE",
        "phase9_5_source": "Requires full 78-D CICFlowMeter temporal matrix X_{t-T+1:t}",
        "dtype": "float32[280]",
        "missingness_policy": "STRICT_BLOCK_INFERENCE",
        "conversion_feasible": "NO",
    })
    return rows


def check_legacy_inference_allowed(schema_name: str) -> dict[str, Any]:
    """Strict gate blocking inference whenever exact feature contract is unsatisfied."""
    return {
        "schema": schema_name,
        "inference_allowed": False,
        "status": "INCOMPATIBLE_FEATURE_SPACE",
        "zero_padding_applied": False,
        "reason": "Phase 9.5 cross-domain metadata does not satisfy the frozen legacy feature contract.",
    }
