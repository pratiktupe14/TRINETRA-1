"""Equivalent-scope compression ratio & benchmark reconciliation (Phase 9.0E)."""

from __future__ import annotations

from typing import Any

VALID_SCOPES = frozenset({"FULL_DATASET", "BOUNDED_SAMPLE", "SYNTHETIC_FIXTURE"})


def compute_equivalent_scope_benchmark(
    *,
    dataset_id: str,
    processing_scope: str,
    source_bytes_consumed: int,
    full_source_bytes: int,
    input_rows: int,
    accepted_rows: int,
    rejected_rows: int,
    output_rows: int,
    output_parquet_bytes: int,
    duration_ms: float,
    rss_before_mb: float,
    rss_after_mb: float,
    duckdb_cold_ms: float | None = None,
    duckdb_warm_ms: float | None = None,
    checkpoint_overhead_ms: float = 0.0,
) -> dict[str, Any]:
    scope = processing_scope if processing_scope in VALID_SCOPES else "BOUNDED_SAMPLE"
    eq_ratio = (
        round(source_bytes_consumed / output_parquet_bytes, 3)
        if source_bytes_consumed > 0 and output_parquet_bytes > 0
        else None
    )
    dur_s = max(duration_ms / 1000.0, 1e-6)
    return {
        "dataset_id": dataset_id,
        "processing_scope": scope,
        "source_bytes_consumed": source_bytes_consumed,
        "full_source_bytes": full_source_bytes,
        "input_rows": input_rows,
        "accepted_rows": accepted_rows,
        "rejected_rows": rejected_rows,
        "output_rows": output_rows,
        "output_parquet_bytes": output_parquet_bytes,
        "equivalent_scope_compression_ratio": eq_ratio,
        "full_file_vs_sample_ratio_disallowed": scope != "FULL_DATASET",
        "duration_ms": round(duration_ms, 3),
        "rows_per_sec": round(output_rows / dur_s, 1),
        "rss_before_mb": round(rss_before_mb, 2),
        "rss_after_mb": round(rss_after_mb, 2),
        "rss_delta_mb": round(rss_after_mb - rss_before_mb, 2),
        "duckdb_cold_ms": round(duckdb_cold_ms, 3) if duckdb_cold_ms is not None else None,
        "duckdb_warm_ms": round(duckdb_warm_ms, 3) if duckdb_warm_ms is not None else None,
        "checkpoint_overhead_ms": round(checkpoint_overhead_ms, 3),
    }


def reconcile_phase9_0d_ratios(prev_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag Phase 9.0D items whose compression ratio divided full archive size by bounded sample bytes."""
    out: list[dict[str, Any]] = []
    for it in prev_items:
        note = str(it.get("sample_note", ""))
        is_sample = "SAMPLE_5000" in note or "BOUNDED" in note
        out.append(
            {
                "source_dataset": it.get("source_dataset"),
                "phase9_0d_reported_ratio": it.get("compression_ratio"),
                "processing_scope": "BOUNDED_SAMPLE" if is_sample else "FULL_DATASET",
                "valid_equivalent_scope_ratio": not is_sample,
                "correction_note": (
                    "Phase 9.0D divided full source file bytes by 5,000-row sample Parquet bytes; invalid for full-dataset compression claims."
                    if is_sample
                    else "Full file / full 2k sample converted end-to-end; ratio is equivalent-scope."
                ),
            }
        )
    return out
