"""TRINETRA Phase 4.3 Predictive Attack Forecasting & Pre-Onset Scientific Validation Package.

Strictly offline, causal, leakage-free experimental framework evaluating whether
past network telemetry and World Model state forecasts predict future attack onsets
BEFORE malicious traffic begins (t_cutoff < t_onset).

Safety & Governance:
- Operates strictly in read-only offline research mode (SAFE_MODE=True).
- Never modifies production weights, Candidate C weights, scalers, or CyberHeal state.
"""

from .event_registry import AttackEvent, build_attack_event_registry, build_pre_onset_targets
from .warning_eval import FrozenWarningPolicy, WarningMatchResult, evaluate_warning_policy

__all__ = [
    "AttackEvent",
    "FrozenWarningPolicy",
    "WarningMatchResult",
    "build_attack_event_registry",
    "build_pre_onset_targets",
    "evaluate_warning_policy",
]
