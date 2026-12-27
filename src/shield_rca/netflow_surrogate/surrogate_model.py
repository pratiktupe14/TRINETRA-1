"""NetFlow Surrogate Model Suite for CTU-13.

Provides native 14-D flow-level surrogate detectors:
- NetFlow_HistGBM (HistGradientBoostingClassifier with bounded depth & L2 regularization)
- NetFlow_LogReg_Calibrated (Robust scaled Logistic Regression)
- NetFlow_RF (RandomForestClassifier with bounded depth/trees)
- Config 10 Unsupervised Statistical Baseline (Robust Z-Score)

All models adhere to strict offline research invariants:
- Zero test tuning
- Validation-calibrated thresholds targeting FPR <= 1.0%
- Extraction of genuine feature importances
"""

from typing import Any, Dict, List, Optional
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import RobustScaler


class NetFlowSurrogateModel:
    """Surrogate model wrapper managing training, validation calibration, and continuous scoring."""

    VALID_MODEL_TYPES = [
        "NetFlow_HistGBM",
        "NetFlow_LogReg_Calibrated",
        "NetFlow_RF",
        "NetFlow_Statistical_Baseline",
        "NetFlow_Hybrid_TailEnsemble",
        "NetFlow_HistGBM_RF_TailEnsemble",
        "NetFlow_HistGBM_Stat_TailEnsemble",
    ]

    def __init__(
        self,
        model_type: str = "NetFlow_HistGBM",
        random_state: int = 42,
    ) -> None:
        """Initialize surrogate model with specified architecture."""
        if model_type not in self.VALID_MODEL_TYPES:
            raise ValueError(f"Unknown model_type '{model_type}'. Valid types: {self.VALID_MODEL_TYPES}")

        self.model_type = model_type
        self.random_state = random_state
        self.feature_names: List[str] = []
        self.calibrated_threshold: float = 0.5
        self.scaler: Optional[RobustScaler] = None
        self._val_X_sample: Optional[np.ndarray] = None
        self._val_y_sample: Optional[np.ndarray] = None

        if model_type == "NetFlow_HistGBM":
            self.model = HistGradientBoostingClassifier(
                max_iter=100,
                max_depth=6,
                min_samples_leaf=20,
                l2_regularization=1.0,
                random_state=random_state,
                class_weight="balanced",
            )
        elif model_type == "NetFlow_LogReg_Calibrated":
            self.scaler = RobustScaler()
            self.model = LogisticRegression(
                C=1.0,
                max_iter=500,
                class_weight="balanced",
                random_state=random_state,
            )
        elif model_type == "NetFlow_RF":
            self.model = RandomForestClassifier(
                n_estimators=50,
                max_depth=8,
                min_samples_leaf=10,
                class_weight="balanced",
                n_jobs=-1,
                random_state=random_state,
            )
        elif model_type == "NetFlow_Statistical_Baseline":
            self.scaler = RobustScaler()
            self.model = None
        elif model_type == "NetFlow_Hybrid_TailEnsemble":
            from shield_rca.threat_intel.calibrated_fusion import CalibratedTailFusion
            self.model_hist = NetFlowSurrogateModel("NetFlow_HistGBM", random_state=random_state)
            self.model_logreg = NetFlowSurrogateModel("NetFlow_LogReg_Calibrated", random_state=random_state)
            self.model_stat = NetFlowSurrogateModel("NetFlow_Statistical_Baseline", random_state=random_state)
            self.fusion = CalibratedTailFusion(fusion_mode="weighted_tail")
            self.model = None
        elif model_type == "NetFlow_HistGBM_RF_TailEnsemble":
            from shield_rca.threat_intel.calibrated_fusion import CalibratedTailFusion
            self.model_hist = NetFlowSurrogateModel("NetFlow_HistGBM", random_state=random_state)
            self.model_rf = NetFlowSurrogateModel("NetFlow_RF", random_state=random_state)
            self.fusion = CalibratedTailFusion(fusion_mode="weighted_tail")
            self.model = None
        elif model_type == "NetFlow_HistGBM_Stat_TailEnsemble":
            from shield_rca.threat_intel.calibrated_fusion import CalibratedTailFusion
            self.model_hist = NetFlowSurrogateModel("NetFlow_HistGBM", random_state=random_state)
            self.model_stat = NetFlowSurrogateModel("NetFlow_Statistical_Baseline", random_state=random_state)
            self.fusion = CalibratedTailFusion(fusion_mode="weighted_tail")
            self.model = None

    def fit(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        feature_names: Optional[List[str]] = None,
        X_val: Optional[np.ndarray] = None,
        y_val: Optional[np.ndarray] = None,
        target_fpr: float = 0.01,
        sample_weight: Optional[np.ndarray] = None,
    ) -> "NetFlowSurrogateModel":
        """Train model strictly on training split and calibrate threshold on validation split."""
        if feature_names is not None:
            self.feature_names = list(feature_names)

        X_train_clean = np.nan_to_num(X_train, nan=0.0, posinf=1e6, neginf=-1e6)

        if X_val is not None and y_val is not None:
            take_k = min(5000, len(X_val))
            self._val_X_sample = X_val[:take_k]
            self._val_y_sample = y_val[:take_k]

        if self.model_type == "NetFlow_Hybrid_TailEnsemble":
            self.model_hist.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr, sample_weight=sample_weight)
            self.model_logreg.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr, sample_weight=sample_weight)
            self.model_stat.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr)

            if X_val is not None:
                s_h = self.model_hist.predict_scores(X_val)
                s_l = self.model_logreg.predict_scores(X_val)
                s_s = self.model_stat.predict_scores(X_val)
                val_dict = {"hist": s_h, "logreg": s_l, "stat": s_s}
                self.fusion.fit(val_dict, val_labels=y_val)
                fused_val = self.fusion.fuse(val_dict)
                benign_mask = (y_val == 0) if y_val is not None else np.ones(len(fused_val), dtype=bool)
                if np.sum(benign_mask) > 0:
                    percentile = (1.0 - target_fpr) * 100.0
                    self.calibrated_threshold = float(np.percentile(fused_val[benign_mask], percentile))
                else:
                    self.calibrated_threshold = float(np.percentile(fused_val, 99.0))
            return self

        if self.model_type == "NetFlow_HistGBM_RF_TailEnsemble":
            self.model_hist.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr, sample_weight=sample_weight)
            self.model_rf.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr, sample_weight=sample_weight)

            if X_val is not None:
                s_h = self.model_hist.predict_scores(X_val)
                s_r = self.model_rf.predict_scores(X_val)
                val_dict = {"hist": s_h, "rf": s_r}
                self.fusion.fit(val_dict, val_labels=y_val)
                fused_val = self.fusion.fuse(val_dict)
                benign_mask = (y_val == 0) if y_val is not None else np.ones(len(fused_val), dtype=bool)
                if np.sum(benign_mask) > 0:
                    percentile = (1.0 - target_fpr) * 100.0
                    self.calibrated_threshold = float(np.percentile(fused_val[benign_mask], percentile))
                else:
                    self.calibrated_threshold = float(np.percentile(fused_val, 99.0))
            return self

        if self.model_type == "NetFlow_HistGBM_Stat_TailEnsemble":
            self.model_hist.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr, sample_weight=sample_weight)
            self.model_stat.fit(X_train, y_train, feature_names, X_val, y_val, target_fpr)

            if X_val is not None:
                s_h = self.model_hist.predict_scores(X_val)
                s_s = self.model_stat.predict_scores(X_val)
                val_dict = {"hist": s_h, "stat": s_s}
                self.fusion.fit(val_dict, val_labels=y_val)
                fused_val = self.fusion.fuse(val_dict)
                benign_mask = (y_val == 0) if y_val is not None else np.ones(len(fused_val), dtype=bool)
                if np.sum(benign_mask) > 0:
                    percentile = (1.0 - target_fpr) * 100.0
                    self.calibrated_threshold = float(np.percentile(fused_val[benign_mask], percentile))
                else:
                    self.calibrated_threshold = float(np.percentile(fused_val, 99.0))
            return self

        if self.model_type == "NetFlow_LogReg_Calibrated":
            assert self.scaler is not None
            X_train_scaled = self.scaler.fit_transform(X_train_clean)
            if sample_weight is not None:
                self.model.fit(X_train_scaled, y_train, sample_weight=sample_weight)
            else:
                self.model.fit(X_train_scaled, y_train)
        elif self.model_type == "NetFlow_Statistical_Baseline":
            assert self.scaler is not None
            # Fit scaler on benign training flows only
            benign_mask = y_train == 0
            train_benign = X_train_clean[benign_mask] if np.sum(benign_mask) > 10 else X_train_clean
            self.scaler.fit(train_benign)
        else:
            if sample_weight is not None:
                self.model.fit(X_train_clean, y_train, sample_weight=sample_weight)
            else:
                self.model.fit(X_train_clean, y_train)

        # Calibrate threshold on benign validation split if provided
        if X_val is not None:
            val_scores = self.predict_scores(X_val)
            if y_val is not None:
                benign_val_scores = val_scores[y_val == 0]
                if len(benign_val_scores) > 0:
                    percentile = (1.0 - target_fpr) * 100.0
                    self.calibrated_threshold = float(np.percentile(benign_val_scores, percentile))
                else:
                    self.calibrated_threshold = float(np.percentile(val_scores, 99.0))
            else:
                self.calibrated_threshold = float(np.percentile(val_scores, 99.0))

        return self

    def predict_scores(self, X: np.ndarray) -> np.ndarray:
        """Produce continuous anomaly/attack risk scores in [0.0, 1.0] or continuous magnitude."""
        if self.model_type == "NetFlow_Hybrid_TailEnsemble":
            s_h = self.model_hist.predict_scores(X)
            s_l = self.model_logreg.predict_scores(X)
            s_s = self.model_stat.predict_scores(X)
            return self.fusion.fuse({"hist": s_h, "logreg": s_l, "stat": s_s})

        if self.model_type == "NetFlow_HistGBM_RF_TailEnsemble":
            s_h = self.model_hist.predict_scores(X)
            s_r = self.model_rf.predict_scores(X)
            return self.fusion.fuse({"hist": s_h, "rf": s_r})

        if self.model_type == "NetFlow_HistGBM_Stat_TailEnsemble":
            s_h = self.model_hist.predict_scores(X)
            s_s = self.model_stat.predict_scores(X)
            return self.fusion.fuse({"hist": s_h, "stat": s_s})

        X_clean = np.nan_to_num(X, nan=0.0, posinf=1e6, neginf=-1e6)

        if self.model_type == "NetFlow_Statistical_Baseline":
            assert self.scaler is not None
            X_z = np.abs(self.scaler.transform(X_clean))
            # Average Z-score across top-k deviating features
            top_k_z = np.sort(X_z, axis=1)[:, -5:]
            scores = np.mean(top_k_z, axis=1)
            return scores.astype(np.float32)

        if self.model_type == "NetFlow_LogReg_Calibrated":
            assert self.scaler is not None
            X_scaled = self.scaler.transform(X_clean)
            probs = self.model.predict_proba(X_scaled)[:, 1]
            return probs.astype(np.float32)

        # HistGBM and RF
        probs = self.model.predict_proba(X_clean)[:, 1]
        return probs.astype(np.float32)

    def predict_alerts(self, X: np.ndarray, threshold: Optional[float] = None) -> np.ndarray:
        """Produce binary alert decisions based on calibrated threshold."""
        tau = self.calibrated_threshold if threshold is None else float(threshold)
        scores = self.predict_scores(X)
        return (scores >= tau).astype(np.int32)

    def get_feature_importances(
        self,
        X_val: Optional[np.ndarray] = None,
        y_val: Optional[np.ndarray] = None,
    ) -> Dict[str, float]:
        """Extract normalized feature importances for auditability."""
        if not self.feature_names:
            return {}

        if self.model_type in ("NetFlow_Hybrid_TailEnsemble", "NetFlow_HistGBM_RF_TailEnsemble", "NetFlow_HistGBM_Stat_TailEnsemble"):
            return self.model_hist.get_feature_importances(X_val, y_val)

        if self.model_type == "NetFlow_RF":
            importances = self.model.feature_importances_
        elif self.model_type == "NetFlow_LogReg_Calibrated":
            importances = np.abs(self.model.coef_[0])
        elif self.model_type == "NetFlow_HistGBM":
            val_X = X_val if X_val is not None else self._val_X_sample
            val_y = y_val if y_val is not None else self._val_y_sample
            if val_X is not None and val_y is not None and len(np.unique(val_y)) > 1:
                from sklearn.inspection import permutation_importance
                perm = permutation_importance(self.model, val_X, val_y, n_repeats=5, random_state=self.random_state)
                importances = np.maximum(perm.importances_mean, 0.0)
            else:
                splits = np.zeros(len(self.feature_names), dtype=np.float32)
                try:
                    for tree_ens in self.model._predictors:
                        for tree in tree_ens:
                            node_feats = tree.nodes['feature_idx'][tree.nodes['is_leaf'] == 0]
                            np.add.at(splits, node_feats, 1)
                    importances = splits
                except Exception:
                    importances = np.ones(len(self.feature_names), dtype=np.float32)
        else:
            importances = np.ones(len(self.feature_names), dtype=np.float32)

        tot = float(np.sum(importances))
        if tot > 0:
            importances = importances / tot
        else:
            importances = np.ones(len(self.feature_names), dtype=np.float32) / len(self.feature_names)

        return dict(zip(self.feature_names, [float(x) for x in importances]))

    def get_detailed_feature_importances(
        self,
        X_val: np.ndarray,
        y_val: np.ndarray,
    ) -> List[Dict[str, Any]]:
        """Return both permutation importance on validation and split count importance."""
        if self.model_type in ("NetFlow_Hybrid_TailEnsemble", "NetFlow_HistGBM_RF_TailEnsemble", "NetFlow_HistGBM_Stat_TailEnsemble"):
            return self.model_hist.get_detailed_feature_importances(X_val, y_val)

        from sklearn.inspection import permutation_importance
        perm = permutation_importance(self.model, X_val, y_val, n_repeats=5, random_state=self.random_state)
        p_raw = np.maximum(perm.importances_mean, 0.0)
        p_norm = p_raw / max(float(np.sum(p_raw)), 1e-6)

        splits = np.zeros(len(self.feature_names), dtype=np.float32)
        try:
            for tree_ens in self.model._predictors:
                for tree in tree_ens:
                    node_feats = tree.nodes['feature_idx'][tree.nodes['is_leaf'] == 0]
                    np.add.at(splits, node_feats, 1)
        except Exception:
            splits = np.ones(len(self.feature_names), dtype=np.float32)
        s_norm = splits / max(float(np.sum(splits)), 1e-6)

        results = []
        for i, f_name in enumerate(self.feature_names):
            results.append({
                "Feature": f_name,
                "Permutation_Importance_Mean": round(float(perm.importances_mean[i]), 5),
                "Permutation_Importance_Std": round(float(perm.importances_std[i]), 5),
                "Permutation_Share": f"{p_norm[i]*100:.2f}%",
                "Tree_Split_Count": int(splits[i]),
                "Tree_Split_Share": f"{s_norm[i]*100:.2f}%",
            })
        results.sort(key=lambda x: x["Permutation_Importance_Mean"], reverse=True)
        return results

        return dict(zip(self.feature_names, [float(x) for x in importances]))
