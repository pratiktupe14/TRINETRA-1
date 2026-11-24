"""TRINETRA Phase 3.2: Metric Engine & Statistical Evaluation.

Joins InferencePredictions with EvaluationGroundTruth strictly AFTER inference is complete.
Computes:
- Confusion matrix (TP, TN, FP, FN)
- Detection metrics: Precision, Recall, F1, Specificity, FPR
- Discrimination metrics: ROC-AUC, PR-AUC
- Operational metrics: Positive prevalence, total alert volume, false alerts per 100k flows
- Wilson score confidence intervals for proportions (95% CI)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from shield_rca.evaluation.dataset_loader import EvaluationGroundTruth
from shield_rca.evaluation.inference_runner import InferencePredictions


@dataclass
class MetricReport:
    """Comprehensive performance metrics for an evaluation run."""

    configuration_name: str
    scenario_id: str
    sample_count: int
    attack_count: int
    benign_count: int
    prevalence: float

    # Confusion matrix
    tp: int
    fp: int
    tn: int
    fn: int

    # Rates and Scores
    precision: float
    precision_ci: Tuple[float, float]
    recall: float
    recall_ci: Tuple[float, float]
    f1: float
    fpr: float
    fpr_ci: Tuple[float, float]
    specificity: float
    roc_auc: Optional[float]
    pr_auc: Optional[float]

    # Operational Metrics
    total_alerts: int
    false_alerts_per_100k_flows: float
    is_negative_control: bool = False
    recall_at_1pct_fpr: Optional[float] = None
    recall_at_05pct_fpr: Optional[float] = None
    recall_at_01pct_fpr: Optional[float] = None
    pr_auc_lift: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        res = asdict(self)
        return res


class MetricEngine:
    """Calculates scientifically rigorous evaluation metrics with confidence intervals."""

    @staticmethod
    def _wilson_score_interval(count: int, nobs: int, confidence: float = 0.95) -> Tuple[float, float]:
        """Compute Wilson score confidence interval for a binomial proportion."""
        if nobs == 0:
            return 0.0, 0.0
        z = 1.95996  # 95% confidence
        p = count / nobs
        denominator = 1.0 + z**2 / nobs
        centre_adjusted_probability = p + z**2 / (2 * nobs)
        adjusted_standard_deviation = math.sqrt((p * (1 - p) + z**2 / (4 * nobs)) / nobs)

        lower_bound = (centre_adjusted_probability - z * adjusted_standard_deviation) / denominator
        upper_bound = (centre_adjusted_probability + z * adjusted_standard_deviation) / denominator
        return max(0.0, float(lower_bound)), min(1.0, float(upper_bound))

    @classmethod
    def evaluate(
        cls,
        predictions: InferencePredictions,
        ground_truth: EvaluationGroundTruth,
    ) -> MetricReport:
        """Join predictions with ground truth and compute full metric suite."""
        # Align samples by ID
        pred_map = dict(zip(predictions.sample_ids, zip(predictions.scores, predictions.alerts)))
        y_true_list = []
        y_score_list = []
        y_pred_list = []

        for sid, y in zip(ground_truth.sample_ids, ground_truth.binary_labels):
            if sid in pred_map:
                s, a = pred_map[sid]
                y_true_list.append(y)
                y_score_list.append(s)
                y_pred_list.append(a)

        y_true = np.array(y_true_list, dtype=int)
        y_score = np.array(y_score_list, dtype=float)
        y_pred = np.array(y_pred_list, dtype=int)

        n_samples = len(y_true)
        n_attacks = int(np.sum(y_true))
        n_benign = n_samples - n_attacks
        prevalence = n_attacks / max(1, n_samples)

        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        tn, fp, fn, tp = cm.ravel()

        prec = float(precision_score(y_true, y_pred, zero_division=0))
        rec = float(recall_score(y_true, y_pred, zero_division=0))
        f1 = float(f1_score(y_true, y_pred, zero_division=0))
        fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
        specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0

        prec_ci = cls._wilson_score_interval(tp, tp + fp)
        rec_ci = cls._wilson_score_interval(tp, tp + fn)
        fpr_ci = cls._wilson_score_interval(fp, fp + tn)

        roc_auc = None
        pr_auc = None
        recall_at_1pct_fpr = None
        recall_at_05pct_fpr = None
        recall_at_01pct_fpr = None
        pr_auc_lift = None

        if len(np.unique(y_true)) > 1:
            try:
                roc_auc = float(roc_auc_score(y_true, y_score))
                pr_auc = float(average_precision_score(y_true, y_score))
                if prevalence > 0:
                    pr_auc_lift = round(float(pr_auc / prevalence), 2)

                fpr_arr, tpr_arr, _ = roc_curve(y_true, y_score)
                idx_1 = np.where(fpr_arr <= 0.010)[0]
                recall_at_1pct_fpr = round(float(tpr_arr[idx_1[-1]]), 4) if len(idx_1) > 0 else 0.0

                idx_05 = np.where(fpr_arr <= 0.005)[0]
                recall_at_05pct_fpr = round(float(tpr_arr[idx_05[-1]]), 4) if len(idx_05) > 0 else 0.0

                idx_01 = np.where(fpr_arr <= 0.001)[0]
                recall_at_01pct_fpr = round(float(tpr_arr[idx_01[-1]]), 4) if len(idx_01) > 0 else 0.0
            except Exception:
                pass

        total_alerts = int(tp + fp)
        false_alerts_100k = fpr * 100_000.0
        is_neg = ground_truth.metadata.get("is_negative_control", False)

        return MetricReport(
            configuration_name=predictions.configuration_name,
            scenario_id=ground_truth.scenario_id,
            sample_count=n_samples,
            attack_count=n_attacks,
            benign_count=n_benign,
            prevalence=round(prevalence, 6),
            tp=int(tp),
            fp=int(fp),
            tn=int(tn),
            fn=int(fn),
            precision=round(prec, 4),
            precision_ci=(round(prec_ci[0], 4), round(prec_ci[1], 4)),
            recall=round(rec, 4),
            recall_ci=(round(rec_ci[0], 4), round(rec_ci[1], 4)),
            f1=round(f1, 4),
            fpr=round(fpr, 5),
            fpr_ci=(round(fpr_ci[0], 5), round(fpr_ci[1], 5)),
            specificity=round(specificity, 4),
            roc_auc=round(roc_auc, 4) if roc_auc is not None else None,
            pr_auc=round(pr_auc, 4) if pr_auc is not None else None,
            recall_at_1pct_fpr=recall_at_1pct_fpr,
            recall_at_05pct_fpr=recall_at_05pct_fpr,
            recall_at_01pct_fpr=recall_at_01pct_fpr,
            pr_auc_lift=pr_auc_lift,
            total_alerts=total_alerts,
            false_alerts_per_100k_flows=round(false_alerts_100k, 2),
            is_negative_control=is_neg,
        )

    @staticmethod
    def extract_curves(
        predictions: InferencePredictions,
        ground_truth: EvaluationGroundTruth,
        sample_step: int = 10,
    ) -> Dict[str, Any]:
        """Compute ROC and PR curve points for visualization."""
        pred_map = dict(zip(predictions.sample_ids, predictions.scores))
        y_true = np.array([ground_truth.binary_labels[i] for i, sid in enumerate(ground_truth.sample_ids) if sid in pred_map])
        y_score = np.array([pred_map[sid] for sid in ground_truth.sample_ids if sid in pred_map])

        if len(np.unique(y_true)) < 2:
            return {"roc": [], "pr": []}

        fpr_pts, tpr_pts, _ = roc_curve(y_true, y_score)
        prec_pts, rec_pts, _ = precision_recall_curve(y_true, y_score)

        return {
            "roc": [{"fpr": float(f), "tpr": float(t)} for f, t in zip(fpr_pts[::sample_step], tpr_pts[::sample_step])],
            "pr": [{"precision": float(p), "recall": float(r)} for p, r in zip(prec_pts[::sample_step], rec_pts[::sample_step])],
        }
