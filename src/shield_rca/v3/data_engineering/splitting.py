"""Leakage-free chronological & entity-grouped splitting + train-only scaling."""

from __future__ import annotations

from typing import Any


def chronological_split(rows: list[dict[str, Any]], *, time_key: str, train_ratio: float = 0.7, val_ratio: float = 0.15) -> dict[str, list[dict[str, Any]]]:
    """Sort strictly by `time_key` and partition into non-overlapping future-only val/test."""
    ordered = sorted(rows, key=lambda r: r.get(time_key) or 0)
    n = len(ordered)
    i1 = int(n * train_ratio)
    i2 = int(n * (train_ratio + val_ratio))
    return {"train": ordered[:i1], "val": ordered[i1:i2], "test": ordered[i2:]}


def entity_grouped_split(rows: list[dict[str, Any]], *, entity_key: str, test_entities: set[str]) -> dict[str, list[dict[str, Any]]]:
    """Ensure zero entity overlap between train and test partitions."""
    train = [r for r in rows if str(r.get(entity_key, "")) not in test_entities]
    test = [r for r in rows if str(r.get(entity_key, "")) in test_entities]
    return {"train": train, "test": test}


def fit_train_only_zscore(train_values: list[float]) -> dict[str, float]:
    """Fit mean/std strictly on training slice."""
    if not train_values:
        return {"mean": 0.0, "std": 1.0}
    mean = sum(train_values) / len(train_values)
    var = sum((x - mean) ** 2 for x in train_values) / max(1, len(train_values))
    std = var**0.5
    return {"mean": mean, "std": std if std > 1e-12 else 1.0}
