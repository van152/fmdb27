#!/usr/bin/env python3
"""b59_field_coverage.py — mapping coverage index for FM24 Editor XML ids (L2, offline).

Inventories every element id used in one or more Editor XML exports and classifies it against
the main-tree read-only catalogues:

  master.json        reports/editor_schema/master.json   (field_codes / enums / entities)
  codec_tables.json  reports/editor_gen/replicate/codec_tables.json  (420 XML id <-> CLI code)

Produces machine-readable coverage tiers and an explicit unknown/ambiguity queue.
It never writes to the main tree and never invents a mapping: an id with no schema entry stays
in the unknown queue with its observed contexts.

Coverage tiers are reported separately and must not be divided into one "completion %":
  A. schema hit      id exists in master.json field_codes
  B. wire hit        id exists in codec_tables.json id_to_code
  C. typed tag hit   id appears as parent record whose synthetic <unsigned id="id"> FourCC
                     equals the BigEndian encoding of a known schema code
  D. unknown         none of the above

Usage:
  py -V:3.12 -I scripts/b59_field_coverage.py --source-root <work-root>\\fm24 \
      --input A.xml [--input B.xml ...] --out DIR
  py -V:3.12 -I scripts/b59_field_coverage.py --selftest

Exit codes: 0 = index produced, 1 = selftest check failed, 2 = usage/fatal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

DEFAULT_MASTER = Path("reports/editor_schema/master.json")
DEFAULT_CODEC = Path("reports/editor_gen/replicate/codec_tables.json")
# containers/synthetic wire scaffolding and root metadata that have no schema row by design
STRUCTURAL_IDS = {"files", "db_changes", "verf", "id", "value", "new_value", "odvl", "olvl",
                  "database_table_type", "db_unique_id", "property", "db_random_id",
                  "is_client_field", "is_language_field", "version", "rule_group_version",
                  # root-level Editor metadata scalars (not database schema fields)
                  "XSvC", "EdDt", "EdBr", "author", "orvs", "svvs", "EDvb", "EDfb",
                  "beta", "description", "UNTX", "rule_group"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def fourcc_be(value: str) -> str | None:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    if n < 0 or n > 0xFFFFFFFF:
        return None
    return n.to_bytes(4, "big").decode("latin-1")


def load_catalogues(source_root: Path, master_path: Path | None, codec_path: Path | None) -> dict:
    master_p = Path(master_path) if master_path else source_root / DEFAULT_MASTER
    codec_p = Path(codec_path) if codec_path else source_root / DEFAULT_CODEC
    for p in (master_p, codec_p):
        if not p.is_file():
            raise FileNotFoundError(f"catalogue not found: {p}")
    master = json.loads(master_p.read_text(encoding="utf-8"))
    codec = json.loads(codec_p.read_text(encoding="utf-8"))
    return {
        "master_path": str(master_p.resolve()),
        "master_sha256": sha256_file(master_p),
        "codec_path": str(codec_p.resolve()),
        "codec_sha256": sha256_file(codec_p),
        "field_codes": master.get("field_codes", {}),
        "enums": master.get("enums", {}),
        "entities": master.get("entities", {}),
        "id_to_code": codec.get("id_to_code", {}),
        "code_to_id": codec.get("code_to_id", {}),
    }


def scan_xml(path: Path) -> dict:
    root = ET.fromstring(path.read_bytes())
    ids = Counter()
    id_ctx: dict[str, Counter] = defaultdict(Counter)
    typed_pairs = Counter()
    typed_children: dict[tuple, Counter] = defaultdict(Counter)
    tag_by_id: dict[str, Counter] = defaultdict(Counter)
    parent_by_id: dict[str, Counter] = defaultdict(Counter)
    # container paths of each id so unknown queue is auditable
    def walk(e: ET.Element, path: list[str]) -> None:
        eid = e.get("id")
        if eid:
            ids[eid] += 1
            id_ctx[eid][path[-1] if path else "<root>"] += 1
            tag_by_id[eid][e.tag] += 1
            if e.tag == "record":
                parent_by_id[eid][path[-1] if path else "<root>"] += 1
        if e.tag == "record":
            idn = e.find("unsigned[@id='id']")
            if idn is not None:
                fc = fourcc_be(idn.get("value"))
                typed_pairs[(eid, fc)] += 1
                for c in e:
                    if c.get("id") and c.tag != "unsigned":
                        typed_children[(eid, fc)][c.get("id")] += 1
        step = e.tag + ("#" + eid if eid else "")
        for c in e:
            walk(c, path + [step])
    walk(root, [])
    return {
        "path": str(path.resolve()),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
        "element_count": sum(ids.values()),
        "distinct_ids": len(ids),
        "ids": ids,
        "id_contexts": id_ctx,
        "tag_by_id": tag_by_id,
        "record_parents": parent_by_id,
        "typed_pairs": typed_pairs,
        "typed_children": typed_children,
    }


def classify_typed_relation(rid: str, fourcc: str | None, id_to_code: dict, code_by_value: dict,
                            field_codes: dict, all_fourccs_for_id: set[str] | None = None) -> dict:
    """Classify a synthetic type tag against the two known code spaces (never invent a link).

    Observed relations:
      polymorphic_wrapper    the same record id carries several different type tags, so the tag
                             names the *payload's* field type, not the record. e.g. <record
                             id="new_value"> with tags nwvl / exis / capc / Ttea.
      reverse_wire_code      one stable tag equal to the byte-reverse of this record id's CLI code:
                             the record is the field and the tag restates its own type.
      names_other_field_code one stable tag equal to another field's CLI code: cross-reference only.
      local_abbreviation     tag in neither space: unrecorded abbreviation, stays unknown.
    """
    code = id_to_code.get(rid)
    if fourcc is None:
        return {"relation": "undecodable", "wire_code": code}
    if all_fourccs_for_id and len(all_fourccs_for_id) > 1:
        named = code_by_value.get(fourcc, fourcc if fourcc in field_codes else None)
        return {"relation": "polymorphic_wrapper", "wire_code": code,
                "distinct_type_tags": sorted(all_fourccs_for_id),
                "tag_names_field": named,
                "tag_names_known_field": bool(named)}
    if code and fourcc == code[::-1]:
        return {"relation": "reverse_wire_code", "wire_code": code}
    if fourcc in code_by_value:
        return {"relation": "names_other_field_code", "wire_code": code,
                "named_field": code_by_value[fourcc],
                "named_field_in_schema": code_by_value[fourcc] in field_codes}
    if fourcc in field_codes:
        return {"relation": "names_other_field_code", "wire_code": code,
                "named_field": fourcc, "named_field_in_schema": True,
                "source": "master.json field_codes only"}
    return {"relation": "local_abbreviation", "wire_code": code}


def classify(scans: list[dict], cat: dict) -> dict:
    field_codes = cat["field_codes"]
    id_to_code = cat["id_to_code"]
    code_by_value = {v: k for k, v in id_to_code.items()}

    agg = Counter()
    contexts: dict[str, Counter] = defaultdict(Counter)
    tags: dict[str, Counter] = defaultdict(Counter)
    parents: dict[str, Counter] = defaultdict(Counter)
    typed: Counter = Counter()
    typed_children_agg: dict[tuple, Counter] = defaultdict(Counter)
    per_file: dict[str, dict] = {}

    for s in scans:
        agg.update(s["ids"])
        for k, v in s["id_contexts"].items():
            contexts[k].update(v)
        for k, v in s["tag_by_id"].items():
            tags[k].update(v)
        for k, v in s["record_parents"].items():
            parents[k].update(v)
        typed.update(s["typed_pairs"])
        for k, v in s.get("typed_children", {}).items():
            typed_children_agg[k].update(v)
        f = s["path"]
        per_file[f] = {
            "sha256": s["sha256"],
            "bytes": s["bytes"],
            "distinct_ids": s["distinct_ids"],
            "element_count": s["element_count"],
        }

    entries = []
    for eid, n in sorted(agg.items(), key=lambda kv: (-kv[1], kv[0])):
        schema = field_codes.get(eid)
        wire = id_to_code.get(eid)
        tier = []
        if schema:
            tier.append("A_schema")
        if wire:
            tier.append("B_wire")
        if eid in STRUCTURAL_IDS:
            tier.append("S_structural")
        if not tier:
            tier.append("D_unknown")
        entry = {
            "id": eid,
            "occurrences": n,
            "tiers": tier,
            "tags": dict(tags[eid]),
            "containers": dict(contexts[eid].most_common(5)),
            "schema": None if not schema else {
                "name": schema.get("name"),
                "type": schema.get("type"),
                "variants": schema.get("variants"),
                "locations": (schema.get("locations") or [])[:3],
            },
            "wire_code": wire,
            "wire_code_reverse_ok": (code_by_value.get(wire) == eid) if wire else None,
        }
        if eid in parents:
            entry["as_record_parent_in"] = dict(parents[eid].most_common(5))
        entries.append(entry)

    typed_entries = []
    tags_by_id: dict[str, set] = defaultdict(set)
    for (rid, fc) in typed:
        if fc:
            tags_by_id[rid].add(fc)
    for (rid, fc), n in sorted(typed.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        rel = classify_typed_relation(rid, fc, id_to_code, code_by_value, field_codes,
                                      tags_by_id.get(rid))
        typed_entries.append({
            "record_id": rid,
            "type_fourcc_be": fc,
            "occurrences": n,
            "fourcc_is_schema_code": fc in field_codes if fc else False,
            "fourcc_in_codec_values": fc in code_by_value if fc else False,
            "wire_code_for_record_id": id_to_code.get(rid),
            "payload_fields": dict((typed_children_agg.get((rid, fc)) or Counter()).most_common(6)),
            **rel,
        })

    tier_counts = Counter()
    for e in entries:
        for t in e["tiers"]:
            tier_counts[t] += 1

    return {
        "catalogues": {k: cat[k] for k in ("master_path", "master_sha256", "codec_path", "codec_sha256")},
        "catalogue_sizes": {
            "master_field_codes": len(field_codes),
            "master_enums": len(cat["enums"]),
            "master_entities": len(cat["entities"]),
            "codec_id_to_code": len(id_to_code),
        },
        "warning": "Tier sizes use different universes (XML observed ids vs 3009 schema codes vs 420 wire rows); "
                   "they must not be divided into a single completion rate.",
        "inputs": per_file,
        "observed_distinct_ids": len(entries),
        "observed_occurrences": sum(agg.values()),
        "tier_counts": dict(tier_counts),
        "entries": entries,
        "typed_tag_entries": typed_entries,
        "typed_tag_relations": dict(Counter(t["relation"] for t in typed_entries)),
    }


def unknown_queue(report: dict) -> dict:
    unknown = [e for e in report["entries"] if e["tiers"] == ["D_unknown"]]
    partial = [e for e in report["entries"]
               if "D_unknown" not in e["tiers"] and not ({"A_schema", "B_wire"} & set(e["tiers"]))]
    typed_unknown = [t for t in report["typed_tag_entries"] if t.get("relation") == "local_abbreviation"]
    return {
        "unknown_count": len(unknown),
        "unknown": unknown,
        "structural_scaffolding_only_count": len(partial),
        "structural_scaffolding_only": partial,
        "typed_tag_unknown_count": len(typed_unknown),
        "typed_tag_unknown": typed_unknown,
        "not_a_defect": "S_structural ids are wire containers by design (files/db_changes/verf/value/...); "
                        "they appear here for audit, not as missing schema rows.",
    }


# ---------------------------------------------------------------- selftest

def _fixture(tmp: Path) -> tuple[Path, Path, Path]:
    xml_a = tmp / "a.xml"
    xml_a.write_text(
        '<record>'
        '<integer id="XSvC" value="1"/>'
        '<list id="files"><record><string id="file_type" value="nation"/>'
        '<integer id="nation" value="110"/>'
        '<large id="Ttea" value="5"/>'
        '</record></list>'
        '<list id="db_changes"><record>'
        '<record id="new_value"><unsigned id="id" value="1853322860"/>'
        '<large id="competition" value="7"/></record>'
        '<record id="new_value"><unsigned id="id" value="1702390131"/>'
        '<boolean id="value" value="true"/><integer id="lsop" value="1"/></record>'
        '<record id="odvl"><unsigned id="id" value="1868854892"/>'
        '<large id="city" value="9"/></record>'
        '</record></list>'
        '<string id="totally_unknown_field_xyz" value="q"/>'
        '</record>',
        encoding="utf-8",
    )
    master = tmp / "master.json"
    master.write_text(json.dumps({
        "field_codes": {
            "Ttea": {"name": "Team", "type": "database_record_unique_id", "locations": ["x#y"]},
            "competition": {"name": "Competition", "type": "database_record_unique_id"},
        },
        "enums": {}, "entities": {},
    }), encoding="utf-8")
    codec = tmp / "codec_tables.json"
    codec.write_text(json.dumps({
        "id_to_code": {"Ttea": "aetT", "odvl": "lvdo", "new_value": "lvwn"},
        "code_to_id": {"aetT": "Ttea", "lvdo": "odvl", "lvwn": "new_value"},
    }), encoding="utf-8")
    return xml_a, master, codec


def selftest(out_dir: Path | None) -> int:
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="b59_cov_"))
    xml_a, master, codec = _fixture(tmp)
    failures = []
    cat = load_catalogues(Path("."), master, codec)
    scans = [scan_xml(xml_a)]
    rep = classify(scans, cat)
    by_id = {e["id"]: e for e in rep["entries"]}

    if "A_schema" not in by_id["Ttea"]["tiers"]:
        failures.append("Ttea should hit schema tier")
    if "B_wire" not in by_id["Ttea"]["tiers"]:
        failures.append("Ttea should hit wire tier")
    if by_id["Ttea"]["wire_code"] != "aetT":
        failures.append("Ttea wire code mismatch")
    if by_id["totally_unknown_field_xyz"]["tiers"] != ["D_unknown"]:
        failures.append("unknown id must land in D_unknown only")
    uq = unknown_queue(rep)
    unknown_ids = {u["id"] for u in uq["unknown"]}
    if "totally_unknown_field_xyz" not in unknown_ids:
        failures.append("unknown queue must contain totally_unknown_field_xyz")
    if "Ttea" in unknown_ids or "competition" in unknown_ids:
        failures.append("schema-known ids must not appear in unknown queue")
    if "db_changes" in unknown_ids:
        failures.append("structural ids must not appear in unknown queue")
    u = next(x for x in uq["unknown"] if x["id"] == "totally_unknown_field_xyz")
    if not u["containers"]:
        failures.append("unknown entry must keep context")
    if "db_changes" not in by_id:
        failures.append("structural id db_changes must be captured")
    # typed tags
    tt = {(t["record_id"], t["type_fourcc_be"]): t for t in rep["typed_tag_entries"]}
    if tt.get(("new_value", "nwvl"), {}).get("occurrences") != 1:
        failures.append("new_value/nwvl typed tag not recorded")
    if tt.get(("new_value", "nwvl"), {}).get("occurrences") != 1:
        failures.append("new_value/nwvl typed tag not recorded")
    if tt.get(("odvl", "odvl"), {}).get("relation") != "reverse_wire_code":
        failures.append("odvl should be reverse_wire_code relation")
    nv = tt.get(("new_value", "nwvl"), {})
    if nv.get("relation") != "polymorphic_wrapper":
        failures.append(f"new_value must be polymorphic_wrapper, got {nv.get('relation')}")
    if not nv.get("distinct_type_tags"):
        failures.append("polymorphic wrapper must list its distinct type tags")
    # unmapped abbreviation must stay unknown, not be guessed
    fake = classify_typed_relation("some_id", "zzzz", {"some_id": "emit"}, {"emit": "some_id"}, {})
    if fake["relation"] != "local_abbreviation":
        failures.append("unmapped fourcc must become local_abbreviation")
    if unknown_queue({"entries": [], "typed_tag_entries": [fake]})["typed_tag_unknown_count"] != 1:
        failures.append("local_abbreviation must enter typed unknown queue")
    # no single completion ratio key
    if "completion_rate" in rep or "coverage_percent" in rep:
        failures.append("report must not expose a single completion rate")

    out = {"selftest": "ok" if not failures else "failed", "failures": failures}
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "selftest_coverage.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                        encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if not failures else 1


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Build a mapping coverage index + unknown queue for Editor XML ids (L2 offline).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--source-root", default=r"<work-root>/fm24",
                    help="main tree with read-only catalogues (never written)")
    ap.add_argument("--master", default=None, help="override master.json path")
    ap.add_argument("--codec", default=None, help="override codec_tables.json path")
    ap.add_argument("--input", action="append", default=None,
                    help="Editor XML to inventory; repeatable")
    ap.add_argument("--out", default=None, help="output directory (default: temp dir for --selftest)")
    ap.add_argument("--selftest", action="store_true", help="run built-in fixtures and exit")
    args = ap.parse_args(argv)

    out_dir = Path(args.out) if args.out else None
    if args.selftest:
        return selftest(out_dir)
    if not args.input:
        ap.error("--input is required (repeatable) unless --selftest")
    if out_dir is None:
        ap.error("--out is required for a real run")

    try:
        cat = load_catalogues(Path(args.source_root), Path(args.master) if args.master else None,
                              Path(args.codec) if args.codec else None)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"fatal: {exc}", file=sys.stderr)
        return 2

    scans = []
    for raw in args.input:
        p = Path(raw)
        if not p.is_file():
            print(f"fatal: input not found: {p}", file=sys.stderr)
            return 2
        try:
            scans.append(scan_xml(p))
        except ET.ParseError as exc:
            print(f"fatal: XML parse error in {p}: {exc}", file=sys.stderr)
            return 2

    report = OrderedDict()
    report["tool"] = "b59_field_coverage"
    report["evidence_level"] = "L2 (cross-reference of XML observations against read-only catalogues)"
    report["scope_note"] = ("Coverage tiers describe which catalogue knows an observed id; they do NOT mean "
                            "the field semantics, defaults, or wire encoding are understood or verified in game.")
    report.update(classify(scans, cat))

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "field_coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    uq = unknown_queue(report)
    (out_dir / "unknown_queue.json").write_text(json.dumps(uq, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "coverage_entries.jsonl").open("w", encoding="utf-8") as fh:
        for e in report["entries"]:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")

    print(json.dumps({
        "observed_distinct_ids": report["observed_distinct_ids"],
        "tier_counts": report["tier_counts"],
        "unknown_count": uq["unknown_count"],
        "typed_tag_pairs": len(report["typed_tag_entries"]),
        "out": str(out_dir.resolve()),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
