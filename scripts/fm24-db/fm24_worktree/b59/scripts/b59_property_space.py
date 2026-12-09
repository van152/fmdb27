#!/usr/bin/env python3
"""b59_property_space.py — db_changes property FourCC vs schema field codes (L2, offline).

The <list id="db_changes"> records carry a numeric `property`. This tool decodes it as a 4-byte
BigEndian FourCC and classifies it:

  schema_exact     the FourCC is literally a master.json field code (this is the normal case)
  pseudo_operation the FourCC is an Editor edit operation, not a database field
                   (ADDR / COPY / DELE are observed); queued separately, never mapped to a field
  unmatched        neither; stays in the unknown queue with observed context

Important measured fact: for db_changes the FourCC is NOT byte-reversed, unlike the synthetic
record type tags. Conflating the two would produce wrong mappings, so this script reports the
two spaces separately and asserts the distinction.

Usage:
  py -V:3.12 -I scripts/b59_property_space.py --source-root <work-root>\\fm24 \
      --input A.xml [--input B.xml ...] --out DIR
  py -V:3.12 -I scripts/b59_property_space.py --selftest

Exit codes: 0 = report produced, 1 = selftest failed, 2 = usage/fatal.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_MASTER = Path("reports/editor_schema/master.json")

# Observed Editor edit operations in db_changes.property. Evidence: the records carry no scalar
# property value but a nested reference/list operation, e.g. ADDR adds an address record.
KNOWN_PSEUDO = {
    "ADDR": "add/relate a child record (observed: new_value = {database_table_type, dcty, db_unique_id})",
    "COPY": "copy a record (observed: new_value = reference to the copied record)",
    "DELE": "delete a record (observed: new_value = boolean true)",
}


def fourcc_be_num(value: str) -> str | None:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    if n < 0 or n > 0xFFFFFFFF:
        return None
    return n.to_bytes(4, "big").decode("latin-1")


def load_master(source_root: Path, master: Path | None) -> dict:
    p = Path(master) if master else source_root / DEFAULT_MASTER
    if not p.is_file():
        raise FileNotFoundError(f"master.json not found: {p}")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = str(p.resolve())
    return d


def envelope_of(rec: ET.Element, name: str) -> dict | None:
    """Describe how a value is carried: inline scalar, typed record, or null.

    Observed forms: <integer id="new_value" value="..."/>, <string .../>, <date day=.. month=.. year=..>,
    <boolean .../>, <float .../>, <null id="new_value"/>, and <record id="new_value"> whose first child
    is <unsigned id="id"> carrying the payload's type FourCC.
    """
    for c in rec:
        if c.get("id") != name:
            continue
        if c.tag == "record":
            idn = c.find("unsigned[@id='id']")
            type_fourcc = fourcc_be_num(idn.get("value")) if idn is not None else None
            return {"form": "typed_record", "type_fourcc": type_fourcc,
                    "payload_fields": [x.get("id") for x in c if x.get("id") and x.tag != "unsigned"][:6]}
        if c.tag == "null":
            return {"form": "null"}
        if c.tag == "date":
            return {"form": "date", "attrs": {k: c.get(k) for k in ("day", "month", "year", "time")}}
        return {"form": "scalar", "tag": c.tag}
    return None


def scan(path: Path) -> dict:
    root = ET.fromstring(path.read_bytes())
    lst = root.find("list[@id='db_changes']")
    rows = []
    if lst is None:
        return {"path": str(path.resolve()), "db_change_count": 0, "rows": []}
    for rec in lst:
        pr = rec.find("unsigned[@id='property']")
        if pr is None:
            continue
        fourcc = fourcc_be_num(pr.get("value"))
        tt = rec.find("integer[@id='database_table_type']")
        uid = rec.find("large[@id='db_unique_id']")
        rows.append({
            "fourcc": fourcc,
            "raw_property": pr.get("value"),
            "database_table_type": tt.get("value") if tt is not None else None,
            "db_unique_id": uid.get("value") if uid is not None else None,
            "new_value_envelope": envelope_of(rec, "new_value"),
            "odvl_envelope": envelope_of(rec, "odvl"),
            "has_odvl": envelope_of(rec, "odvl") is not None,
        })
    return {"path": str(path.resolve()), "db_change_count": len(lst), "rows": rows}


def analyze(scans: list[dict], master: dict) -> dict:
    fc = master.get("field_codes", {})
    enum_typed = {k for k, v in fc.items() if v.get("type") == "enum"}
    per_code: dict[str, dict] = {}
    total = 0
    no_tag = Counter()
    for s in scans:
        for row in s["rows"]:
            total += 1
            code = row["fourcc"]
            env = row.get("new_value_envelope") or {}
            if env.get("form") == "typed_record" and not env.get("type_fourcc"):
                no_tag[code] += 1
            ent = per_code.setdefault(code, {
                "fourcc": code,
                "occurrences": 0,
                "table_types": Counter(),
                "payload_shapes": Counter(),
                "odvl_shapes": Counter(),
                "with_odvl": 0,
                "examples": [],
            })
            ent["occurrences"] += 1
            if row["database_table_type"] is not None:
                ent["table_types"][row["database_table_type"]] += 1
            env = row.get("new_value_envelope")
            if env is not None:
                shape = env["form"] if env["form"] != "typed_record" else f"typed_record:{env.get('type_fourcc')}"
                ent["payload_shapes"][shape] += 1
            if row.get("odvl_envelope") is not None:
                oenv = row["odvl_envelope"]
                ent["odvl_shapes"][oenv["form"] if oenv["form"] != "typed_record"
                                  else f"typed_record:{oenv.get('type_fourcc')}"] += 1
            if row["has_odvl"]:
                ent["with_odvl"] += 1
            if len(ent["examples"]) < 2:
                ent["examples"].append({k: row[k] for k in
                                        ("database_table_type", "db_unique_id",
                                         "new_value_envelope", "odvl_envelope")})

    out = []
    buckets = Counter()
    unknowns = []
    pseudo = []
    for code, e in sorted(per_code.items(), key=lambda kv: -kv[1]["occurrences"]):
        if code in KNOWN_PSEUDO:
            cat = "pseudo_operation"
            meta = {"operation_note": KNOWN_PSEUDO[code]}
        elif code in fc:
            cat = "schema_exact"
            meta = {"name": fc[code].get("name"), "type": fc[code].get("type"),
                    "is_enum": code in enum_typed,
                    "locations": (fc[code].get("locations") or [])[:2]}
        elif code and code[::-1] in fc:
            cat = "schema_only_by_reverse"
            meta = {"reverse_code": code[::-1], "name": fc[code[::-1]].get("name")}
        else:
            cat = "unmatched"
            meta = {}
        buckets[cat] += e["occurrences"]
        rec = {
            "fourcc": code,
            "category": cat,
            "occurrences": e["occurrences"],
            "table_types": dict(e["table_types"]),
            "payload_shapes": dict(e["payload_shapes"].most_common(6)),
            "odvl_shapes": dict(e["odvl_shapes"].most_common(4)),
            "with_odvl": e["with_odvl"],
            "examples": e["examples"],
            **meta,
        }
        out.append(rec)
        if cat == "unmatched":
            unknowns.append(rec)
        if cat == "pseudo_operation":
            pseudo.append(rec)

    return {
        "tool": "b59_property_space",
        "evidence_level": "L2 (decode of official Editor exports; schema cross-reference is read-only)",
        "scope_note": ("A schema_exact hit means the property FourCC equals a schema field code. It does not "
                       "prove the field's runtime effect. Pseudo operations are Editor edit commands, not "
                       "database fields, and must never be mapped to a field code."),
        "schema": {"master_path": master["_path"], "field_codes": len(fc)},
        "totals": {
            "db_change_records": total,
            "distinct_properties": len(per_code),
            "by_category": dict(buckets),
            "category_by_distinct_code": dict(Counter(r["category"] for r in out)),
        },
        "encoding_fact": {
            "db_changes_property": "4-byte BigEndian FourCC of the schema field code, NOT byte-reversed",
            "synthetic_record_type_tag": "4-byte BigEndian FourCC of the record type name",
            "codec_tables_cli_code": "byte-reversed display form of the same FourCC (e.g. cash <-> hsac)",
            "why_it_matters": ("db_changes.property and <unsigned id='id'> use the same byte order as each "
                              "other; only the codec table column is reversed. Reversing a db_changes "
                              "property would silently produce a wrong field name."),
        },
        "properties": out,
        "typed_record_without_type_tag": dict(no_tag),
        "pseudo_operations": pseudo,
        "unknown_queue": {
            "unmatched_properties": unknowns,
            "note": "kept with observed table types, payload shapes and examples; never guessed.",
        },
    }


# ---------------------------------------------------------------- selftest

def selftest(out_dir: Path | None) -> int:
    import tempfile
    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="b59_prop_"))
    xml = tmp / "a.xml"
    xml.write_text(
        '<record><list id="db_changes">'
        '<record><integer id="database_table_type" value="56"/>'
        '<large id="db_unique_id" value="4294967297"/>'
        '<unsigned id="property" value="1095201646"/>'
        '<string id="new_value" value="B56EU"/><string id="odvl" value="EU"/></record>'
        '<record><integer id="database_table_type" value="55"/>'
        '<large id="db_unique_id" value="4294967297"/>'
        '<unsigned id="property" value="1094992978"/>'
        '<record id="new_value"><integer id="database_table_type" value="25"/>'
        '<large id="db_unique_id" value="821952632447485018"/></record></record>'
        '<record><integer id="database_table_type" value="0"/>'
        '<large id="db_unique_id" value="1707158126731105042"/>'
        '<unsigned id="property" value="1145392197"/>'
        '<boolean id="new_value" value="true"/></record>'
        '<record><integer id="database_table_type" value="3"/>'
        '<large id="db_unique_id" value="1"/>'
        '<unsigned id="property" value="1297699668"/>'
        '<string id="new_value" value="x"/></record>'
        '</list></record>', encoding="utf-8")
    master = {
        "_path": "<fixture>",
        "field_codes": {
            "AGsn": {"name": "Short Name", "type": "string"},
            "ADDR": {"name": "WRONG should not be used", "type": "string"},  # guard: pseudo wins
        },
    }
    r = analyze([scan(xml)], master)
    by = {p["fourcc"]: p for p in r["properties"]}
    if by["AGsn"]["category"] != "schema_exact":
        failures.append("AGsn should be schema_exact")
    if by["ADDR"]["category"] != "pseudo_operation":
        failures.append("ADDR must be pseudo_operation even if a schema code collides")
    if by["DELE"]["category"] != "pseudo_operation":
        failures.append("DELE should be pseudo_operation")
    unmatched = [u for u in r["unknown_queue"]["unmatched_properties"]]
    if not any(u["fourcc"] == "MYST" for u in unmatched):
        failures.append("unmatched property must be queued")
    if not unmatched or not unmatched[0]["table_types"]:
        failures.append("unmatched entry must keep observed table type")
    if r["totals"]["db_change_records"] != 4:
        failures.append("record count wrong")
    # reversal must not be applied: AGsn reversed is nsGA, which must not appear
    if "nsGA" in by:
        failures.append("property must not be byte-reversed")
    if not any("NOT byte-reversed" in v for v in r["encoding_fact"].values()):
        failures.append("encoding fact must state no reversal")

    out = {"selftest": "ok" if not failures else "failed", "failures": failures}
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "selftest_property.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                        encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if not failures else 1


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Classify db_changes property FourCCs against schema field codes (L2 offline).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--source-root", default=r"<work-root>/fm24", help="main tree with read-only master.json")
    ap.add_argument("--master", default=None, help="override master.json path")
    ap.add_argument("--input", action="append", default=None, help="Editor XML; repeatable")
    ap.add_argument("--out", default=None, help="output directory (temp dir for --selftest)")
    ap.add_argument("--selftest", action="store_true", help="run fixtures and exit")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest(Path(args.out) if args.out else None)
    if not args.input or not args.out:
        ap.error("--input (repeatable) and --out are required unless --selftest")

    try:
        master = load_master(Path(args.source_root), Path(args.master) if args.master else None)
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
            scans.append(scan(p))
        except ET.ParseError as exc:
            print(f"fatal: XML parse error in {p}: {exc}", file=sys.stderr)
            return 2

    report = analyze(scans, master)
    report["inputs"] = [s["path"] for s in scans]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "property_space.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "property_unknown_queue.json").write_text(
        json.dumps(report["unknown_queue"], ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "db_change_records": report["totals"]["db_change_records"],
        "distinct_properties": report["totals"]["distinct_properties"],
        "by_category": report["totals"]["by_category"],
        "unmatched": [u["fourcc"] for u in report["unknown_queue"]["unmatched_properties"]],
        "out": str(out.resolve()),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
