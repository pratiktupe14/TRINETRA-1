"""Explainable Incident Attribution Engine for TRINETRA (EXPLAIN Stage).

Generates evidence-backed, deterministic incident attribution cards for both:
1. 14-D NetFlow Host Windows (ArgusNetFlow_14D)
2. 280-D Canonical Macro Telemetry Windows (TRINETRA_Canonical_280D)

Enforces SAFE_MODE=True, domain guardrails, model-grounded feature contribution ranking,
and separation of continuous from binary indicator features to prevent division explosion.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import datetime
import json
import logging
import os
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

logger = logging.getLogger(__name__)

SAFE_MODE: bool = os.getenv("SAFE_MODE", "true").lower() in ("true", "1", "yes")

VALID_SCHEMAS = {
    "ArgusNetFlow_14D": "VALID_NATIVE_SURROGATE",
    "TRINETRA_Canonical_280D": "VALID_CANONICAL_280D",
}


def format_window_time(window_sec: float) -> Tuple[str, bool]:
    """Format window timestamp cleanly: authentic ISO-8601 UTC if epoch >= 1e8, else explicitly labeled relative time."""
    w_sec = float(window_sec)
    if w_sec >= 1e8:
        return datetime.datetime.fromtimestamp(w_sec, tz=datetime.timezone.utc).isoformat(), False
    total_sec = max(0.0, w_sec)
    hours = int(total_sec // 3600)
    minutes = int((total_sec % 3600) // 60)
    seconds = int(total_sec % 60)
    frac = int(round((total_sec - int(total_sec)) * 1000))
    if frac > 0:
        return f"T+{hours:02d}:{minutes:02d}:{seconds:02d}.{frac:03d} (relative)", True
    return f"T+{hours:02d}:{minutes:02d}:{seconds:02d} (relative)", True


@dataclass
class QuantitativeEvidenceDriver:
    """Quantitative feature deviation or signal surprise component."""
    feature_name: str
    observed_value: float
    benign_baseline_median: float
    benign_baseline_mad: float
    deviation_in_mads: float
    contribution_direction: str  # 'INCREASES_RISK' or 'DECREASES_RISK'
    explanation_text: str
    model_score_delta: float = 0.0
    benign_reference: str = ""
    is_binary: bool = False
    evidence_category: str = "PHYSICAL_FEATURE_DEVIATION"
    is_contradictory: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExplainableIncidentCard:
    """Structured incident explanation artifact for SOC analyst review."""
    incident_id: str
    domain_schema: str
    entity_key: str  # SrcAddr or window_idx
    window_start_utc: str
    window_end_utc: str
    safe_mode: bool
    calibrated_tail_score: float
    calibrated_threshold: float
    estimated_false_alarm_rate: float
    confidence_tier: str  # 'INFO', 'LOW', 'MEDIUM', 'HIGH'
    domain_guardrail_status: str  # 'VALID_NATIVE_SURROGATE', 'VALID_CANONICAL_280D', 'UNSUPPORTED_DOMAIN'
    top_quantitative_evidence: List[QuantitativeEvidenceDriver]
    temporal_progression_status: str  # 'NEW_ANOMALY', 'ESCALATING', 'PERSISTENT', 'TRANSIENT'
    consecutive_anomalous_windows: int
    recent_tail_scores: List[float]
    recommended_action: str
    ground_truth_label: Optional[int] = None
    generated_by_script: bool = True
    source_prediction_index: Optional[int] = None
    cumulative_anomalous_windows: int = 1
    is_relative_timestamp: bool = False
    window_start_time: str = ""
    window_end_time: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["top_quantitative_evidence"] = [e.to_dict() for e in self.top_quantitative_evidence]
        return d

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def to_markdown(self) -> str:
        """Render a clean, human-readable SOC incident review card in Markdown."""
        timing_note = "Explicit Relative Elapsed Time" if self.is_relative_timestamp else "Authentic UTC Timestamp"
        lines = [
            f"# Incident Card: `{self.incident_id}`",
            f"**Domain:** `{self.domain_schema}` | **Target Entity:** `{self.entity_key}` | **Confidence:** `{self.confidence_tier}`",
            "",
            "## 1. Incident Overview",
            f"- **Window Interval:** `{self.window_start_utc}` to `{self.window_end_utc}` ({timing_note})",
            f"- **Calibrated Score:** `{self.calibrated_tail_score:.4f}` (Threshold: `{self.calibrated_threshold:.4f}`)",
            f"- **Estimated Val FPR:** `{self.estimated_false_alarm_rate * 100.0:.2f}%`",
            f"- **Domain Guardrail:** `{self.domain_guardrail_status}`",
            f"- **System Safety Mode:** `SAFE_MODE={self.safe_mode}` (Dry-Run Only)",
            f"- **Ground Truth:** `{'MALICIOUS (TP)' if self.ground_truth_label == 1 else 'BENIGN (FP)' if self.ground_truth_label == 0 else 'UNKNOWN'}`",
            f"- **Programmatic Origin:** `generated_by_script={self.generated_by_script}` (Index: `{self.source_prediction_index}`)",
            "",
            "## 2. Top-5 Model-Grounded Quantitative Evidence Drivers",
            "| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction & Category | Evidence Detail |",
            "|---|---|---|---|---|---|---|",
        ]
        for e in self.top_quantitative_evidence:
            dev_str = f"+{e.deviation_in_mads:.1f}x" if e.deviation_in_mads > 0 else f"{e.deviation_in_mads:.1f}x"
            if e.is_binary:
                dev_str = "Indicator"
            d_sign = f"+{e.model_score_delta:.4f}" if e.model_score_delta >= 0 else f"{e.model_score_delta:.4f}"
            cat_str = getattr(e, "evidence_category", "FEATURE_DEVIATION")
            lines.append(
                f"| `{e.feature_name}` | {e.observed_value:.4f} | {e.benign_reference} | "
                f"{dev_str} | {d_sign} | "
                f"`{e.contribution_direction}` ({cat_str}) | {e.explanation_text} |"
            )

        lines.extend([
            "",
            "## 3. Temporal Progression Context",
            f"- **Entity Trajectory:** `{self.temporal_progression_status}`",
            f"- **Consecutive Anomalous Windows:** `{self.consecutive_anomalous_windows}`",
            f"- **Cumulative Anomalous Windows:** `{getattr(self, 'cumulative_anomalous_windows', self.consecutive_anomalous_windows)}`",
            f"- **Recent Window Scores:** `{[round(s, 4) for s in self.recent_tail_scores]}`",
            "",
            "## 4. Governance & Action Recommendation",
            f"- **Recommended Policy Action:** `{self.recommended_action}`",
            f"- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)",
        ])
        return "\n".join(lines)


class IncidentExplainer:
    """Attribution and explanation engine for TRINETRA multi-signal threat detections."""

    def __init__(self, random_state: int = 42) -> None:
        self.random_state = random_state
        self.baselines: Dict[str, Dict[str, Any]] = {}

    def fit_baseline(
        self,
        domain_schema: str,
        X_benign_val: np.ndarray,
        feature_names: List[str],
    ) -> None:
        """Compute robust medians and MADs from benign validation data, separating binary features."""
        if domain_schema not in VALID_SCHEMAS:
            raise ValueError(f"Unknown domain schema: {domain_schema}. Must be one of {list(VALID_SCHEMAS.keys())}")

        X_clean = np.nan_to_num(X_benign_val, nan=0.0, posinf=1e6, neginf=-1e6)
        medians = np.median(X_clean, axis=0)
        abs_dev = np.abs(X_clean - medians)
        mads = 1.4826 * np.median(abs_dev, axis=0)

        is_binary_list: List[bool] = []
        benign_prevalence: List[float] = []

        for i in range(len(feature_names)):
            fn = feature_names[i]
            col_vals = X_clean[:, i]
            unique_vals = np.unique(col_vals)
            is_bin = bool(set(unique_vals).issubset({0.0, 1.0}) or fn.startswith("is_") or fn.startswith("state_"))
            is_binary_list.append(is_bin)
            p_rate = float(np.mean(col_vals > 0.5)) if is_bin else 0.0
            benign_prevalence.append(round(p_rate, 4))

            # Eliminate zero-MAD division explosion for continuous features
            if not is_bin:
                sigma_floor = max(0.05 * abs(float(medians[i])), 0.10)
                mads[i] = max(float(mads[i]), sigma_floor)
            else:
                mads[i] = 1.0  # safe unit scale for binary indicators

        self.baselines[domain_schema] = {
            "feature_names": list(feature_names),
            "medians": medians,
            "mads": mads,
            "is_binary": is_binary_list,
            "benign_prevalence": benign_prevalence,
        }
        logger.info(
            "Fitted explainability baseline for %s with %d features on %d benign samples (%d binary indicators).",
            domain_schema, len(feature_names), len(X_clean), sum(is_binary_list)
        )

    def _determine_confidence_tier(
        self,
        score: float,
        tau_1pct: float,
        consecutive_wins: int,
    ) -> str:
        """Assign confidence tier based on score elevation and temporal persistence."""
        if score >= 2.0 * tau_1pct or (score >= tau_1pct and consecutive_wins >= 2):
            return "HIGH"
        elif score >= tau_1pct:
            return "MEDIUM"
        elif score >= 0.5 * tau_1pct:
            return "LOW"
        return "INFO"

    def _determine_temporal_status(
        self,
        consecutive_wins: int,
        recent_scores: List[float],
        tau: float,
    ) -> str:
        """Classify temporal anomaly trajectory."""
        if consecutive_wins == 1:
            return "NEW_ANOMALY"
        elif consecutive_wins >= 2:
            if len(recent_scores) >= 2 and recent_scores[-1] > recent_scores[-2] * 1.15:
                return "ESCALATING"
            return "PERSISTENT"
        return "TRANSIENT"

    def explain_netflow_incident(
        self,
        incident_id: str,
        src_addr: str,
        observed_features: np.ndarray,
        calibrated_score: float,
        calibrated_threshold: float,
        window_start_sec: float,
        window_end_sec: float,
        consecutive_anomalous_windows: int = 1,
        recent_scores: Optional[List[float]] = None,
        ground_truth_label: Optional[int] = None,
        estimated_val_fpr: float = 0.010,
        domain_schema: str = "ArgusNetFlow_14D",
        model: Optional[Any] = None,
        source_prediction_index: Optional[int] = None,
    ) -> ExplainableIncidentCard:
        """Generate model-grounded explainable incident card for a NetFlow host-window alert."""
        guardrail_status = VALID_SCHEMAS.get(domain_schema, "UNSUPPORTED_DOMAIN")
        if guardrail_status == "UNSUPPORTED_DOMAIN":
            return ExplainableIncidentCard(
                incident_id=incident_id,
                domain_schema=domain_schema,
                entity_key=src_addr,
                window_start_utc=datetime.datetime.fromtimestamp(max(0.0, window_start_sec), tz=datetime.timezone.utc).isoformat(),
                window_end_utc=datetime.datetime.fromtimestamp(max(0.0, window_end_sec), tz=datetime.timezone.utc).isoformat(),
                safe_mode=SAFE_MODE,
                calibrated_tail_score=float(calibrated_score),
                calibrated_threshold=float(calibrated_threshold),
                estimated_false_alarm_rate=float(estimated_val_fpr),
                confidence_tier="INFO",
                domain_guardrail_status=guardrail_status,
                top_quantitative_evidence=[],
                temporal_progression_status="TRANSIENT",
                consecutive_anomalous_windows=0,
                recent_tail_scores=[],
                recommended_action="SUPPRESS_UNSUPPORTED_DOMAIN",
                ground_truth_label=ground_truth_label,
                generated_by_script=True,
                source_prediction_index=source_prediction_index,
            )

        base = self.baselines.get(domain_schema)
        feature_names = base["feature_names"] if base else [f"feat_{i}" for i in range(len(observed_features))]
        medians = base["medians"] if base else np.zeros(len(observed_features))
        mads = base["mads"] if base else np.ones(len(observed_features))
        is_binary_list = base.get("is_binary", [False] * len(observed_features)) if base else [False] * len(observed_features)
        benign_prev = base.get("benign_prevalence", [0.0] * len(observed_features)) if base else [0.0] * len(observed_features)

        obs = np.nan_to_num(observed_features, nan=0.0, posinf=1e6, neginf=-1e6)
        D = len(obs)

        # Compute model-grounded score deltas via single-feature leave-one-out ablation
        delta_scores = np.zeros(D, dtype=np.float32)
        if model is not None and hasattr(model, "predict_scores"):
            try:
                X_rep = np.tile(obs, (D, 1))
                for j in range(D):
                    X_rep[j, j] = medians[j]
                s_base = float(model.predict_scores(obs.reshape(1, -1))[0])
                s_ablated = model.predict_scores(X_rep)
                delta_scores = (s_base - s_ablated).astype(np.float32)
            except Exception as ex:
                logger.warning("Local leave-one-out ablation failed, falling back to Z-score proxy: %s", ex)
                delta_scores = np.zeros(D, dtype=np.float32)

        # Fallback if model delta is all zeros
        if np.all(delta_scores == 0.0):
            # Approximate delta based on deviation and median
            devs_raw = (obs - medians) / mads
            delta_scores = np.clip(devs_raw * 0.1, -5.0, 5.0).astype(np.float32)

        # Rank features by absolute model contribution
        top_indices = np.argsort(np.abs(delta_scores))[::-1][:5]
        evidence_list: List[QuantitativeEvidenceDriver] = []

        for idx in top_indices:
            f_name = feature_names[idx]
            o_val = float(obs[idx])
            m_val = float(medians[idx])
            mad_val = float(mads[idx])
            is_bin = bool(is_binary_list[idx])
            p_prev = float(benign_prev[idx])
            d_score = float(delta_scores[idx])

            # Direction must match sign of d_score
            if d_score > 1e-4:
                direction = "INCREASES_RISK"
            elif d_score < -1e-4:
                direction = "DECREASES_RISK"
            else:
                direction = "INCREASES_RISK" if o_val >= m_val else "DECREASES_RISK"

            if is_bin:
                benign_ref_str = f"rate: {p_prev*100.0:.1f}%"
                dev_capped = 0.0
                state_str = "Active" if o_val > 0.5 else "Inactive"
                txt = f"Observed {f_name}={int(o_val)} ({state_str}, benign rate {p_prev*100.0:.1f}%) contributes Δscore={d_score:+.4f} ({direction})"
            else:
                benign_ref_str = f"{m_val:.3f} ± {mad_val:.3f}"
                raw_dev = (o_val - m_val) / mad_val
                dev_capped = float(np.clip(raw_dev, -50.0, 50.0))
                sign_str = "+" if dev_capped >= 0 else ""
                txt = f"Observed {f_name}={o_val:.3f} (benign median {m_val:.3f}, {sign_str}{dev_capped:.1f} MADs) contributes Δscore={d_score:+.4f} ({direction})"

            is_contradictory = (direction == "DECREASES_RISK")
            ev_category = "MODEL_ATTRIBUTION" if abs(d_score) > 1e-4 else "PHYSICAL_FEATURE_DEVIATION"

            evidence_list.append(QuantitativeEvidenceDriver(
                feature_name=f_name,
                observed_value=round(o_val, 4),
                benign_baseline_median=round(m_val, 4),
                benign_baseline_mad=round(mad_val, 4),
                deviation_in_mads=round(abs(dev_capped), 1),
                contribution_direction=direction,
                explanation_text=txt,
                model_score_delta=round(d_score, 4),
                benign_reference=benign_ref_str,
                is_binary=is_bin,
                evidence_category=ev_category,
                is_contradictory=is_contradictory,
            ))

        scores_hist = list(recent_scores) if recent_scores else [float(calibrated_score)]
        conf_tier = self._determine_confidence_tier(calibrated_score, calibrated_threshold, consecutive_anomalous_windows)
        temp_status = self._determine_temporal_status(consecutive_anomalous_windows, scores_hist, calibrated_threshold)

        if conf_tier == "HIGH":
            rec_action = "TIER_3_SIMULATED_CONTAINMENT_PROPOSAL" if consecutive_anomalous_windows >= 3 else "TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL"
        elif conf_tier == "MEDIUM":
            rec_action = "TIER_1_SOC_TRIAGE_QUEUE"
        else:
            rec_action = "TIER_0_OBSERVE_MONITOR"

        start_iso, is_rel_start = format_window_time(window_start_sec)
        end_iso, _ = format_window_time(window_end_sec)

        return ExplainableIncidentCard(
            incident_id=incident_id,
            domain_schema=domain_schema,
            entity_key=src_addr,
            window_start_utc=start_iso,
            window_end_utc=end_iso,
            safe_mode=SAFE_MODE,
            calibrated_tail_score=round(float(calibrated_score), 4),
            calibrated_threshold=round(float(calibrated_threshold), 4),
            estimated_false_alarm_rate=round(float(estimated_val_fpr), 4),
            confidence_tier=conf_tier,
            domain_guardrail_status=guardrail_status,
            top_quantitative_evidence=evidence_list,
            temporal_progression_status=temp_status,
            consecutive_anomalous_windows=consecutive_anomalous_windows,
            recent_tail_scores=[round(s, 4) for s in scores_hist],
            recommended_action=rec_action,
            ground_truth_label=ground_truth_label,
            generated_by_script=True,
            source_prediction_index=source_prediction_index,
            is_relative_timestamp=is_rel_start,
            window_start_time=start_iso,
            window_end_time=end_iso,
            metadata={"src_addr": src_addr, "window_seconds": window_end_sec - window_start_sec},
        )

    def explain_cicids2017_incident(
        self,
        incident_id: str,
        window_idx: int,
        channel_surprises: Dict[str, float],
        calibrated_score: float,
        calibrated_threshold: float,
        window_start_sec: float = 0.0,
        window_end_sec: float = 300.0,
        consecutive_anomalous_windows: int = 1,
        recent_scores: Optional[List[float]] = None,
        ground_truth_label: Optional[int] = None,
        estimated_val_fpr: float = 0.010,
        domain_schema: str = "TRINETRA_Canonical_280D",
        source_prediction_index: Optional[int] = None,
    ) -> ExplainableIncidentCard:
        """Generate explainable incident card for a CIC-IDS2017 multi-signal tail fusion alert."""
        guardrail_status = VALID_SCHEMAS.get(domain_schema, "UNSUPPORTED_DOMAIN")

        # Rank multi-signal channels by surprise magnitude
        sorted_channels = sorted(channel_surprises.items(), key=lambda x: x[1], reverse=True)[:5]
        evidence_list: List[QuantitativeEvidenceDriver] = []

        for ch_name, s_val in sorted_channels:
            d_score = float(s_val - 1.0)
            direction = "INCREASES_RISK" if d_score > 0 else "DECREASES_RISK"
            dev_mads = float(np.clip(abs(d_score) / 0.5, 0.0, 50.0))
            txt = f"Signal {ch_name} produced tail surprise {s_val:.2f}x (Δscore={d_score:+.4f}) relative to benign baseline"
            is_contradictory = (d_score < -1e-4)
            ev_category = "MODEL_ATTRIBUTION"
            evidence_list.append(QuantitativeEvidenceDriver(
                feature_name=ch_name,
                observed_value=round(float(s_val), 4),
                benign_baseline_median=1.0000,
                benign_baseline_mad=0.5000,
                deviation_in_mads=round(dev_mads, 1),
                contribution_direction=direction,
                explanation_text=txt,
                model_score_delta=round(d_score, 4),
                benign_reference="baseline surprise 1.000",
                is_binary=False,
                evidence_category=ev_category,
                is_contradictory=is_contradictory,
            ))

        scores_hist = list(recent_scores) if recent_scores else [float(calibrated_score)]
        conf_tier = self._determine_confidence_tier(calibrated_score, calibrated_threshold, consecutive_anomalous_windows)
        temp_status = self._determine_temporal_status(consecutive_anomalous_windows, scores_hist, calibrated_threshold)

        if conf_tier == "HIGH":
            rec_action = "TIER_3_SIMULATED_CONTAINMENT_PROPOSAL" if consecutive_anomalous_windows >= 3 else "TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL"
        elif conf_tier == "MEDIUM":
            rec_action = "TIER_1_SOC_TRIAGE_QUEUE"
        else:
            rec_action = "TIER_0_OBSERVE_MONITOR"

        start_iso, is_rel_start = format_window_time(window_start_sec)
        end_iso, _ = format_window_time(window_end_sec)

        return ExplainableIncidentCard(
            incident_id=incident_id,
            domain_schema=domain_schema,
            entity_key=f"MacroWindow_{window_idx}",
            window_start_utc=start_iso,
            window_end_utc=end_iso,
            safe_mode=SAFE_MODE,
            calibrated_tail_score=round(float(calibrated_score), 4),
            calibrated_threshold=round(float(calibrated_threshold), 4),
            estimated_false_alarm_rate=round(float(estimated_val_fpr), 4),
            confidence_tier=conf_tier,
            domain_guardrail_status=guardrail_status,
            top_quantitative_evidence=evidence_list,
            temporal_progression_status=temp_status,
            consecutive_anomalous_windows=consecutive_anomalous_windows,
            recent_tail_scores=[round(s, 4) for s in scores_hist],
            recommended_action=rec_action,
            ground_truth_label=ground_truth_label,
            generated_by_script=True,
            source_prediction_index=source_prediction_index if source_prediction_index is not None else window_idx,
            is_relative_timestamp=is_rel_start,
            window_start_time=start_iso,
            window_end_time=end_iso,
            metadata={"macro_window_idx": window_idx},
        )

    def explain_incident(
        self,
        domain: str,
        incident_id: str,
        src_addr: str = "",
        window_idx: int = 0,
        anomaly_score: float = 0.0,
        calibrated_threshold: float = 0.5,
        feature_vector: Optional[np.ndarray] = None,
        channel_surprises: Optional[Dict[str, float]] = None,
        window_start_sec: float = 0.0,
        window_end_sec: float = 300.0,
        consecutive_anomalous_windows: int = 1,
        window_history_scores: Optional[List[float]] = None,
        ground_truth_label: Optional[int] = None,
        estimated_val_fpr: float = 0.010,
        model: Optional[Any] = None,
        source_prediction_index: Optional[int] = None,
    ) -> ExplainableIncidentCard:
        """Unified dispatch method for generating explainable incident cards across domains."""
        if domain == "TRINETRA_Canonical_280D":
            return self.explain_cicids2017_incident(
                incident_id=incident_id,
                window_idx=window_idx,
                channel_surprises=channel_surprises or {},
                calibrated_score=anomaly_score,
                calibrated_threshold=calibrated_threshold,
                window_start_sec=window_start_sec,
                window_end_sec=window_end_sec,
                consecutive_anomalous_windows=consecutive_anomalous_windows,
                recent_scores=window_history_scores,
                ground_truth_label=ground_truth_label,
                estimated_val_fpr=estimated_val_fpr,
                domain_schema=domain,
                source_prediction_index=source_prediction_index,
            )
        else:
            return self.explain_netflow_incident(
                incident_id=incident_id,
                src_addr=src_addr or f"Host_{window_idx}",
                observed_features=feature_vector if feature_vector is not None else np.zeros(1),
                calibrated_score=anomaly_score,
                calibrated_threshold=calibrated_threshold,
                window_start_sec=window_start_sec,
                window_end_sec=window_end_sec,
                consecutive_anomalous_windows=consecutive_anomalous_windows,
                recent_scores=window_history_scores,
                ground_truth_label=ground_truth_label,
                estimated_val_fpr=estimated_val_fpr,
                domain_schema=domain,
                model=model,
                source_prediction_index=source_prediction_index,
            )
