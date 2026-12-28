"""Dedicated relation-preserving security knowledge adapters (Phase 9.0E).

All adapters:
- Treat all input archives, XML, JSON, and CSV as untrusted data (NEVER execute).
- Validate source files and every archive member name before reading.
- Preserve original source identifiers, ontology URIs, predicates, and conflicting values.
- Distinguish missing values (None) from explicit False values.
- Return typed entity/relationship/advisory lists + actual `source_bytes_consumed` for
  honest equivalent-scope compression benchmarking.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from shield_rca.v3.data_engineering.security import (
    check_html_disguised_file,
    validate_archive_member_name,
    validate_source_file,
)


def _det_id(*parts: str) -> str:
    h = hashlib.sha256("|".join(parts).encode("utf-8", errors="replace")).hexdigest()[:16]
    return h


def _safe_float(val: Any) -> float | None:
    if val is None or (isinstance(val, str) and not val.strip()):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _safe_str(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def normalize_d3fend(
    mappings_csv: Path,
    ontology_csv: Path | None = None,
    *,
    max_rows: int | None = None,
    ontology_version: str = "d3fend-local",
) -> dict[str, Any]:
    """Relation-preserving MITRE D3FEND normalizer (fixes Phase 9.0D lossy 3-column projection).

    Produces separate normalized `entities` and `relationships` tables preserving:
    - All defensive tactics, techniques, artifacts, and offensive tactics/artifacts/techniques
    - Full ontology URIs as deterministic entity identifiers (distinct entities with same label kept!)
    - Explicit ontology predicates (`def_tactic_rel`, `def_artifact_rel`, `off_artifact_rel`, `off_tactic_rel`)
    """
    validate_source_file(mappings_csv)
    entities_by_id: dict[str, dict[str, Any]] = {}
    relationships: list[dict[str, Any]] = []
    bytes_consumed = 0
    input_rows = 0

    def add_entity(eid: str | None, etype: str, label: str | None, desc: str | None = None, def_tech_id: str | None = None, ns: str = "d3f", sref: str = "") -> None:
        if not eid:
            return
        if eid not in entities_by_id:
            entities_by_id[eid] = {
                "entity_id": eid,
                "entity_type": etype,
                "entity_label": label or eid,
                "entity_description": desc,
                "def_tech_id": def_tech_id,
                "ontology_namespace": ns,
                "ontology_version": ontology_version,
                "source_ref": sref,
                "source_dataset": "ti_mitre_d3fend",
            }
        elif desc and not entities_by_id[eid].get("entity_description"):
            entities_by_id[eid]["entity_description"] = desc
        elif def_tech_id and not entities_by_id[eid].get("def_tech_id"):
            entities_by_id[eid]["def_tech_id"] = def_tech_id

    # Optional enrichment from d3fend.csv (190 definitions with official D3-* IDs)
    if ontology_csv and ontology_csv.exists():
        validate_source_file(ontology_csv)
        with open(ontology_csv, "r", encoding="utf-8", errors="replace", newline="") as f:
            hdr_line = f.readline()
            bytes_consumed += len(hdr_line.encode("utf-8", errors="replace"))
            f.seek(0)
            for idx, r in enumerate(csv.DictReader(f), start=1):
                raw_id = _safe_str(r.get("ID"))
                tech_lbl = _safe_str(r.get("D3FEND Technique"))
                tactic_lbl = _safe_str(r.get("D3FEND Tactic"))
                defn = _safe_str(r.get("Definition"))
                if raw_id:
                    add_entity(
                        f"d3f:{raw_id}",
                        "defensive_technique",
                        tech_lbl or raw_id,
                        desc=defn,
                        def_tech_id=raw_id,
                        ns="d3fend_catalog",
                        sref=f"d3fend.csv#row={idx}",
                    )
                if tactic_lbl:
                    add_entity(
                        f"d3f:tactic:{tactic_lbl.lower().replace(' ', '_')}",
                        "defensive_tactic",
                        tactic_lbl,
                        ns="d3fend_catalog",
                        sref=f"d3fend.csv#row={idx}",
                    )
        bytes_consumed += ontology_csv.stat().st_size

    def add_rel(src: str | None, pred: str | None, tgt: str | None, rtype: str, sref: str) -> None:
        if not (src and pred and tgt):
            return
        rid = f"rel_{_det_id(src, pred, tgt, rtype)}"
        relationships.append(
            {
                "relationship_id": rid,
                "source_entity_id": src,
                "predicate": pred,
                "target_entity_id": tgt,
                "relationship_type": rtype,
                "source_ref": sref,
                "ontology_version": ontology_version,
                "evidence_provenance": "d3fend-full-mappings.csv",
                "source_dataset": "ti_mitre_d3fend",
            }
        )

    with open(mappings_csv, "r", encoding="utf-8", errors="replace", newline="") as f:
        header = f.readline()
        bytes_consumed += len(header.encode("utf-8", errors="replace"))
        fieldnames = next(csv.reader([header]))
        for idx, line in enumerate(f, start=1):
            if max_rows is not None and idx > max_rows:
                break
            bytes_consumed += len(line.encode("utf-8", errors="replace"))
            vals = next(csv.reader([line]), [])
            r = {fieldnames[i]: vals[i] if i < len(vals) else "" for i in range(len(fieldnames))}
            input_rows += 1
            sref = f"d3fend-full-mappings.csv#row={idx}"

            dt_uri = _safe_str(r.get("def_tactic")) or (_safe_str(r.get("def_tactic_label")) and f"d3f:tactic:{r['def_tactic_label']}")
            dtech_uri = _safe_str(r.get("def_tech"))
            dart_uri = _safe_str(r.get("def_artifact"))
            oart_uri = _safe_str(r.get("off_artifact"))
            otech_uri = _safe_str(r.get("off_tech"))
            otech_id = _safe_str(r.get("off_tech_id"))
            otactic_uri = _safe_str(r.get("off_tactic"))

            add_entity(dt_uri, "defensive_tactic", _safe_str(r.get("def_tactic_label")), ns="d3fend_ontology", sref=sref)
            add_entity(dtech_uri, "defensive_technique", _safe_str(r.get("def_tech_label")), ns="d3fend_ontology", sref=sref)
            add_entity(dart_uri, "defensive_artifact", _safe_str(r.get("def_artifact_label")), ns="d3fend_ontology", sref=sref)
            add_entity(oart_uri, "offensive_artifact", _safe_str(r.get("off_artifact_label")), ns="d3fend_ontology", sref=sref)
            add_entity(otech_uri, "offensive_technique", _safe_str(r.get("off_tech_label")), def_tech_id=otech_id, ns="attack_ontology", sref=sref)
            add_entity(otactic_uri, "offensive_tactic", _safe_str(r.get("off_tactic_label")), ns="attack_ontology", sref=sref)

            add_rel(dtech_uri, _safe_str(r.get("def_tactic_rel")) or _safe_str(r.get("def_tactic_rel_label")), dt_uri, "def_tech_to_tactic", sref)
            add_rel(dtech_uri, _safe_str(r.get("def_artifact_rel")) or _safe_str(r.get("def_artifact_rel_label")), dart_uri, "def_tech_to_artifact", sref)
            add_rel(otech_uri, _safe_str(r.get("off_artifact_rel")) or _safe_str(r.get("off_artifact_rel_label")), oart_uri, "off_tech_to_artifact", sref)
            add_rel(otech_uri, _safe_str(r.get("off_tactic_rel")) or _safe_str(r.get("off_tactic_rel_label")), otactic_uri, "off_tech_to_tactic", sref)
            if dart_uri and oart_uri:
                add_rel(dart_uri, "d3f:counters_or_maps_artifact", oart_uri, "artifact_bridge", sref)

    return {
        "source_bytes_consumed": bytes_consumed,
        "input_rows": input_rows,
        "entities": list(entities_by_id.values()),
        "relationships": relationships,
    }


def normalize_mitre_attack_stix(
    json_path: Path,
    *,
    attack_domain: str,
    max_objects: int | None = None,
) -> dict[str, Any]:
    """Normalize MITRE ATT&CK STIX JSON keeping Enterprise/Mobile/ICS domains distinguishable."""
    validate_source_file(json_path)
    src_bytes = json_path.stat().st_size
    doc = json.loads(json_path.read_text(encoding="utf-8", errors="replace"))
    objs = doc.get("objects", [])
    if max_objects is not None:
        objs = objs[:max_objects]

    entities: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []
    entity_types = {"attack-pattern", "course-of-action", "x-mitre-tactic", "intrusion-set", "malware", "tool", "x-mitre-data-component", "x-mitre-detection-strategy", "x-mitre-analytic", "x-mitre-asset"}

    for o in objs:
        otype = _safe_str(o.get("type")) or "unknown"
        stix_id = _safe_str(o.get("id"))
        if not stix_id:
            continue
        ver = _safe_str(o.get("x_mitre_version")) or _safe_str(doc.get("spec_version")) or "unknown"
        revoked = bool(o.get("revoked", False)) if "revoked" in o else None
        deprecated = bool(o.get("x_mitre_deprecated", False)) if "x_mitre_deprecated" in o else None

        if otype == "relationship":
            relationships.append(
                {
                    "stix_id": stix_id,
                    "source_ref": _safe_str(o.get("source_ref")),
                    "relationship_type": _safe_str(o.get("relationship_type")),
                    "target_ref": _safe_str(o.get("target_ref")),
                    "attack_domain": attack_domain.upper(),
                    "revoked": revoked,
                    "deprecated": deprecated,
                    "source_version": ver,
                    "source_dataset": f"ti_mitre_attack_{attack_domain.lower()}",
                }
            )
        elif otype in entity_types:
            ext_id = None
            for ref in o.get("external_references") or []:
                if ref.get("external_id"):
                    ext_id = _safe_str(ref.get("external_id"))
                    break
            entities.append(
                {
                    "stix_id": stix_id,
                    "external_id": ext_id,
                    "entity_type": otype,
                    "attack_domain": attack_domain.upper(),
                    "name": _safe_str(o.get("name")) or stix_id,
                    "description": (_safe_str(o.get("description")) or "")[:500] or None,
                    "is_subtechnique": bool(o.get("x_mitre_is_subtechnique", False)) if otype == "attack-pattern" else None,
                    "revoked": revoked,
                    "deprecated": deprecated,
                    "source_version": ver,
                    "source_dataset": f"ti_mitre_attack_{attack_domain.lower()}",
                }
            )

    return {
        "source_bytes_consumed": src_bytes,
        "input_rows": len(objs),
        "entities": entities,
        "relationships": relationships,
    }


def normalize_mitre_cwe_zip(zip_path: Path, *, max_items: int | None = None) -> dict[str, Any]:
    """Stream MITRE CWE XML from validated ZIP archive without extracting to disk."""
    validate_source_file(zip_path)
    weaknesses: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []
    bytes_consumed = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            return {"source_bytes_consumed": 0, "input_rows": 0, "weaknesses": [], "relationships": []}
        member = validate_archive_member_name(xml_names[0])
        raw = zf.read(member)
        bytes_consumed = len(raw)
        root = ET.fromstring(raw)
        ns = {"cwe": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
        cat_ver = root.attrib.get("Version", "unknown")
        tag_w = f"{{{ns['cwe']}}}Weakness" if ns else "Weakness"
        tag_d = f"{{{ns['cwe']}}}Description" if ns else "Description"
        tag_rw = f"{{{ns['cwe']}}}Related_Weakness" if ns else "Related_Weakness"

        for idx, el in enumerate(root.iter(tag_w), start=1):
            if max_items is not None and idx > max_items:
                break
            wid = f"CWE-{el.attrib.get('ID', '')}"
            d_el = el.find(tag_d)
            weaknesses.append(
                {
                    "cwe_id": wid,
                    "name": el.attrib.get("Name", wid),
                    "abstraction": el.attrib.get("Abstraction", "Unknown"),
                    "status": el.attrib.get("Status"),
                    "description": (d_el.text or "").strip()[:500] if d_el is not None and d_el.text else None,
                    "platforms": None,
                    "catalog_version": cat_ver,
                    "source_dataset": "vuln_mitre_cwe",
                }
            )
            for rw in el.iter(tag_rw):
                tgt = f"CWE-{rw.attrib.get('CWE_ID', '')}"
                nature = rw.attrib.get("Nature", "RelatedTo")
                view_id = rw.attrib.get("View_ID")
                relationships.append(
                    {
                        "relationship_id": f"cwerel_{_det_id(wid, nature, tgt, str(view_id))}",
                        "source_cwe_id": wid,
                        "nature": nature,
                        "target_cwe_id": tgt,
                        "view_id": view_id,
                        "source_dataset": "vuln_mitre_cwe",
                    }
                )

    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(weaknesses), "weaknesses": weaknesses, "relationships": relationships}


def normalize_mitre_capec_zip(zip_path: Path, *, max_items: int | None = None) -> dict[str, Any]:
    """Stream MITRE CAPEC XML from validated ZIP preserving parent-child & CWE links."""
    validate_source_file(zip_path)
    patterns: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []
    bytes_consumed = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            return {"source_bytes_consumed": 0, "input_rows": 0, "patterns": [], "relationships": []}
        member = validate_archive_member_name(xml_names[0])
        raw = zf.read(member)
        bytes_consumed = len(raw)
        root = ET.fromstring(raw)
        ns_uri = root.tag.split("}")[0].strip("{") if "}" in root.tag else ""
        cat_ver = root.attrib.get("Version", "unknown")
        t = lambda name: f"{{{ns_uri}}}{name}" if ns_uri else name

        for idx, el in enumerate(root.iter(t("Attack_Pattern")), start=1):
            if max_items is not None and idx > max_items:
                break
            cid = f"CAPEC-{el.attrib.get('ID', '')}"
            d_el = el.find(t("Description"))
            cwes = [f"CWE-{rw.attrib.get('CWE_ID', '')}" for rw in el.iter(t("Related_Weakness")) if rw.attrib.get("CWE_ID")]
            patterns.append(
                {
                    "capec_id": cid,
                    "name": el.attrib.get("Name", cid),
                    "abstraction": el.attrib.get("Abstraction"),
                    "status": el.attrib.get("Status"),
                    "description": ("".join(d_el.itertext()).strip()[:500] if d_el is not None else None),
                    "related_cwes": ",".join(sorted(set(cwes))) or None,
                    "catalog_version": cat_ver,
                    "source_dataset": "ti_mitre_capec",
                }
            )
            for cwe in set(cwes):
                relationships.append({"relationship_id": f"caprel_{_det_id(cid, 'maps_to_cwe', cwe)}", "source_id": cid, "predicate": "maps_to_cwe", "target_id": cwe, "target_type": "CWE", "source_dataset": "ti_mitre_capec"})
            for rap in el.iter(t("Related_Attack_Pattern")):
                tgt = f"CAPEC-{rap.attrib.get('CAPEC_ID', '')}"
                pred = rap.attrib.get("Nature", "RelatedTo")
                relationships.append({"relationship_id": f"caprel_{_det_id(cid, pred, tgt)}", "source_id": cid, "predicate": pred, "target_id": tgt, "target_type": "CAPEC", "source_dataset": "ti_mitre_capec"})

    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(patterns), "patterns": patterns, "relationships": relationships}


def normalize_nvd_zip(zip_path: Path, *, max_items: int | None = None) -> dict[str, Any]:
    """Normalize NIST NVD CVE 2.0 preserving ALL CVSS assessments (no silent conflict collapse)."""
    validate_source_file(zip_path)
    vulns: list[dict[str, Any]] = []
    assessments: list[dict[str, Any]] = []
    bytes_consumed = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        jnames = [n for n in zf.namelist() if n.lower().endswith(".json")]
        if not jnames:
            return {"source_bytes_consumed": 0, "input_rows": 0, "vulnerabilities": [], "assessments": []}
        member = validate_archive_member_name(jnames[0])
        raw = zf.read(member)
        bytes_consumed = len(raw)
        doc = json.loads(raw.decode("utf-8", errors="replace"))
        items = doc.get("vulnerabilities", [])
        if max_items is not None:
            items = items[:max_items]
        for entry in items:
            cve = entry.get("cve", {})
            cid = _safe_str(cve.get("id"))
            if not cid:
                continue
            cwes = []
            for w in cve.get("weaknesses") or []:
                for d in w.get("description") or []:
                    val = _safe_str(d.get("value"))
                    if val:
                        cwes.append(val)
            m_count = 0
            for mkey, mlist in (cve.get("metrics") or {}).items():
                for m in mlist or []:
                    cvss = m.get("cvssData") or {}
                    src = _safe_str(m.get("source")) or "unknown"
                    atype = _safe_str(m.get("type"))
                    ver = _safe_str(cvss.get("version")) or mkey
                    aid = f"asmt_{_det_id(cid, ver, src, str(atype), str(cvss.get('vectorString')))}"
                    assessments.append(
                        {
                            "assessment_id": aid,
                            "cve_id": cid,
                            "cvss_version": ver,
                            "assessment_type": atype,
                            "source": src,
                            "base_score": _safe_float(cvss.get("baseScore")),
                            "base_severity": _safe_str(cvss.get("baseSeverity") or m.get("baseSeverity")),
                            "vector_string": _safe_str(cvss.get("vectorString")),
                            "source_dataset": "vuln_nvd",
                        }
                    )
                    m_count += 1
            vulns.append(
                {
                    "cve_id": cid,
                    "source_identifier": _safe_str(cve.get("sourceIdentifier")),
                    "published_at": _safe_str(cve.get("published")),
                    "modified_at": _safe_str(cve.get("lastModified")),
                    "vuln_status": _safe_str(cve.get("vulnStatus")) or "Unknown",
                    "cwe_ids": ",".join(sorted(set(cwes))) or None,
                    "cpe_count": sum(len(cfg.get("nodes") or []) for cfg in (cve.get("configurations") or [])),
                    "reference_count": len(cve.get("references") or []),
                    "assessment_count": m_count,
                    "source_dataset": "vuln_nvd",
                }
            )
    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(vulns), "vulnerabilities": vulns, "assessments": assessments}


def normalize_osv_zip(zip_path: Path, *, ecosystem: str, max_items: int = 500) -> dict[str, Any]:
    """Stream bounded sample of OSV PyPI/npm JSON advisories from validated ZIP."""
    validate_source_file(zip_path)
    vulns: list[dict[str, Any]] = []
    affected_pkgs: list[dict[str, Any]] = []
    bytes_consumed = 0
    ds_id = f"vuln_osv_{ecosystem.lower()}"
    with zipfile.ZipFile(zip_path, "r") as zf:
        jnames = [n for n in zf.namelist() if n.lower().endswith(".json")][:max_items]
        for nm in jnames:
            member = validate_archive_member_name(nm)
            raw = zf.read(member)
            bytes_consumed += len(raw)
            obj = json.loads(raw.decode("utf-8", errors="replace"))
            oid = _safe_str(obj.get("id"))
            if not oid:
                continue
            vulns.append(
                {
                    "osv_id": oid,
                    "ecosystem": ecosystem,
                    "aliases": ",".join(obj.get("aliases") or []) or None,
                    "published_at": _safe_str(obj.get("published")),
                    "modified_at": _safe_str(obj.get("modified")),
                    "withdrawn_at": _safe_str(obj.get("withdrawn")),
                    "summary": (_safe_str(obj.get("summary")) or "")[:300] or None,
                    "schema_version": _safe_str(obj.get("schema_version")),
                    "source_dataset": ds_id,
                }
            )
            for af in obj.get("affected") or []:
                pkg = af.get("package") or {}
                pname = _safe_str(pkg.get("name")) or "unknown"
                eco = _safe_str(pkg.get("ecosystem")) or ecosystem
                for rg in af.get("ranges") or []:
                    rtype = _safe_str(rg.get("type"))
                    intro = None
                    fixed = None
                    for ev in rg.get("events") or []:
                        if "introduced" in ev and intro is None:
                            intro = _safe_str(ev.get("introduced"))
                        if "fixed" in ev and fixed is None:
                            fixed = _safe_str(ev.get("fixed"))
                    affected_pkgs.append(
                        {
                            "record_id": f"osva_{_det_id(oid, eco, pname, str(rtype), str(intro), str(fixed))}",
                            "osv_id": oid,
                            "ecosystem": eco,
                            "package_name": pname,
                            "range_type": rtype,
                            "introduced_version": intro,
                            "fixed_version": fixed,
                            "source_dataset": ds_id,
                        }
                    )
    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(vulns), "vulnerabilities": vulns, "affected_packages": affected_pkgs}


def normalize_cisa_kev_csv(csv_path: Path) -> dict[str, Any]:
    validate_source_file(csv_path)
    if check_html_disguised_file(csv_path):
        raise ValueError("HTML document disguised as CSV")
    entries: list[dict[str, Any]] = []
    with open(csv_path, "r", encoding="utf-8", errors="replace", newline="") as f:
        for r in csv.DictReader(f):
            cid = _safe_str(r.get("cveID"))
            if not cid:
                continue
            entries.append(
                {
                    "cve_id": cid,
                    "vendor_project": _safe_str(r.get("vendorProject")),
                    "product": _safe_str(r.get("product")),
                    "vulnerability_name": _safe_str(r.get("vulnerabilityName")),
                    "date_added": _safe_str(r.get("dateAdded")),
                    "due_date": _safe_str(r.get("dueDate")),
                    "required_action": _safe_str(r.get("requiredAction")),
                    "known_ransomware_use": _safe_str(r.get("knownRansomwareCampaignUse")),
                    "cwes": _safe_str(r.get("cwes")),
                    "notes": (_safe_str(r.get("notes")) or "")[:300] or None,
                    "source_dataset": "vuln_cisa_kev",
                }
            )
    return {"source_bytes_consumed": csv_path.stat().st_size, "input_rows": len(entries), "entries": entries}


def normalize_first_epss_gz(gz_path: Path, *, max_rows: int | None = 5000) -> dict[str, Any]:
    """Stream FIRST EPSS gz capturing model_version & score_date; measures exact decompressed bytes consumed."""
    validate_source_file(gz_path)
    scores: list[dict[str, Any]] = []
    model_version = "unknown"
    score_date = "unknown"
    bytes_consumed = 0
    with gzip.open(gz_path, "rt", encoding="utf-8", errors="replace") as f:
        first_line = f.readline()
        bytes_consumed += len(first_line.encode("utf-8", errors="replace"))
        if first_line.startswith("#"):
            meta = first_line.lstrip("#").strip()
            for tok in meta.split(","):
                if tok.startswith("model_version:"):
                    model_version = tok.split(":", 1)[1].strip()
                elif tok.startswith("score_date:"):
                    score_date = tok.split(":", 1)[1].strip()
            header_line = f.readline()
            bytes_consumed += len(header_line.encode("utf-8", errors="replace"))
        else:
            header_line = first_line
        cols = next(csv.reader([header_line]))
        for idx, line in enumerate(f, start=1):
            if max_rows is not None and idx > max_rows:
                break
            bytes_consumed += len(line.encode("utf-8", errors="replace"))
            vals = next(csv.reader([line]), [])
            r = {cols[i]: vals[i] if i < len(vals) else "" for i in range(len(cols))}
            cid = _safe_str(r.get("cve"))
            if not cid:
                continue
            scores.append(
                {
                    "cve_id": cid,
                    "epss_score": _safe_float(r.get("epss")),
                    "percentile": _safe_float(r.get("percentile")),
                    "score_date": score_date,
                    "model_version": model_version,
                    "is_probability_estimate": True,
                    "source_dataset": "vuln_first_epss",
                }
            )
    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(scores), "scores": scores, "model_version": model_version, "score_date": score_date}


def normalize_cisa_vulnrichment_zip(zip_path: Path, *, max_items: int = 500) -> dict[str, Any]:
    """Stream bounded sample of CISA Vulnrichment CVE 5.x JSON records preserving SSVC decisions."""
    validate_source_file(zip_path)
    entries: list[dict[str, Any]] = []
    bytes_consumed = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        cnames = [n for n in zf.namelist() if n.endswith(".json") and "CVE-" in n][:max_items]
        for nm in cnames:
            member = validate_archive_member_name(nm)
            raw = zf.read(member)
            bytes_consumed += len(raw)
            obj = json.loads(raw.decode("utf-8", errors="replace"))
            meta = obj.get("cveMetadata") or {}
            cid = _safe_str(meta.get("cveId"))
            if not cid:
                continue
            containers = obj.get("containers") or {}
            cna = containers.get("cna") or {}
            cwes = []
            for pt in cna.get("problemTypes") or []:
                for d in pt.get("descriptions") or []:
                    if d.get("cweId"):
                        cwes.append(d["cweId"])
            ssvc_exp = ssvc_auto = ssvc_imp = None
            cvss_score = None
            for adp in containers.get("adp") or []:
                for m in adp.get("metrics") or []:
                    other = m.get("other") or {}
                    if other.get("type") == "ssvc":
                        for opt in (other.get("content") or {}).get("options") or []:
                            if "Exploitation" in opt:
                                ssvc_exp = _safe_str(opt["Exploitation"])
                            if "Automatable" in opt:
                                ssvc_auto = _safe_str(opt["Automatable"])
                            if "Technical Impact" in opt:
                                ssvc_imp = _safe_str(opt["Technical Impact"])
                    for k, v in m.items():
                        if k.startswith("cvss") and isinstance(v, dict) and cvss_score is None:
                            cvss_score = _safe_float(v.get("baseScore"))
            entries.append(
                {
                    "cve_id": cid,
                    "state": _safe_str(meta.get("state")) or "UNKNOWN",
                    "ssvc_exploitation": ssvc_exp,
                    "ssvc_automatable": ssvc_auto,
                    "ssvc_technical_impact": ssvc_imp,
                    "cwe_ids": ",".join(sorted(set(cwes))) or None,
                    "cvss_score": cvss_score,
                    "date_updated": _safe_str(meta.get("dateUpdated")),
                    "source_dataset": "vuln_cisa_vulnrichment",
                }
            )
    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(entries), "entries": entries}


def normalize_vexhub_zip(zip_path: Path, *, max_files: int = 100) -> dict[str, Any]:
    """Stream OpenVEX statements from validated VEX Hub archive (product-specific ONLY)."""
    validate_source_file(zip_path)
    statements: list[dict[str, Any]] = []
    bytes_consumed = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        vnames = [n for n in zf.namelist() if n.lower().endswith(".openvex.json")][:max_files]
        for nm in vnames:
            member = validate_archive_member_name(nm)
            raw = zf.read(member)
            bytes_consumed += len(raw)
            obj = json.loads(raw.decode("utf-8", errors="replace"))
            doc_ver = str(obj.get("version", "")) or None
            ts = _safe_str(obj.get("timestamp"))
            for idx, st in enumerate(obj.get("statements") or [], start=1):
                vuln = st.get("vulnerability") or {}
                vid = _safe_str(vuln.get("name") or vuln.get("@id"))
                status = _safe_str(st.get("status"))
                just = _safe_str(st.get("justification"))
                prods = st.get("products") or [{}]
                for pr in prods:
                    pid = _safe_str(pr.get("@id")) if isinstance(pr, dict) else _safe_str(pr)
                    if not (vid and status):
                        continue
                    statements.append(
                        {
                            "statement_id": f"vex_{_det_id(nm, str(idx), vid, str(pid), status)}",
                            "vuln_id": vid,
                            "product_id": pid or "unspecified",
                            "status": status,
                            "justification": just,
                            "document_version": doc_ver,
                            "timestamp": ts,
                            "source_dataset": "vuln_vexhub",
                        }
                    )
    return {"source_bytes_consumed": bytes_consumed, "input_rows": len(statements), "statements": statements}
