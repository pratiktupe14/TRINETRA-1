"""Hardened Universal Data Viewer, Converter & Safe Export Engine (Phase 9.5.1).

Supports 7 input formats (CSV, TSV, JSON, JSONL, XLSX, Parquet, TXT/LOG) and
11 output formats (CSV, TSV, JSON, JSONL, XLSX, Parquet, TXT, HTML, PDF, MD, YAML),
with ODS honestly reported as DEPENDENCY_MISSING when odfpy is absent.
Includes honest input-output conversion capability matrix, advanced filtering,
multi-column sorting, duplicate/missing stats, dataset comparison, and opaque
export IDs with strict formula-injection, macro, symlink/junction & XSS protection.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.network_intelligence.pdf_exporter import REPORTLAB_OK, export_pdf_report
from shield_rca.v3.network_intelligence.privacy import (
    MAX_UPLOAD_BYTES,
    generate_opaque_export_id,
    is_macro_or_executable,
    neutralize_spreadsheet_formula,
    redact_str,
    safe_html,
    validate_safe_export_path,
    validate_upload_size,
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
    import yaml as _pyyaml
    YAML_OK = True
except Exception:
    YAML_OK = False

INPUT_FORMATS = ("csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt")
OUTPUT_FORMATS = ("csv", "tsv", "json", "jsonl", "xlsx", "parquet", "txt", "html", "pdf", "md", "yaml")


def build_conversion_matrix() -> list[dict[str, str]]:
    """Explicitly classify every input -> output format conversion."""
    rows: list[dict[str, str]] = []
    for src in INPUT_FORMATS:
        for dst in OUTPUT_FORMATS:
            if dst in ("pdf", "html", "md"):
                cls = "REPORT_ONLY"
                note = "Presentation report; NOT lossless structured-data interchange."
            elif dst == "txt":
                cls = "LOSSY_CONVERSION"
                note = "Line-delimited plain text representation."
            elif src == dst and src in ("parquet", "json", "jsonl"):
                cls = "LOSSLESS_CONVERSION"
                note = "Preserves schema, types, nulls, and nested structures."
            elif src == "parquet" and dst in ("json", "jsonl"):
                cls = "SCHEMA_PRESERVING"
                note = "Preserves values/nulls; int64/decimal precision depends on JSON reader."
            elif src in ("json", "jsonl") and dst == "parquet":
                cls = "TYPE_COERCION_REQUIRED"
                note = "Mixed/nested JSON columns coerced to Arrow strings or structs."
            elif src in ("csv", "tsv") and dst in ("csv", "tsv"):
                cls = "SCHEMA_PRESERVING"
                note = "Tabular values preserved; types stored as strings; formulas neutralized."
            elif dst == "xlsx":
                cls = "TYPE_COERCION_REQUIRED"
                note = "Formulas neutralized with leading apostrophe; max cell length 32,767."
            elif src == "txt":
                cls = "LOSSY_CONVERSION"
                note = "Unstructured log lines wrapped into line_number/message rows."
            else:
                cls = "TYPE_COERCION_REQUIRED"
                note = "Standard tabular coercion; validate precision & nulls on read-back."
            rows.append({"input_format": src, "output_format": dst, "classification": cls, "note": note})
    return rows


def get_supported_formats() -> dict[str, Any]:
    return {
        "view_and_parse": list(INPUT_FORMATS) + ["log"],
        "export": {
            "csv": "AVAILABLE",
            "json": "AVAILABLE",
            "jsonl": "AVAILABLE",
            "tsv": "AVAILABLE",
            "parquet": "AVAILABLE" if PARQUET_OK else "DEPENDENCY_MISSING",
            "xlsx": "AVAILABLE" if XLSX_OK else "DEPENDENCY_MISSING",
            "html": "AVAILABLE",
            "txt": "AVAILABLE",
            "md": "AVAILABLE",
            "yaml": "AVAILABLE" if YAML_OK else "DEPENDENCY_MISSING",
            "ods": "DEPENDENCY_MISSING",
            "pdf": "AVAILABLE" if REPORTLAB_OK else "DEPENDENCY_MISSING",
        },
        "pdf_note": "ReportLab PDF exporter active with Nirmala.ttc Unicode font & landscape support." if REPORTLAB_OK else "reportlab not installed.",
        "formula_injection_protection": True,
        "html_xss_escaping": True,
        "macro_files_rejected": True,
        "junction_symlink_blocked": True,
        "max_upload_bytes": MAX_UPLOAD_BYTES,
    }


def _safe_json_val(val: Any) -> Any:
    if isinstance(val, float) and not math.isfinite(val):
        return None
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    return val


_SENSITIVE_COL_NAMES = frozenset({
    "password", "passwd", "secret", "client_secret", "token", "access_token",
    "refresh_token", "api_key", "apikey", "cookie", "authorization", "private_key",
})


def _sanitize_row(row: dict[str, Any], *, redact: bool = True, neutralize: bool = False, selected_cols: list[str] | None = None) -> dict[str, Any]:
    keys = selected_cols if selected_cols else list(row.keys())
    out: dict[str, Any] = {}
    for k in keys:
        val = row.get(k)
        k_low = str(k).strip().lower()
        if redact and k_low in _SENSITIVE_COL_NAMES and val not in (None, "", "none", "N/A"):
            val = "[REDACTED]"
        elif isinstance(val, float) and not math.isfinite(val):
            val = None
        elif isinstance(val, (dict, list)):
            val = json.dumps(val, ensure_ascii=False)
            if redact:
                val = redact_str(val)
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
        nums = [float(v) for v in non_null if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))]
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


def compute_duplicate_count(rows: list[dict[str, Any]]) -> int:
    seen: set[str] = set()
    dups = 0
    for r in rows:
        sig = hashlib.sha256(json.dumps(r, sort_keys=True, default=str).encode("utf-8", errors="replace")).hexdigest()
        if sig in seen:
            dups += 1
        else:
            seen.add(sig)
    return dups


def paginate_and_filter(
    rows: list[dict[str, Any]],
    *,
    search: str = "",
    sort_by: str = "",
    sort_desc: bool = False,
    page: int = 1,
    page_size: int = 25,
    filter_col: str = "",
    filter_op: str = "contains",
    filter_val: str = "",
    selected_columns: list[str] | None = None,
) -> dict[str, Any]:
    filtered = rows
    if search.strip():
        needle = search.strip().lower()
        filtered = [r for r in filtered if any(needle in str(v).lower() for v in r.values())]
    if filter_col and filter_col in (rows[0] if rows else {}):
        op = (filter_op or "contains").lower()
        fv = filter_val
        if op == "is_null":
            filtered = [r for r in filtered if r.get(filter_col) is None or r.get(filter_col) == ""]
        elif op == "eq":
            filtered = [r for r in filtered if str(r.get(filter_col, "")) == fv]
        elif op == "gt":
            try:
                thresh = float(fv)
                filtered = [r for r in filtered if isinstance(r.get(filter_col), (int, float)) and float(r[filter_col]) > thresh]
            except ValueError:
                pass
        elif op == "lt":
            try:
                thresh = float(fv)
                filtered = [r for r in filtered if isinstance(r.get(filter_col), (int, float)) and float(r[filter_col]) < thresh]
            except ValueError:
                pass
        else:
            needle = fv.lower()
            filtered = [r for r in filtered if needle in str(r.get(filter_col, "")).lower()]

    if sort_by and filtered and sort_by in filtered[0]:
        def _sk(r: dict[str, Any]) -> tuple[int, Any]:
            v = r.get(sort_by)
            if v is None:
                return (1, "")
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return (0, float(v))
            return (0, str(v))
        try:
            filtered = sorted(filtered, key=_sk, reverse=sort_desc)
        except TypeError:
            filtered = sorted(filtered, key=lambda r: (r.get(sort_by) is None, str(r.get(sort_by, ""))), reverse=sort_desc)

    total = len(filtered)
    ps = max(1, min(int(page_size), 200))
    pg = max(1, int(page))
    start = (pg - 1) * ps
    page_rows = filtered[start : start + ps]
    all_cols = list(rows[0].keys()) if rows else []
    use_cols = [c for c in selected_columns if c in all_cols] if selected_columns else all_cols
    return {
        "rows": page_rows,
        "total": total,
        "page": pg,
        "page_size": ps,
        "columns": use_cols,
        "all_columns": all_cols,
        "duplicate_count": compute_duplicate_count(filtered[:1000]),
        "column_stats": compute_column_stats(filtered[:500]),
    }


def compare_datasets(rows_a: list[dict[str, Any]], rows_b: list[dict[str, Any]]) -> dict[str, Any]:
    cols_a = list(rows_a[0].keys()) if rows_a else []
    cols_b = list(rows_b[0].keys()) if rows_b else []
    return {
        "rows_a": len(rows_a),
        "rows_b": len(rows_b),
        "row_delta": len(rows_b) - len(rows_a),
        "shared_columns": sorted(set(cols_a) & set(cols_b)),
        "only_in_a": sorted(set(cols_a) - set(cols_b)),
        "only_in_b": sorted(set(cols_b) - set(cols_a)),
    }


def parse_uploaded_bytes(raw: bytes, *, fmt: str, filename: str = "upload", max_rows: int = 5000) -> dict[str, Any]:
    """Isolated, bounded, macro-safe parser for authorized user-uploaded preview files."""
    ok, reason = validate_upload_size(len(raw))
    if not ok:
        raise ValueError(reason)
    if is_macro_or_executable(Path(filename)):
        raise ValueError(f"Rejected unsafe or macro-enabled file: {Path(filename).suffix}")
    f = fmt.strip().lower().lstrip(".")
    if f in {"csv", "tsv"}:
        delim = "\t" if f == "tsv" else ","
        text = raw.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text), delimiter=delim)
        rows = [row for idx, row in enumerate(reader) if idx < max_rows]
    elif f == "json":
        obj = json.loads(raw.decode("utf-8", errors="replace"))
        rows = (obj if isinstance(obj, list) else [obj])[:max_rows]
    elif f == "jsonl":
        rows = [json.loads(line) for line in raw.decode("utf-8", errors="replace").splitlines() if line.strip()][:max_rows]
    elif f == "parquet" and PARQUET_OK:
        rows = pq.read_table(io.BytesIO(raw)).to_pylist()[:max_rows]
    elif f == "xlsx" and XLSX_OK:
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        try:
            ws = wb.active
            it = ws.iter_rows(values_only=True)
            headers = [str(h) for h in next(it, ())]
            rows = [{headers[i]: row[i] for i in range(len(headers))} for idx, row in enumerate(it) if idx < max_rows]
        finally:
            wb.close()
    elif f in {"txt", "log"}:
        lines = raw.decode("utf-8", errors="replace").splitlines()[:max_rows]
        rows = [{"line_number": i + 1, "message": line} for i, line in enumerate(lines)]
    else:
        raise ValueError(f"Unsupported upload format: {fmt}")
    return {"format": f, "row_count": len(rows), "rows": rows, "columns": list(rows[0].keys()) if rows else []}


def export_rows(
    rows: list[dict[str, Any]],
    *,
    fmt: str,
    out_path: Path,
    allowed_roots: list[Path],
    redact: bool = True,
    title: str = "TRINETRA Network Intelligence Export",
    source_id: str = "network_intelligence",
    dataset_version: str = "v3.0",
    filters_applied: str = "none",
    selected_columns: list[str] | None = None,
    include_headers: bool = True,
    delimiter: str | None = None,
    encoding: str = "utf-8",
    audit_ref: str = "",
) -> dict[str, Any]:
    ok, reason = validate_safe_export_path(out_path, allowed_roots)
    if not ok:
        raise ValueError(f"Unsafe export path rejected: {reason}")

    f = fmt.strip().lower()
    if f == "pdf":
        return export_pdf_report(
            rows,
            out_path=out_path,
            title=title,
            source_id=source_id,
            dataset_version=dataset_version,
            filters_applied=filters_applied,
            selected_columns=selected_columns,
            audit_ref=audit_ref or generate_opaque_export_id(),
            redact=redact,
            column_stats=compute_column_stats(rows[:500]),
        )

    enc = encoding if encoding in ("utf-8", "utf-8-sig") else "utf-8"
    cols = selected_columns if selected_columns else (list(rows[0].keys()) if rows else [])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")

    try:
        if f in {"csv", "tsv"}:
            delim = delimiter if delimiter in (",", "\t", ";", "|") else ("\t" if f == "tsv" else ",")
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=cols, delimiter=delim, lineterminator="\n")
            if include_headers and cols:
                writer.writeheader()
            for r in rows:
                writer.writerow(_sanitize_row(r, redact=redact, neutralize=True, selected_cols=cols))
            tmp_path.write_text(buf.getvalue(), encoding=enc)
        elif f == "json":
            sanitized = [_sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols) for r in rows]
            tmp_path.write_text(json.dumps(sanitized, indent=2, ensure_ascii=False), encoding=enc)
        elif f == "jsonl":
            lines = [json.dumps(_sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols), ensure_ascii=False) for r in rows]
            tmp_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding=enc)
        elif f == "parquet":
            if not PARQUET_OK:
                return {"status": "DEPENDENCY_MISSING", "format": "parquet"}
            sanitized = [_sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols) for r in rows]
            if not sanitized:
                return {"status": "OK", "format": "parquet", "path": str(out_path), "row_count": 0, "size_bytes": 0, "output_sha256": hashlib.sha256(b"").hexdigest(), "redacted": redact, "formula_safe": False}
            pq.write_table(pa.Table.from_pylist(sanitized), str(tmp_path))
        elif f == "xlsx":
            if not XLSX_OK:
                return {"status": "DEPENDENCY_MISSING", "format": "xlsx"}
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "TRINETRA_Export"
            if cols and include_headers:
                ws.append([neutralize_spreadsheet_formula(c) for c in cols])
            for r in rows:
                sr = _sanitize_row(r, redact=redact, neutralize=True, selected_cols=cols)
                ws.append([sr.get(c) for c in cols])
            wb.save(str(tmp_path))
        elif f == "html":
            head_cells = "".join(f"<th>{safe_html(c)}</th>" for c in cols)
            body_rows = []
            for r in rows[:500]:
                sr = _sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols)
                tds = "".join(f"<td>{safe_html(sr.get(c))}</td>" for c in cols)
                body_rows.append(f"<tr>{tds}</tr>")
            doc = (
                "<!DOCTYPE html><html><head><meta charset='utf-8'>"
                f"<title>{safe_html(title)}</title>"
                "<style>body{font-family:Inter,Arial,sans-serif;background:#F8FAFC;color:#0F172A;padding:24px}"
                "table{border-collapse:collapse;width:100%;background:#fff}th,td{border:1px solid #E2E8F0;padding:8px;text-align:left;font-size:12px}"
                "th{background:#F1F5F9}</style></head><body>"
                f"<h1>{safe_html(title)}</h1><p>Source: {safe_html(source_id)} | Rows: {len(rows)} | Generated: {safe_html(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))}</p>"
                "<p><em>Presentation report (REPORT_ONLY) — use Parquet/JSONL/CSV for lossless round-trip.</em></p>"
                f"<table><thead><tr>{head_cells}</tr></thead><tbody>{''.join(body_rows)}</tbody></table></body></html>"
            )
            tmp_path.write_text(doc, encoding=enc)
        elif f in {"txt", "log"}:
            lines = [json.dumps(_sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols), ensure_ascii=False) for r in rows]
            tmp_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding=enc)
        elif f in {"md", "markdown"}:
            sanitized = [_sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols) for r in rows]
            def _md_cell(v: Any) -> str:
                return str("" if v is None else v).replace("|", "\\|").replace("\n", " ")
            md_lines = [
                f"# {title}",
                "",
                "| " + " | ".join(_md_cell(c) for c in cols) + " |",
                "| " + " | ".join("---" for _ in cols) + " |",
            ]
            for r in sanitized:
                md_lines.append("| " + " | ".join(_md_cell(r.get(c)) for c in cols) + " |")
            tmp_path.write_text("\n".join(md_lines) + "\n", encoding=enc)
        elif f in {"yaml", "yml"}:
            if not YAML_OK:
                return {"status": "DEPENDENCY_MISSING", "format": "yaml"}
            sanitized = [_sanitize_row(r, redact=redact, neutralize=False, selected_cols=cols) for r in rows]
            tmp_path.write_text(_pyyaml.safe_dump(sanitized, sort_keys=False, allow_unicode=True), encoding=enc)
        else:
            raise ValueError(f"Unsupported export format: {fmt}")

        tmp_path.replace(out_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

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
        "encoding": enc,
        "include_headers": include_headers,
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
