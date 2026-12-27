"""TRINETRA Phase 6.5 Research Model Registry & Artifact Integrity Verifier.

Inventories Production, Candidate C, Candidate D1-D4, Candidate E1-E3 (including E2 ep1
& completed), Candidate F1-F3, and train-only Statistical Baselines with strict
checkpoint SHA-256 verification, schema/domain/scaler compatibility enforcement,
and immutable governance guarantees (all experimental models UNPROMOTED).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ModelCompatibilityError(ValueError):
    """Raised when requested model, feature dimension, scaler, or domain are incompatible."""


class ArtifactIntegrityError(RuntimeError):
    """Raised when a model artifact or scaler is missing or fails SHA-256 verification."""


@dataclass(frozen=True)
class ResearchModelEntry:
    model_id: str
    display_name: str
    family: str  # Production | Candidate_C | Candidate_D | Candidate_E | Candidate_F | Statistical_Baseline
    architecture: str
    checkpoint_path: str
    scaler_path: str | None
    checkpoint_sha256: str | None
    scaler_sha256: str | None
    artifact_present: bool
    feature_dim: int
    domain: str
    temporal_cadence: str
    supported_horizons_sec: list[int]
    training_status: str
    evaluation_protocol: str
    known_limitations: list[str]
    promotion_status: str  # ACTIVE_PRODUCTION | UNPROMOTED_RESEARCH
    preprocessing_requirements: str
    calibration_requirements: str
    lineage_notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_file_sha256(path: Path | None) -> str | None:
    if path is None or not path.exists() or not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


class ResearchModelRegistry:
    """Trusted local inventory and compatibility gatekeeper for all TRINETRA models."""

    DOMAIN_COMPATIBILITY: dict[str, set[str]] = {
        "production": {"cic17", "cse18", "pcap_280d", "synthetic", "production"},
        "cic17": {"cic17", "pcap_280d"},
        "cse18": {"cse18", "pcap_280d"},
        "joint_domain_a": {"cic17", "cse18", "pcap_280d", "joint_domain_a"},
        "ctu13": {"ctu13", "netflow_65d"},
        "multi_domain": {"cic17", "cse18", "ctu13", "pcap_280d", "netflow_65d", "joint_domain_a"},
    }

    def __init__(self, repo_root: Path | str = ".") -> None:
        self.repo_root = Path(repo_root).resolve()
        self._entries: dict[str, ResearchModelEntry] = {}
        self._trusted_hashes: dict[str, str] = {}
        self.refresh()

    def _p(self, rel: str) -> Path:
        return (self.repo_root / rel).resolve()

    def refresh(self) -> None:
        self._entries.clear()
        self._trusted_hashes.clear()

        specs: list[dict[str, Any]] = [
            {
                "model_id": "prod_world_model",
                "display_name": "Production World Model (Residual MLP)",
                "family": "Production",
                "architecture": "ResidualMLP_4x256_S280",
                "ckpt": "artifacts/world_model/best_model.pt",
                "scaler": "artifacts/world_model/state_scaler.joblib",
                "dim": 280,
                "domain": "production",
                "cadence": "packet_window_T20",
                "horizons": [1, 3, 5],
                "status": "ACTIVE_FROZEN",
                "protocol": "Phase 1/2.4 Operational Reference",
                "limitations": [
                    "Trained on synthetic/initial baseline flows; serves solely as production reference.",
                    "Does not output calibrated multi-horizon wall-clock attack probabilities.",
                ],
                "promo": "ACTIVE_PRODUCTION",
                "prep": "StandardScaler(280-D) from state_scaler.joblib",
                "cal": "Heuristic bounded risk drift estimation",
            },
            {
                "model_id": "cand_c_temporal_residual",
                "display_name": "Candidate C (TemporalContextResidualModel)",
                "family": "Candidate_C",
                "architecture": "TemporalContextResidualModel_T8_S280",
                "ckpt": "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt",
                "scaler": "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib",
                "dim": 280,
                "domain": "cic17",
                "cadence": "flow_window_index_T8",
                "horizons": [],
                "status": "SHADOW_ONLY_FROZEN",
                "protocol": "Phase 2.3/4.1 Protocol A-C",
                "limitations": [
                    "Failed mandatory promotion detection precision/ROC-AUC gates; remains UNPROMOTED.",
                    "Lower forecasting Z-MAE (0.2354 vs 0.2937 prod) does not yield reliable attack discrimination.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Candidate C StandardScaler(280-D)",
                "cal": "Uncalibrated forecast residual",
            },
            {
                "model_id": "D1_cicids2017",
                "display_name": "Candidate D1 (MultiScaleGroupGatedTCN CIC-17)",
                "family": "Candidate_D",
                "architecture": "MultiScaleGroupGatedTCN_280D",
                "ckpt": "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D1_cicids2017/preprocessor_v2.json",
                "dim": 280,
                "domain": "cic17",
                "cadence": "flow_window_index_T8",
                "horizons": [],
                "status": "COMPLETED_EARLY_STOPPED",
                "protocol": "Phase 6.2 Protocol A",
                "limitations": [
                    "CIC-IDS2017 lacks synchronized wall-clock onset labels; hazard prediction inactive.",
                    "Low forecast residual separability for raw attack classification.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + train-only StandardScaler + 280-D missingness mask",
                "cal": "Split conformal interval on forecasting residuals",
            },
            {
                "model_id": "D2_cse_cicids2018",
                "display_name": "Candidate D2 (MultiScaleGroupGatedTCN CSE-18)",
                "family": "Candidate_D",
                "architecture": "MultiScaleGroupGatedTCN_280D",
                "ckpt": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "cse18",
                "cadence": "30s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_EARLY_STOPPED_EP28",
                "protocol": "Phase 6.2 Chronological Day Split",
                "limitations": [
                    "Underperforms persistence on CSE-18 MAE due to noisy day-to-day volume shifts.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + CSE-18 train-only StandardScaler + masks",
                "cal": "Adaptive Conformal Inference (ACI)",
            },
            {
                "model_id": "D3_joint_domain_a",
                "display_name": "Candidate D3 (Joint Domain A TCN)",
                "family": "Candidate_D",
                "architecture": "MultiScaleGroupGatedTCN_280D",
                "ckpt": "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/preprocessor_v2.json",
                "dim": 280,
                "domain": "joint_domain_a",
                "cadence": "mixed_cic17_index_and_cse18_30s",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED",
                "protocol": "Phase 6.2 Joint Domain A",
                "limitations": [
                    "Mixed cadence across CIC-17 and CSE-18; ~0.65 hazard AUC without domain-specific heads.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + joint train-only scaler + provenance",
                "cal": "Raw logits",
            },
            {
                "model_id": "D4_ctu13_domain_b",
                "display_name": "Candidate D4 (Native CTU-13 65-D TCN)",
                "family": "Candidate_D",
                "architecture": "MultiScaleGroupGatedTCN_65D",
                "ckpt": "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/preprocessor_v2.json",
                "dim": 65,
                "domain": "ctu13",
                "cadence": "300s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_EARLY_STOPPED_EP15",
                "protocol": "Phase 6.2 CTU-13 Native NetFlow",
                "limitations": [
                    "Exposed to CTU-13 Scenario 8 (Murlo) during Phase 6.2 training.",
                    "Sub-chance hazard ROC-AUC on Scenario 8 prior to EventAware retraining.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Native 65-D CTU-13 NetFlow normalization (never 280-D CICFlowMeter)",
                "cal": "Uncalibrated",
            },
            {
                "model_id": "E1_cic17_fusion",
                "display_name": "Candidate E1 (Forecast+Hazard Fusion CIC-17)",
                "family": "Candidate_E",
                "architecture": "ForecastHazardFusionTCN_280D_382k",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E1_cic17_fusion/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D1_cicids2017/preprocessor_v2.json",
                "dim": 280,
                "domain": "cic17",
                "cadence": "flow_window_index_T8",
                "horizons": [],
                "status": "COMPLETED_EARLY_STOPPED_EP12",
                "protocol": "Phase 6.3 CIC-17 Protocol A",
                "limitations": [
                    "val_hazard == 0.0 for all epochs: hazard head received zero supervised onset gradients.",
                    "Zero-shot CSE-18 hazard outputs act strictly as anomaly-coupled proxy scores (raw ECE=0.852).",
                    "CIC-17 Protocol C unseen_anc_dev overlaps Protocol A tr_anc (33,546 indices).",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + Domain A 280-D + causal trajectory deltas",
                "cal": "Current-attack sigmoid; hazard disabled on CIC-17",
            },
            {
                "model_id": "E2_domain_aware_joint_ep1",
                "display_name": "Candidate E2 Epoch-1 Baseline (Domain-Aware Joint)",
                "family": "Candidate_E",
                "architecture": "DomainAwarePredictiveWorldModel_280D_384k",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E2_domain_aware_joint_ep1_baseline/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/preprocessor_v2.json",
                "dim": 280,
                "domain": "joint_domain_a",
                "cadence": "domain_conditioned_30s_or_index",
                "horizons": [30, 60, 120, 300],
                "status": "PRESERVED_EPOCH1_BASELINE",
                "protocol": "Phase 6.3/6.4 Domain-Isolated Heads",
                "limitations": [
                    "Higher cse18_val_es ROC-AUC (0.6618 curr / 0.5682 H300) and unseen CSE-18 H300 (0.6973) than ep-3.",
                    "Pre-onset AUC remains < 0.75 promotion threshold.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Domain-isolated projection heads + symlog 280-D",
                "cal": "Platt/Temperature calibrated",
                "lineage_notes": "Preserved prior to Phase 6.4 E2 continuation.",
            },
            {
                "model_id": "E2_domain_aware_joint_completed",
                "display_name": "Candidate E2 Completed (Ep 3 Best / Ep 8 Early-Stopped)",
                "family": "Candidate_E",
                "architecture": "DomainAwarePredictiveWorldModel_280D_384k",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E2_domain_aware_joint/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/preprocessor_v2.json",
                "dim": 280,
                "domain": "joint_domain_a",
                "cadence": "domain_conditioned_30s_or_index",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_EARLY_STOPPED_EP8",
                "protocol": "Phase 6.4 Domain-Isolated Joint",
                "limitations": [
                    "Joint val_loss dominated by CIC-17 val_huber (93.7% samples); cse18 val_hazard drifted 0.0385->0.0576.",
                    "Lower cse18_val_es current AUC (0.4044) than E2 ep-1 (0.6618); preserved alongside ep-1.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Domain-isolated projection heads + symlog 280-D",
                "cal": "Platt/Temperature calibrated",
            },
            {
                "model_id": "E3_wbce_cse18",
                "display_name": "Candidate E3 WBCE (Event-Aware CSE-18)",
                "family": "Candidate_E",
                "architecture": "EventAwareHazardTCN_280D",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E3_wbce_cse18/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "cse18",
                "cadence": "30s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED",
                "protocol": "Phase 6.3 Monotonic Hazard WBCE",
                "limitations": [
                    "Weak known-day ranking on cse18_known_test (H300 ROC-AUC=0.4120) under cross-day shift.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog 280-D + monotonic cumulative hazard logits",
                "cal": "Platt scaling cuts unseen ECE 0.0370 -> 0.0088",
            },
            {
                "model_id": "E3_focal_cse18",
                "display_name": "Candidate E3 Focal (Event-Aware CSE-18)",
                "family": "Candidate_E",
                "architecture": "EventAwareHazardTCN_280D",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E3_focal_cse18/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "cse18",
                "cadence": "30s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED",
                "protocol": "Phase 6.3 Monotonic Hazard Focal",
                "limitations": [
                    "Cross-day shift causes conservative calibration drift without post-hoc Platt scaling.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog 280-D",
                "cal": "Platt/Temperature scaling",
            },
            {
                "model_id": "E3_wbce_ctu13",
                "display_name": "Candidate E3 WBCE (Native 65-D CTU-13, Murlo Held Out)",
                "family": "Candidate_E",
                "architecture": "EventAwareHazardTCN_65D",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E3_wbce_ctu13/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/preprocessor_v2.json",
                "dim": 65,
                "domain": "ctu13",
                "cadence": "300s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED",
                "protocol": "Phase 6.3 Native 65-D (Scenario 8 Excluded)",
                "limitations": [
                    "Unseen Murlo hazard AUC 0.5292 standalone; requires Candidate F fusion + Platt calibration.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Native 65-D CTU-13 NetFlow schema ONLY",
                "cal": "Platt calibration cuts known ECE 0.2163 -> 0.1060",
                "lineage_notes": "CTU-13 Scenario 8 (Murlo) cleanly excluded from E3 training.",
            },
            {
                "model_id": "E3_focal_ctu13",
                "display_name": "Candidate E3 Focal (Native 65-D CTU-13, Murlo Held Out)",
                "family": "Candidate_E",
                "architecture": "EventAwareHazardTCN_65D",
                "ckpt": "artifacts/world_model/candidates/candidate_e/E3_focal_ctu13/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/preprocessor_v2.json",
                "dim": 65,
                "domain": "ctu13",
                "cadence": "300s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED",
                "protocol": "Phase 6.3 Native 65-D (Scenario 8 Excluded)",
                "limitations": [
                    "Pre-onset precision limited by extreme botnet class imbalance across unseen scenarios.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Native 65-D CTU-13 NetFlow schema ONLY",
                "cal": "Platt calibration",
            },
            {
                "model_id": "F1_Weighted",
                "display_name": "Candidate F1 (Calibrated Weighted Fusion)",
                "family": "Candidate_F",
                "architecture": "DomainWeightedBrierBlend_Platt",
                "ckpt": "artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl",
                "scaler": None,
                "dim": 16,
                "domain": "multi_domain",
                "cadence": "fusion_meta_layer",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_CALIBRATED",
                "protocol": "Phase 6.4 Calib-Only Fusion",
                "limitations": [
                    "Inherits upstream expert rank ordering when primary hazard expert underperforms (CSE-18 known).",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "16-D Causal Fusion Vector (no realized future residuals)",
                "cal": "DomainSpecific Platt Calibration",
            },
            {
                "model_id": "F2_LogReg",
                "display_name": "Candidate F2 (Regularized LogReg Risk Stacker)",
                "family": "Candidate_F",
                "architecture": "L2_LogisticRegression_Stacker",
                "ckpt": "artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl",
                "scaler": None,
                "dim": 16,
                "domain": "multi_domain",
                "cadence": "fusion_meta_layer",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_CALIBRATED",
                "protocol": "Phase 6.4 Calib-Only Stacking",
                "limitations": [
                    "Linear decision boundary struggles under cross-domain feature scale shifts.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "16-D Causal Fusion Vector",
                "cal": "DomainSpecific Platt Calibration",
            },
            {
                "model_id": "F2_GBDT",
                "display_name": "Candidate F2 (HistGBDT Risk Stacker)",
                "family": "Candidate_F",
                "architecture": "HistGradientBoosting_MetaStacker",
                "ckpt": "artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl",
                "scaler": None,
                "dim": 16,
                "domain": "multi_domain",
                "cadence": "fusion_meta_layer",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_CALIBRATED",
                "protocol": "Phase 6.4 Calib-Only Stacking",
                "limitations": [
                    "0.8994 current ROC-AUC / 0.0166 ECE on CIC-17; cross-day CSE-18 pre-onset AUC 0.5760 (< 0.75).",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "16-D Causal Fusion Vector",
                "cal": "DomainSpecific Platt Calibration",
            },
            {
                "model_id": "F3_MoE",
                "display_name": "Candidate F3 (Uncertainty-Aware Mixture of Experts)",
                "family": "Candidate_F",
                "architecture": "UncertaintyMissingnessDomainMoE_Abstention",
                "ckpt": "artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl",
                "scaler": None,
                "dim": 16,
                "domain": "multi_domain",
                "cadence": "fusion_meta_layer",
                "horizons": [30, 60, 120, 300],
                "status": "COMPLETED_CALIBRATED",
                "protocol": "Phase 6.4 Uncertainty-Aware MoE",
                "limitations": [
                    "0.6375 Murlo 300s hazard AUC (vs 0.5292 standalone E3), but remains below 0.75 target.",
                    "Requires valid-expert-only disagreement masking to avoid over-abstaining when hazard head is disabled.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "16-D Causal Fusion Vector + Missingness + Uncertainty",
                "cal": "DomainSpecific Platt + Causal ACI session resets",
            },
            {
                "model_id": "Stat_HistGBDT_Baselines",
                "display_name": "Statistical HistGBDT Baselines (CIC-17 / CSE-18 / CTU-13)",
                "family": "Statistical_Baseline",
                "architecture": "HistGradientBoostingClassifier_Tabular",
                "ckpt": "D:/TRINETRA/phase6_4_cache/fusion_cache.npz",
                "scaler": None,
                "dim": 560,
                "domain": "multi_domain",
                "cadence": "tabular_z_and_delta",
                "horizons": [],
                "status": "TRAIN_ONLY_REFERENCE",
                "protocol": "Phase 6.4 Train-Only Reference Baseline",
                "limitations": [
                    "High uncalibrated ECE on CTU-13 known (0.4935) and weak CSE-18 pre-onset hazard ranking (0.3421).",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Concatenated [z_t, z_t - z_{t-1}]",
                "cal": "Raw classifier scores unless fused in Candidate F",
            },
            {
                "model_id": "G1_calibrated_baseline",
                "display_name": "Candidate G1 (Domain-Calibrated Baseline Bundle)",
                "family": "Candidate_G",
                "architecture": "DomainCalibratedBackbone_G1",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G1_calibrated_baseline/g1_calibration_bundle.pkl",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "joint_domain_a",
                "cadence": "calib_only_domain_scaling",
                "horizons": [30, 60, 120, 300],
                "status": "RESEARCH_ONLY",
                "protocol": "Phase 6.8.2 Calib-Only Post-Hoc Calibration (D2 Fixed)",
                "limitations": [
                    "Fixes Phase 6.6.3 D3-vs-D2 CSE-18 scaler mismatch (0.4606 -> 0.5379 known, 0.6175 unseen); RESEARCH_ONLY / SHADOW_ONLY.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Per-domain symlog ResearchFeaturePreprocessorV2",
                "cal": "Calib-only Temperature, Platt & Isotonic + FPR-constrained thresholds",
            },
            {
                "model_id": "G2_cic17",
                "display_name": "Candidate G2 (CIC-IDS2017 Domain-Aware Temporal)",
                "family": "Candidate_G",
                "architecture": "DomainAwareTemporalG2_T8_S280",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G2_cic17/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D1_cicids2017/preprocessor_v2.json",
                "dim": 280,
                "domain": "cic17",
                "cadence": "flow_window_index_T8",
                "horizons": [],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 Single-Domain CIC-17 Strict Protocol A",
                "limitations": [
                    "0.7549 current threat ROC-AUC (strict zero-overlap test_dev); -5.26% vs persistence on k=1 forecast; wall-clock hazard N/A.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + D1 train-only StandardScaler (280-D)",
                "cal": "Calib-only Platt / Temperature / Isotonic",
            },
            {
                "model_id": "G2_cse18",
                "display_name": "Candidate G2 (CSE-CIC-IDS2018 Domain-Aware Temporal)",
                "family": "Candidate_G",
                "architecture": "DomainAwareTemporalG2_T8_S280",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G2_cse18/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "cse18",
                "cadence": "30s_bins",
                "horizons": [],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 Single-Domain CSE-18 Day-Isolated",
                "limitations": [
                    "Small single-domain training sample (2,835 rows) yields 0.5556 known / 0.5193 unseen ROC-AUC.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + D2 CSE-18 train-only StandardScaler (280-D)",
                "cal": "Calib-only Platt calibration",
            },
            {
                "model_id": "G2_joint_domain_a",
                "display_name": "Candidate G2 (Joint Domain A Balanced Temporal)",
                "family": "Candidate_G",
                "architecture": "DomainAwareTemporalG2_JointA_T8_S280",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G2_joint_domain_a/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "joint_domain_a",
                "cadence": "domain_separated_1to1_T8",
                "horizons": [],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 Balanced 1:1 Joint Domain A",
                "limitations": [
                    "Improves CIC-17 (0.7860) and CSE-18 known (0.6463) / unseen (0.5973) over single-domain G2_cse18, yet trails persistence on k=1 MAE.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Separated D1 (CIC-17) & D2 (CSE-18) symlog z-scalers + affine domain adapters",
                "cal": "Domain-specific Platt & FPR<=10% threshold calibration",
            },
            {
                "model_id": "G2_ctu13",
                "display_name": "Candidate G2 (CTU-13 65-D Domain B Temporal)",
                "family": "Candidate_G",
                "architecture": "DomainAwareTemporalG2_T8_S65",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G2_ctu13/checkpoint_best.pt",
                "scaler": "D:/TRINETRA/phase6_3_prepared/d4_ctu13/preprocessor_v2.json",
                "dim": 65,
                "domain": "ctu13",
                "cadence": "30s_bins",
                "horizons": [],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 Scenario-Isolated CTU-13 (Murlo Scen 8 Held Out)",
                "limitations": [
                    "0.6536 known ROC-AUC (ECE 0.0690); drops to 0.5089 on Murlo Scenario 8.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Native 65-D symlog z-scaler (separated from 280-D)",
                "cal": "Scenario 4 calib-only Platt scaling",
            },
            {
                "model_id": "G3_joint_domain_a",
                "display_name": "Candidate G3 (Multi-Domain Uncertainty & Hazard World Model)",
                "family": "Candidate_G",
                "architecture": "UncertaintyAwareMultiDomainG3_JointA_S280",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G3_joint_domain_a/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "joint_domain_a",
                "cadence": "domain_separated_1to1_T8",
                "horizons": [30, 60, 120, 300],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 Balanced Joint Domain A + Masked Wall-Clock Hazard + OOD",
                "limitations": [
                    "0.8094 CIC-17 strict test AUC, 0.7006 CSE-18 known AUC (ECE 0.0339), 0.7584 30s hazard AUC; CSE-18 unseen AUC 0.5648; RESEARCH_ONLY / SHADOW_ONLY.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Separated D1/D2 scalers + train-only Mahalanobis OOD buffers",
                "cal": "Domain-specific Platt/Isotonic + MC-dropout & OOD abstention",
            },
            {
                "model_id": "G3_cse18_transfer",
                "display_name": "Candidate G3 (CSE-18 Domain Transfer Adaptation)",
                "family": "Candidate_G",
                "architecture": "UncertaintyAwareMultiDomainG3_Transfer_S280",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G3_cse18_transfer/checkpoint_best.pt",
                "scaler": "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/preprocessor_v2.json",
                "dim": 280,
                "domain": "cse18",
                "cadence": "30s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 Target Transfer Adaptation from G3_joint_domain_a",
                "limitations": [
                    "Slightly overfits small Feb 14-16 training days vs G3_joint_domain_a (0.6809 known / 0.5325 unseen AUC).",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Symlog + D2 CSE-18 train-only scaler (280-D)",
                "cal": "Calib-only Platt + selective risk abstention",
            },
            {
                "model_id": "G3_ctu13",
                "display_name": "Candidate G3 (CTU-13 65-D Uncertainty & Hazard Model)",
                "family": "Candidate_G",
                "architecture": "UncertaintyAwareMultiDomainG3_S65",
                "ckpt": "artifacts/world_model/candidates/candidate_g/G3_ctu13/checkpoint_best.pt",
                "scaler": "D:/TRINETRA/phase6_3_prepared/d4_ctu13/preprocessor_v2.json",
                "dim": 65,
                "domain": "ctu13",
                "cadence": "30s_bins",
                "horizons": [30, 60, 120, 300],
                "status": "SHADOW_ONLY",
                "protocol": "Phase 6.8.2 CTU-13 Scenario-Isolated Uncertainty + Pre-Onset",
                "limitations": [
                    "Selective abstention cuts KnownTest error 39.8% -> 30.2% at 50% coverage; Murlo Scen 8 remains 0.5048 AUC; RESEARCH_ONLY.",
                ],
                "promo": "UNPROMOTED_RESEARCH",
                "prep": "Native 65-D symlog z-scaler + train-only Mahalanobis OOD buffers",
                "cal": "Scenario 4 calib-only Platt + uncertainty abstention",
            },
        ]

        for sp in specs:
            ckpt_p = Path(sp["ckpt"]) if Path(sp["ckpt"]).is_absolute() else self._p(sp["ckpt"])
            sc_p = (Path(sp["scaler"]) if Path(sp["scaler"]).is_absolute() else self._p(sp["scaler"])) if sp["scaler"] else None
            c_sha = compute_file_sha256(ckpt_p)
            s_sha = compute_file_sha256(sc_p)
            entry = ResearchModelEntry(
                model_id=sp["model_id"],
                display_name=sp["display_name"],
                family=sp["family"],
                architecture=sp["architecture"],
                checkpoint_path=sp["ckpt"],
                scaler_path=sp["scaler"],
                checkpoint_sha256=c_sha,
                scaler_sha256=s_sha,
                artifact_present=c_sha is not None,
                feature_dim=sp["dim"],
                domain=sp["domain"],
                temporal_cadence=sp["cadence"],
                supported_horizons_sec=list(sp["horizons"]),
                training_status=sp["status"],
                evaluation_protocol=sp["protocol"],
                known_limitations=list(sp["limitations"]),
                promotion_status=sp["promo"],
                preprocessing_requirements=sp["prep"],
                calibration_requirements=sp["cal"],
                lineage_notes=sp.get("lineage_notes", ""),
            )
            self._entries[entry.model_id] = entry
            if c_sha:
                self._trusted_hashes[entry.model_id] = c_sha

    def list_models(self) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self._entries.values()]

    def get_model(self, model_id: str) -> ResearchModelEntry:
        if model_id not in self._entries:
            raise KeyError(f"Unknown model_id '{model_id}' in ResearchModelRegistry")
        return self._entries[model_id]

    def verify_integrity(self, model_id: str, expected_sha256: str | None = None) -> dict[str, Any]:
        entry = self.get_model(model_id)
        ckpt_p = Path(entry.checkpoint_path) if Path(entry.checkpoint_path).is_absolute() else self._p(entry.checkpoint_path)
        if not ckpt_p.is_file():
            raise ArtifactIntegrityError(f"Missing checkpoint artifact for '{model_id}': {entry.checkpoint_path}")
        actual_sha = compute_file_sha256(ckpt_p)
        target_sha = expected_sha256 or entry.checkpoint_sha256
        if not target_sha or actual_sha != target_sha:
            raise ArtifactIntegrityError(f"Checkpoint SHA-256 mismatch for '{model_id}'")

        sc_sha = None
        if entry.scaler_path:
            sc_p = Path(entry.scaler_path) if Path(entry.scaler_path).is_absolute() else self._p(entry.scaler_path)
            if not sc_p.is_file():
                raise ArtifactIntegrityError(f"Missing scaler/preprocessor for '{model_id}': {entry.scaler_path}")
            sc_sha = compute_file_sha256(sc_p)
            if entry.scaler_sha256 and sc_sha != entry.scaler_sha256:
                raise ArtifactIntegrityError(f"Scaler SHA-256 mismatch for '{model_id}'")
        return {"model_id": model_id, "verified": True, "checkpoint_sha256": actual_sha, "scaler_sha256": sc_sha}

    def validate_compatibility(
        self,
        *,
        model_id: str,
        feature_dim: int,
        domain: str,
        require_wallclock_horizons: bool = False,
        scaler_dim: int | None = None,
    ) -> dict[str, Any]:
        entry = self.get_model(model_id)
        if not entry.artifact_present:
            raise ArtifactIntegrityError(f"Model '{model_id}' artifact is absent on disk")
        if entry.feature_dim != 16 and int(feature_dim) != int(entry.feature_dim):
            raise ModelCompatibilityError(
                f"Feature dimension mismatch for '{model_id}': expected {entry.feature_dim}-D, got {feature_dim}-D"
            )
        if scaler_dim is not None and entry.feature_dim != 16 and int(scaler_dim) != int(entry.feature_dim):
            raise ModelCompatibilityError(
                f"Scaler dimension mismatch for '{model_id}': scaler={scaler_dim}-D vs model={entry.feature_dim}-D"
            )
        dom_norm = str(domain or "").strip().lower()
        allowed = self.DOMAIN_COMPATIBILITY.get(entry.domain, {entry.domain})
        if dom_norm not in allowed:
            raise ModelCompatibilityError(
                f"Incompatible domain '{domain}' for model '{model_id}' (domain={entry.domain}, allowed={sorted(allowed)})"
            )
        if require_wallclock_horizons and not entry.supported_horizons_sec:
            raise ModelCompatibilityError(
                f"Model '{model_id}' lacks supervised wall-clock multi-horizon outputs for domain '{domain}'"
            )
        return {
            "compatible": True,
            "model_id": model_id,
            "domain": dom_norm,
            "feature_dim": feature_dim,
            "promotion_status": entry.promotion_status,
        }

    def export_manifest(self) -> dict[str, Any]:
        entries = self.list_models()
        return {
            "phase": "6.9.1",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "safe_mode_enforced": True,
            "active_production_model": "prod_world_model",
            "promoted_candidates_count": sum(1 for e in entries if e["promotion_status"] != "ACTIVE_PRODUCTION" and "UNPROMOTED" not in e["promotion_status"]),
            "total_registered_models": len(entries),
            "present_artifacts_count": sum(1 for e in entries if e["artifact_present"]),
            "models": entries,
        }
