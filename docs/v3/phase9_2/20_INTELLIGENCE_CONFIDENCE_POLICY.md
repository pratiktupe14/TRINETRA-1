# 20 — Intelligence Confidence Policy
Categories: `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`, `CONFLICTING`, `REVIEW_REQUIRED`.
- Deduplicates by authoritative publisher so repeated copies of the same source count as **1** independent source (Exp P).
- Contradictory verdicts (`MALICIOUS` vs `BENIGN`) yield `CONFLICTING` + `review_required=True` (Exp O).
- Heuristic categories are **never** presented as calibrated probabilities.
