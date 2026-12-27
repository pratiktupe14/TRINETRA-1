"""Shared offline report export helpers (JSON, CSV, Markdown, minimal valid PDF)."""

from __future__ import annotations

import csv
import io
import json
from typing import Any


def _escape_pdf_str(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .encode("latin-1", errors="replace")
        .decode("latin-1")
    )


def text_to_minimal_pdf(title: str, body: str) -> bytes:
    """Generate a valid single/multi-page PDF document purely in Python."""
    raw_lines: list[str] = [title, "=" * min(len(title), 78), ""]
    for line in body.splitlines():
        if len(line) <= 95:
            raw_lines.append(line)
        else:
            for idx in range(0, len(line), 95):
                raw_lines.append(line[idx : idx + 95])

    lines_per_page = 48
    pages_lines = [
        raw_lines[i : i + lines_per_page]
        for i in range(0, max(len(raw_lines), 1), lines_per_page)
    ]

    objects: list[str] = []
    page_obj_ids: list[tuple[int, int, str]] = []
    next_id = 4

    for p_lines in pages_lines:
        ops = ["BT", "/F1 9 Tf", "45 755 Td", "14 TL"]
        for l_idx, txt in enumerate(p_lines):
            escaped = _escape_pdf_str(txt)
            if l_idx == 0:
                ops.append(f"({escaped}) Tj")
            else:
                ops.append(f"T* ({escaped}) Tj")
        ops.append("ET")
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_obj_ids.append((page_id, content_id, "\n".join(ops)))

    kids_ref = " ".join(f"{pid} 0 R" for pid, _, _ in page_obj_ids)
    objects.append("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [ {kids_ref} ] /Count {len(page_obj_ids)} >>\nendobj\n")
    objects.append("3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n")

    for pid, cid, stream_str in page_obj_ids:
        objects.append(
            f"{pid} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>\nendobj\n"
        )
        stream_bytes = stream_str.encode("latin-1", errors="replace")
        objects.append(
            f"{cid} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n{stream_str}\nendstream\nendobj\n"
        )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj.encode("latin-1", errors="replace"))

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def rows_to_csv(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    out_io = io.StringIO()
    keys = sorted({k for r in rows if isinstance(r, dict) for k in r.keys()})
    writer = csv.DictWriter(out_io, fieldnames=keys)
    writer.writeheader()
    for r in rows:
        if isinstance(r, dict):
            writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in r.items()})
    return out_io.getvalue()
