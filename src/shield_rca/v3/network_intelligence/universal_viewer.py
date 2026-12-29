"""Reusable Universal Data Viewer, safe conversion & formula-safe export engine (Phase 9.5).

Supported formats: CSV, JSON, JSONL, TSV, Parquet (pyarrow), XLSX (openpyxl), HTML summary, TXT/LOG.
Explicitly reports PDF as DEPENDENCY_MISSING (`reportlab` not installed).
Enforces formula-injection neutralization, path safety, redaction, SHA-256 checksums,
and round-trip fidelity verification.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.network_intelligence.privacy import (
    neutralize_spreadsheet_formula,
    redact_str,
    safe_html,
    validate_safe_export_path,
)

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    PARQUET_OK = True
except Exception:
    PARQUET_OK = False

try:
    import openpyxl
    XLSX_OK = True
except Exception:
    XLSX_OK = False

try:
    import reportlab  # noqa: F401
    PDF_OK = True
except Exception:
    PDF_OK = False


def get_supported_formats() -> dict[str, Any]:
    return {
        "view_and_parse": ["csv", "json", "jsonl", "tsv", "parquet", "xlsx", "txt", "log"],
        "export": {
            "csv": "AVAILABLE",
            "json": "AVAILABLE",
            "jsonl": "AVAILABLE",
            "tsv": "AVAILABLE",
            "parquet": "AVAILABLE" if PARQUET_OK else "DEPENDENCY_MISSING",
            "xlsx": "AVAILABLE" if XLSX_OK else "DEPENDENCY_MISSING",
            "html": "AVAILABLE",
            "txt": "AVAILABLE",
            "pdf": "AVAILABLE" if PDF_OK else "DEPENDENCY_MISSING",
        },
        "pdf_note": "reportlab is not installed in .venv; HTML summary + CSV/JSON/JSONL/TSV/Parquet/XLSX are provided instead.",
        "formula_injection_protection": True,
        "html_xss_escaping": True,
    }


def _sanitize_row(row: dict[str, Any], *, redact: bool = True, neutralize: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        val = v
        if isinstance(val, (dict, list)):
            val = json.dumps(val, ensure_ascii=False)
        elif isinstance(val, str) and redact:
            val = redact_str(val)
        if neutralize and isinstance(val, str):
            val = neutralize_spreadsheet_formula(val)
        out[str(k)] = val
    return out


def compute_column_stats(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []
    cols = list(rows[0].keys())
    stats: list[dict[str, Any]] = []
    for c in cols:
        vals = [r.get(c) for r in rows]
        nulls = sum(1 for v in vals if v is None or v == "")
        non_null = [v for v in vals if v is not None and v != ""]
        uniq = len({str(v) for v in non_null})
        nums = []
        for v in non_null:
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                nums.append(float(v))
        entry: dict[str, Any] = {
            "column": c,
            "total": len(vals),
            "null_count": nulls,
            "unique_count": uniq,
            "inferred_type": "number" if len(nums) == len(non_null) and nums else "string",
        }
        if nums:
            entry["min"] = round(min(nums), 4)
            entry["max"] = round(max(nums), 4)
            entry["avg"] = round(sum(nums) / len(nums), 4)
        stats.append(entry)
    return stats


def paginate_and_filter(
    rows: list[dict[str, Any]],
    *,
    search: str = "",
    sort_by: str = "",
    sort_desc: bool = False,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    filtered = rows
    if search.strip():
        needle = search.strip().lower()
        filtered = [r for r in rows if any(needle in str(v).lower() for v in r.values())]
    if sort_by and filtered and sort_by in filtered[0]:
        filtered = sorted(filtered, key=lambda r: (r.get(sort_by) is None, str(r.get(sort_by, ""))), reverse=sort_desc)
    total = len(filtered)
    ps = max(1, min(int(page_size), 200))
    pg = max(1, int(page))
    start = (pg - 1) * ps
    page_rows = filtered[start : start + ps]
    return {
        "rows": page_rows,
        "total": total,
        "page": pg,
        "page_size": ps,
        "columns": list(rows[0].keys()) if rows else [],
        "column_stats": compute_column_stats(filtered[:500]),
    }


def export_rows(
    rows: list[dict[str, Any]],
    *,
    fmt: str,
    out_path: Path,
    allowed_roots: list[Path],
    redact: bool = True,
    title: str = "TRINETRA Network Intelligence Export",
) -> dict[str, Any]:
    ok, reason = validate_safe_export_path(out_path, allowed_roots)
    if not ok:
        raise ValueError(f"Unsafe export path rejected: {reason}")

    f = fmt.strip().lower()
    if f == "pdf" and not PDF_OK:
        return {"status": "DEPENDENCY_MISSING", "format": "pdf", "note": "reportlab is not installed."}

    cols = list(rows[0].keys()) if rows else []
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")

    if f in {"csv", "tsv"}:
        delim = "\t" if f == "tsv" else ","
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=cols, delimiter=delim, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow(_sanitize_row(r, redact=redact, neutralize=True))
        tmp_path.write_text(buf.getvalue(), encoding="utf-8")
    elif f == "json":
        sanitized = [_sanitize_row(r, redact=redact, neutralize=False) for r in rows]
        tmp_path.write_text(json.dumps(sanitized, indent=2, ensure_ascii=False), encoding="utf-8")
    elif f == "jsonl":
        lines = [json.dumps(_sanitize_row(r, redact=redact, neutralize=False), ensure_ascii=False) for r in rows]
        tmp_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    elif f == "parquet":
        if not PARQUET_OK:
            return {"status": "DEPENDENCY_MISSING", "format": "parquet"}
        sanitized = [_sanitize_row(r, redact=redact, neutralize=False) for r in rows]
        pq.write_table(pa.Table.from_pylist(sanitized), str(tmp_path))
    elif f == "xlsx":
        if not XLSX_OK:
            return {"status": "DEPENDENCY_MISSING", "format": "xlsx"}
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "TRINETRA_Export"
        if cols:
            ws.append([neutralize_spreadsheet_formula(c) for c in cols])
            for r in rows:
                sr = _sanitize_row(r, redact=redact, neutralize=True)
                ws.append([sr.get(c) for c in cols])
        wb.save(str(tmp_path))
    elif f == "html":
        head_cells = "".join(f"<th>{safe_html(c)}</th>" for c in cols)
        body_rows = []
        for r in rows[:500]:
            sr = _sanitize_row(r, redact=redact, neutralize=False)
            tds = "".join(f"<td>{safe_html(sr.get(c))}</td>" for c in cols)
            body_rows.append(f"<tr>{tds}</tr>")
        doc = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{safe_html(title)}</title>"
            "<style>body{font-family:Inter,Arial,sans-serif;background:#F8FAFC;color:#0F172A;padding:24px}"
            "table{border-collapse:collapse;width:100%;background:#fff}th,td{border:1px solid #E2E8F0;padding:8px;text-align:left;font-size:12px}"
            "th{background:#F1F5F9}</style></head><body>"
            f"<h1>{safe_html(title)}</h1><p>Rows: {len(rows)} | Generated: {safe_html(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))}</p>"
            f"<table><thead><tr>{head_cells}</tr></thead><tbody>{''.join(body_rows)}</tbody></table></body></html>"
        )
        tmp_path.write_text(doc, encoding="utf-8")
    elif f in {"txt", "log"}:
        lines = [json.dumps(_sanitize_row(r, redact=redact, neutralize=False), ensure_ascii=False) for r in rows]
        tmp_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    else:
        raise ValueError(f"Unsupported export format: {fmt}")

    tmp_path.replace(out_path)
    raw = out_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    return {
        "status": "OK",
        "format": f,
        "path": str(out_path),
        "row_count": len(rows),
        "size_bytes": len(raw),
        "output_sha256": sha,
        "redacted": redact,
        "formula_safe": f in {"csv", "tsv", "xlsx"},
    }


def read_back_for_fidelity(path: Path, fmt: str) -> list[dict[str, Any]]:
    f = fmt.strip().lower()
    if f in {"csv", "tsv"}:
        delim = "\t" if f == "tsv" else ","
        with path.open("r", encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh, delimiter=delim))
    if f == "json":
        return json.loads(path.read_text(encoding="utf-8"))
    if f == "jsonl":
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if f == "parquet" and PARQUET_OK:
        return pq.read_table(str(path)).to_pylist()
    if f == "xlsx" and XLSX_OK:
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            ws = wb.active
            it = ws.iter_rows(values_only=True)
            headers = [str(h) for h in next(it, ())]
            return [{headers[i]: row[i] for i in range(len(headers))} for row in it]
        finally:
            wb.close()
    return []
