"""Build TRINETRA v1.0 PDF report (with charts), DOCX report, and SHA-256 Artifact Manifest."""

from __future__ import annotations

import hashlib
import json
import textwrap
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

REPO = Path(__file__).resolve().parents[1]

DELIVERABLES = [
    "TRINETRA_V1_COMPLETE_PROJECT_REPORT.md",
    "TRINETRA_V1_COMPLETE_PROJECT_REPORT.pdf",
    "TRINETRA_V1_COMPLETE_PROJECT_REPORT.docx",
    "TRINETRA_V1_TECHNICAL_ARCHITECTURE.md",
    "TRINETRA_V1_WORLD_MODEL_RESEARCH.md",
    "TRINETRA_V1_AI_AGENTS_DOCUMENTATION.md",
    "TRINETRA_V1_SECURITY_CAPABILITY_MATRIX.csv",
    "TRINETRA_V1_DATASET_AND_TRAINING_REPORT.md",
    "TRINETRA_V1_FRONTEND_GUIDE.md",
    "TRINETRA_V1_DEPLOYMENT_GUIDE.md",
    "TRINETRA_V1_RESEARCH_PAPER.md",
    "TRINETRA_V1_SIH_PRESENTATION.md",
    "TRINETRA_V1_DEMONSTRATION_SCRIPT.md",
    "TRINETRA_V1_TECHNICAL_JUDGE_QA.md",
    "TRINETRA_V1_FINAL_TEST_REPORT.md",
    "TRINETRA_V1_ARTIFACT_MANIFEST.json",
    "TRINETRA_V1_LIMITATIONS_AND_FUTURE_SCOPE.md",
    "TRINETRA_V1_RELEASE_NOTES.md",
    "TRINETRA_PHASE6_9_3_COMPLETION_REPORT.md",
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_pdf(md_path: Path, pdf_path: Path, chart_dir: Path) -> int:
    raw_lines = md_path.read_text(encoding="utf-8").splitlines()
    wrapped_lines: list[tuple[str, bool]] = []
    for line in raw_lines:
        stripped = line.rstrip()
        if not stripped:
            wrapped_lines.append(("", False))
            continue
        is_heading = stripped.startswith("#")
        clean = stripped.lstrip("#").strip() if is_heading else stripped
        width = 78 if is_heading else 94
        for w in textwrap.wrap(clean, width=width, replace_whitespace=False) or [""]:
            wrapped_lines.append((w, is_heading))

    pages_lines: list[list[tuple[str, bool]]] = []
    per_page = 46
    for i in range(0, len(wrapped_lines), per_page):
        pages_lines.append(wrapped_lines[i : i + per_page])

    with PdfPages(pdf_path) as pdf:
        for p_idx, chunk in enumerate(pages_lines, start=1):
            fig = plt.figure(figsize=(8.27, 11.69))
            ax = fig.add_axes([0.07, 0.06, 0.86, 0.88])
            ax.axis("off")
            y = 0.98
            for text, is_hd in chunk:
                ax.text(
                    0.0,
                    y,
                    text,
                    fontsize=11.5 if is_hd else 8.8,
                    fontweight="bold" if is_hd else "normal",
                    fontfamily="DejaVu Sans" if is_hd else "DejaVu Sans Mono",
                    color="#0f172a" if is_hd else "#1e293b",
                    va="top",
                    transform=ax.transAxes,
                )
                y -= 0.025 if is_hd else 0.0205
            fig.text(0.5, 0.025, f"TRINETRA v1.0 Complete Project Report | Page {p_idx}", ha="center", fontsize=8, color="#64748b")
            pdf.savefig(fig)
            plt.close(fig)

        for img_name, caption in [
            ("01_six_controlled_demos_latency.png", "Empirical Chart 1: Six Controlled v1.0 Demonstrations Latency (ms, SAFE_MODE=True)"),
            ("02_candidate_g_discrimination_and_ece.png", "Empirical Chart 2: Candidate G Multi-Domain Discrimination & Calibration"),
        ]:
            img_p = chart_dir / img_name
            if img_p.is_file():
                fig = plt.figure(figsize=(8.27, 5.6))
                ax = fig.add_axes([0.05, 0.12, 0.90, 0.78])
                ax.imshow(plt.imread(str(img_p)))
                ax.axis("off")
                fig.suptitle(caption, fontsize=11, fontweight="bold", y=0.95)
                pdf.savefig(fig)
                plt.close(fig)

    return len(pages_lines) + 2


def build_docx(md_path: Path, docx_path: Path) -> int:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    paragraphs_xml: list[str] = []
    for raw in lines:
        s = raw.strip()
        if not s:
            paragraphs_xml.append("<w:p/>")
            continue
        is_h1 = s.startswith("# ")
        is_h2 = s.startswith("## ") or s.startswith("### ")
        txt = escape(s.lstrip("#").strip() if (is_h1 or is_h2) else s)
        sz = "32" if is_h1 else ("24" if is_h2 else "20")
        bold = "<w:b/>" if (is_h1 or is_h2) else ""
        paragraphs_xml.append(
            f'<w:p><w:r><w:rPr>{bold}<w:sz w:val="{sz}"/></w:rPr>'
            f'<w:t xml:space="preserve">{txt}</w:t></w:r></w:p>'
        )

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(paragraphs_xml)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
        "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(docx_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/document.xml", doc_xml)
    return len(lines)


