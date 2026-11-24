"""TRINETRA Phase 3.2: Evaluation Reporter.

Serializes evaluation outputs:
- Confusion matrices in JSON format per session.
- Precision-Recall and ROC curve points in JSON format.
- Markdown benchmark summary tables.
- Base-rate projection tables.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from shield_rca.evaluation.metric_engine import MetricReport


class EvaluationReporter:
    """Formats and exports evaluation results."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.conf_dir = output_dir / "CONFUSION_MATRICES"
        self.roc_dir = output_dir / "PR_ROC_CURVES"
        self.conf_dir.mkdir(parents=True, exist_ok=True)
        self.roc_dir.mkdir(parents=True, exist_ok=True)

    def save_confusion_matrices(self, session_name: str, reports: List[MetricReport]) -> Path:
        """Save all confusion matrices for a session to JSON."""
        clean_name = session_name.replace(" ", "_").replace("-", "_").lower()
        file_path = self.conf_dir / f"{clean_name}_confusion_matrices.json"

        data = {
            "session": session_name,
            "configurations": {r.configuration_name: r.to_dict() for r in reports},
        }

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return file_path

    def save_curve_data(self, session_name: str, config_name: str, curves: Dict[str, Any]) -> Path:
        """Save PR and ROC curve coordinates to JSON."""
        clean_session = session_name.replace(" ", "_").replace("-", "_").lower()
        clean_config = config_name.replace(" ", "_").replace(":", "").replace("/", "_").lower()
        file_path = self.roc_dir / f"{clean_session}_{clean_config}_curves.json"

        payload = {
            "session": session_name,
            "configuration": config_name,
            "roc_points": curves.get("roc", []),
            "pr_points": curves.get("pr", []),
        }

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return file_path

    def generate_markdown_summary(self, reports: List[MetricReport]) -> str:
        """Render a GitHub-flavored markdown summary table of results."""
        lines = [
            "| Session | Configuration | Prec (%) [95% CI] | Rec (%) [95% CI] | F1 (%) | FPR (%) | ROC-AUC | PR-AUC | False Alerts / 100k |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]

        for r in reports:
            prec_str = f"{r.precision*100:.1f}% [{r.precision_ci[0]*100:.1f}-{r.precision_ci[1]*100:.1f}]"
            rec_str = f"{r.recall*100:.1f}% [{r.recall_ci[0]*100:.1f}-{r.recall_ci[1]*100:.1f}]"
            f1_str = f"{r.f1*100:.2f}%"
            fpr_str = f"{r.fpr*100:.3f}%"
            auc_str = f"{r.roc_auc:.3f}" if r.roc_auc is not None else "N/A"
            pr_auc_str = f"{r.pr_auc:.3f}" if r.pr_auc is not None else "N/A"

            lines.append(
                f"| {r.scenario_id} | {r.configuration_name} | {prec_str} | {rec_str} | {f1_str} | {fpr_str} | {auc_str} | {pr_auc_str} | {r.false_alerts_per_100k_flows:.0f} |"
            )

        return "\n".join(lines)