def build_manifest(manifest_path: Path) -> dict:
    gates_692 = json.loads((REPO / "TRINETRA_PHASE6_9_2_ACCEPTANCE_GATES.json").read_text(encoding="utf-8"))
    demos_693 = json.loads((REPO / "TRINETRA_V1_DEMO_RESULTS.json").read_text(encoding="utf-8"))

    deliverable_entries = []
    for name in DELIVERABLES:
        p = REPO / name
        if p.is_file():
            deliverable_entries.append({
                "file": name,
                "size_bytes": p.stat().st_size,
                "sha256": _sha256(p),
            })

    chart_entries = []
    chart_dir = REPO / "artifacts" / "phase6_9_3_charts"
    if chart_dir.is_dir():
        for c in sorted(chart_dir.iterdir()):
            if c.is_file():
                chart_entries.append({
                    "file": f"artifacts/phase6_9_3_charts/{c.name}",
                    "size_bytes": c.stat().st_size,
                    "sha256": _sha256(c),
                })

    protected_rel = [
        "artifacts/world_model/best_model.pt",
        "artifacts/world_model/state_scaler.joblib",
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt",
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib",
        "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt",
        "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt",
        "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt",
        "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt",
        "artifacts/incidents/cyberheal.db",
    ]
    protected_hashes = {rel: _sha256(REPO / rel) for rel in protected_rel if (REPO / rel).is_file()}

    data = {
        "release": "TRINETRA v1.0",
        "phase": "6.9.3",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "release_classification": "READY WITH DOCUMENTED LIMITATIONS",
        "safe_mode_enforced": True,
        "phase_6_9_2_gates": gates_692.get("acceptance_status"),
        "protected_assets_sha256": protected_hashes,
        "demos_summary": {
            "total": demos_693.get("demos_total"),
            "passed": demos_693.get("demos_passed"),
        },
        "api_inventory": demos_693.get("api_inventory"),
        "model_registry": demos_693.get("model_registry"),
        "deliverables_count": len(deliverable_entries),
        "deliverables": deliverable_entries,
        "charts": chart_entries,
    }
    manifest_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def main() -> None:
    md_path = REPO / "TRINETRA_V1_COMPLETE_PROJECT_REPORT.md"
    pdf_path = REPO / "TRINETRA_V1_COMPLETE_PROJECT_REPORT.pdf"
    docx_path = REPO / "TRINETRA_V1_COMPLETE_PROJECT_REPORT.docx"
    manifest_path = REPO / "TRINETRA_V1_ARTIFACT_MANIFEST.json"
    chart_dir = REPO / "artifacts" / "phase6_9_3_charts"

    pages = build_pdf(md_path, pdf_path, chart_dir)
    paras = build_docx(md_path, docx_path)
    # Build manifest last (once completion report is also on disk if run after)
    manifest = build_manifest(manifest_path)
    print(json.dumps({
        "pdf_pages": pages,
        "pdf_bytes": pdf_path.stat().st_size,
        "docx_paragraphs": paras,
        "docx_bytes": docx_path.stat().st_size,
        "manifest_deliverables": manifest["deliverables_count"],
    }, indent=2))


if __name__ == "__main__":
    main()
