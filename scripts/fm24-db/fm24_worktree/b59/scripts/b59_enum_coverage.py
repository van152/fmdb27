#!/usr/bin/env python3
"""b59_enum_coverage.py — enum depedency coverage & observed-value resolution (L2, offline).

For every enum-typed field observed in Editor XML exports this tool:
  1. resolves the field -> enum table reference (enum_ref) from the read-only master.json,
  2. looks up every observed value in that table (string enums use the `enum` token,
     integer enums use the numeric code),
  3. classifies each observation as resolved / unresolved-value / no-enum-ref,
  4. writes the enum tables it used verbatim so the resolution is auditable.

It never invents a meaning: a value not present in the table stays in the unknown queue.

Usage:
  py -V:3.12 -I scripts/b59_enum_coverage.py --source-root <work-root>\\fm24 \
      --input A.xml [--input B.xml ...] --out DIR
  py -V:3.12 -I scripts/b59_enum_coverage.py --selftest

Exit codes: 0 = index produced, 1 = selftest failed, 2 = usage/fatal.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

DEFAULT_MASTER = Path("reports/editor_schema/master.json")

# scalar tags whose value attribute carries the enum token/code
VALUE_TAGS = {"enum", "string", "integer", "unsigned", "boolean", "float"}


def load_master(source_root: Path, master_path: Path | None) -> dict:
    p = Path(master_path) if master_path else source_root / DEFAULT_MASTER
    if not p.is_file():
        raise FileNotFoundError(f"master.json not found: {p}")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = str(p.resolve())
    return d


def build_enum_refs(master: dict) -> tuple[dict[str, list[str]], dict[tuple, list[str]]]:
    """field code -> sorted enum table names, from entities and rule_groups.

    Also returns a per-(record,field) ref map, because the same code (e.g. `type`) means different
    enum tables in different parent records; collapsing them to one field-level ref would be wrong.
    """
    refs: dict[str, set] = defaultdict(set)
    per_record: dict[tuple[str, str], set] = defaultdict(set)
    for section in ("entities", "rule_groups"):
        block = master.get(section, {})
        if not isinstance(block, dict):
            continue
        for _, recs in block.items():
            if not isinstance(recs, list):
                continue
            for rec in recs:
                rid = rec.get("id")
                for f in rec.get("fields", []) or []:
                    code = f.get("field")
                    ref = f.get("enum_ref")
                    if code and ref:
                        refs[code].add(ref)
                        if rid:
                            per_record[(rid, code)].add(ref)
    return {k: sorted(v) for k, v in refs.items()}, {k: sorted(v) for k, v in per_record.items()}


def enum_lookup(table: dict) -> dict[str, dict]:
    """value token -> {name, enum_id}; handles both string enums and numeric codes."""
    out = {}
    for v in table.get("values", []) or []:
        token = v.get("enum")
        if token is None:
            token = v.get("enum_id")
        if token is None:
            continue
        out[str(token)] = {"name": v.get("name"), "enum_id": v.get("enum_id")}
        # numeric enums may be keyed by enum_id while enum holds a name; index both
        if v.get("enum_id") is not None and str(v["enum_id"]) != str(token):
            out.setdefault(str(v["enum_id"]), {"name": v.get("name"), "enum_id": v.get("enum_id")})
    return out


def scan(path: Path, enum_fields: set[str]) -> dict:
    root = ET.fromstring(path.read_bytes())
    obs = []
    # keep a small structural path so an unresolved value is reproducible
    def walk(e: ET.Element, path: list[str], parent_record: str | None) -> None:
        eid = e.get("id")
        if eid in enum_fields and e.tag in VALUE_TAGS and e.get("value") is not None:
            obs.append({"id": eid, "tag": e.tag, "value": e.get("value"),
                        "parent_record": parent_record,
                        "context": "/".join(path[-3:])})
        step = e.tag + ("#" + eid if eid else "")
        # nearest ancestor primary record: only records with children act as containers
        next_parent = eid if (e.tag == "record" and len(e) and eid) else parent_record
        for c in e:
            walk(c, path + [step], next_parent)
    walk(root, [], None)
    return {"path": str(path.resolve()), "observations": obs}


def analyze(scans: list[dict], master: dict) -> dict:
    field_codes = master.get("field_codes", {})
    enums = master.get("enums", {})
    refs, per_record_refs = build_enum_refs(master)
    enum_fields = {k for k, v in field_codes.items() if v.get("type") == "enum"}
    # fields typed enum only in rule_groups/entities (not in field_codes) still count
    enum_fields |= {k for k in refs if k in field_codes}

    per_field: dict[str, dict] = {}
    tables_used: dict[str, dict] = {}
    unresolved: list[dict] = []
    no_ref: Counter = Counter()
    context_dep: Counter = Counter()
    resolved_n = 0
    value_domains: dict[str, dict[tuple, Counter]] = defaultdict(lambda: defaultdict(Counter))

    for s in scans:
        for o in s["observations"]:
            fid, val = o["id"], o["value"]
            entry = per_field.setdefault(fid, {
                "field": fid,
                "schema_type": field_codes.get(fid, {}).get("type"),
                "enum_refs": refs.get(fid, []),
                "observed_values": Counter(),
                "contexts": Counter(),
                "parents": Counter(),
            })
            entry["observed_values"][val] += 1
            entry["contexts"][o["context"]] += 1
            if o.get("parent_record"):
                entry["parents"][o["parent_record"]] += 1
            value_domains[fid][o.get("parent_record")][val] += 1

            # Resolution order: exact parent-record ref, then field-level ref(s).
            # When the schema offers several candidate tables (e.g. nstr/strl, SeMd/SeMe) a value is
            # only accepted if all candidates agree on its meaning; otherwise it stays ambiguous.
            exact = per_record_refs.get((o.get("parent_record"), fid))
            field_level = refs.get(fid) or []
            basis = "record_level"
            if exact:
                table_names = exact
            elif len(field_level) == 1:
                table_names = field_level
                basis = "field_level"
            elif len(field_level) > 1:
                table_names = field_level
                basis = "candidate_tables_agree"
            else:
                no_ref[fid] += 1
                unresolved.append({**o, "reason": "no_enum_ref_in_schema"})
                continue
            hits = []
            for tn in table_names:
                tbl = enums.get(tn)
                if not tbl:
                    continue
                tables_used[tn] = tbl
                m = enum_lookup(tbl)
                if val in m:
                    hits.append({"table": tn, **m[val]})
            if len(hits) > 1:
                names = {h["name"] for h in hits}
                if len(names) > 1:
                    context_dep[fid] += 1
                    unresolved.append({**o, "reason": "candidate_tables_disagree",
                                       "candidates": hits})
                    continue
            if hits:
                if len(table_names) > 1 and len(entry["parents"]) > 1:
                    context_dep[fid] += 1
                hit = hits[0]
                resolved_n += 1
                entry.setdefault("resolved", Counter())[val] += 1
                entry.setdefault("resolved_basis", Counter())[basis] += 1
            else:
                unresolved.append({**o, "reason": "value_not_in_enum_table", "tables": table_names})

    fields_out = []
    for fid, e in sorted(per_field.items(), key=lambda kv: -sum(kv[1]["observed_values"].values())):
        n_obs = sum(e["observed_values"].values())
        n_res = sum(e.get("resolved", Counter()).values())
        if not e["enum_refs"]:
            status = "no_enum_ref"
        elif context_dep.get(fid):
            status = "context_dependent"
        elif n_res == n_obs:
            status = "fully_resolved"
        elif n_res:
            status = "partially_resolved"
        else:
            # schema declares a ref but no observed value is in it: either the code is overloaded
            # across parent records or the ref points at the wrong table. Both stay explicit.
            status = "no_value_matched_ref"
        fields_out.append({
            "field": fid,
            "schema_type": e["schema_type"],
            "enum_refs": e["enum_refs"],
            "observed_values": dict(e["observed_values"].most_common()),
            "resolved_values": dict(e.get("resolved", Counter()).most_common()),
            "resolved_basis": dict(e.get("resolved_basis", Counter())),
            "occurrences": n_obs,
            "resolved_occurrences": n_res,
            "status": status,
            "parents": dict(e["parents"].most_common(5)),
            "contexts": dict(e["contexts"].most_common(3)),
        })

    status_counts = Counter(f["status"] for f in fields_out)
    return {
        "tool": "b59_enum_coverage",
        "evidence_level": "L2 (observed XML value -> read-only schema enum table)",
        "scope_note": ("Resolved means the observed token exists in the schema's enum table for that field. "
                       "It does NOT mean the field's runtime effect, default, or game behaviour is known."),
        "schema": {"master_path": master["_path"],
                   "enum_typed_fields": len(enum_fields),
                   "enum_tables_in_schema": len(enums),
                   "fields_with_enum_ref": len(refs),
                   "record_field_enum_refs": len(per_record_refs)},
        "observed": {
            "enum_fields_observed": len(fields_out),
            "observations": sum(f["occurrences"] for f in fields_out),
            "resolved_occurrences": resolved_n,
            "unresolved_occurrences": len(unresolved),
            "status_by_field": dict(status_counts),
            "context_dependent_observations": dict(context_dep),
        },
        "fields": fields_out,
        "enum_tables_used": {k: {kk: vv for kk, vv in v.items() if kk in ("file", "values")}
                             for k, v in tables_used.items()},
        "observed_value_domains": {
            fid: {str(parent): dict(counter.most_common()) for parent, counter in sorted(
                domains.items(), key=lambda kv: str(kv[0]))}
            for fid, domains in value_domains.items()
        },
        "unknown_queue": {
            "unresolved_values": unresolved,
            "fields_without_enum_ref": sorted(no_ref),
            "note": "no_enum_ref fields are a schema gap, not a wrong observation; they are kept, never guessed.",
        },
    }


# ---------------------------------------------------------------- selftest

def selftest(out_dir: Path | None) -> int:
    import tempfile
    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="b59_enum_"))
    xml = tmp / "a.xml"
    xml.write_text(
        '<record>'
        '<record id="rule_group"><string id="tv_type" value="pay_per_view"/>'
        '<string id="tv_type" value="none"/>'
        '<string id="draw_environment_size" value="small"/>'
        '<string id="totally_new_enum" value="mystery"/></record>'
        '</record>', encoding="utf-8")
    master = {
        "_path": "<fixture>",
        "field_codes": {
            "tv_type": {"name": "TV Type", "type": "enum"},
            "draw_environment_size": {"name": "Draw Env", "type": "enum"},
            "totally_new_enum": {"name": "New", "type": "enum"},
        },
        "enums": {
            "tvts": {"file": "enums.xml", "values": [
                {"enum": "none", "enum_id": "0", "name": "None"},
                {"enum": "pay_per_view", "enum_id": "3", "name": "Pay Per View"}]},
            "cdes": {"file": "enums.xml", "values": [
                {"enum": "small", "enum_id": "1", "name": "Small"}]},
        },
        "entities": {}, "rule_groups": {"x": [{"id": "rg", "fields": [
            {"field": "tv_type", "type": "enum", "enum_ref": "tvts"},
            {"field": "draw_environment_size", "type": "enum", "enum_ref": "cdes"},
        ]}]},
    }
    scans = [scan(xml, {k for k, v in master["field_codes"].items() if v.get("type") == "enum"})]
    r = analyze(scans, master)
    by = {f["field"]: f for f in r["fields"]}
    if by["tv_type"]["status"] != "fully_resolved":
        failures.append(f"tv_type should be fully_resolved, got {by['tv_type']['status']}")
    if by["draw_environment_size"]["resolved_values"].get("small") != 1:
        failures.append("draw_environment_size small not resolved")
    if by["totally_new_enum"]["status"] != "no_enum_ref":
        failures.append("field without enum_ref must be no_enum_ref")
    if "totally_new_enum" not in r["unknown_queue"]["fields_without_enum_ref"]:
        failures.append("no_enum_ref field missing from unknown queue")
    # unresolved value in a field that HAS a ref
    xml2 = tmp / "b.xml"
    xml2.write_text('<record><string id="tv_type" value="hologram"/></record>', encoding="utf-8")
    scans2 = [scan(xml2, {"tv_type"})]
    r2 = analyze(scans2, master)
    if r2["fields"][0]["status"] != "no_value_matched_ref":
        failures.append(f"unknown enum value must be no_value_matched_ref, got {r2['fields'][0]['status']}")
    if not any(u.get("reason") == "value_not_in_enum_table" for u in r2["unknown_queue"]["unresolved_values"]):
        failures.append("unresolved value must be queued with reason")

    # candidate tables that disagree on a value must not be silently resolved
    xml3 = tmp / "c.xml"
    xml3.write_text('<record><string id="seeding_method" value="same_seeding"/>'
                    '<string id="seeding_method" value="split_value"/></record>', encoding="utf-8")
    master3 = {
        "_path": "<fixture>",
        "field_codes": {"seeding_method": {"name": "Seeding", "type": "enum"}},
        "enums": {
            "SeMd": {"file": "enums.xml", "values": [
                {"enum": "same_seeding", "enum_id": None, "name": "Same seeding"},
                {"enum": "split_value", "enum_id": None, "name": "Alpha"}]},
            "SeMe": {"file": "enums.xml", "values": [
                {"enum": "same_seeding", "enum_id": None, "name": "Same seeding"},
                {"enum": "split_value", "enum_id": None, "name": "Beta"}]},
        },
        "entities": {}, "rule_groups": {"x": [{"id": "rg", "fields": [
            {"field": "seeding_method", "type": "enum", "enum_ref": "SeMd"},
            {"field": "seeding_method", "type": "enum", "enum_ref": "SeMe"},
        ]}]},
    }
    r3 = analyze([scan(xml3, {"seeding_method"})], master3)
    f3 = r3["fields"][0]
    if f3["resolved_values"].get("same_seeding") != 1:
        failures.append("agreeing candidate tables should resolve the shared value")
    if "split_value" in f3["resolved_values"]:
        failures.append("disagreeing candidate tables must not resolve a value")
    if not any(u.get("reason") == "candidate_tables_disagree"
               for u in r3["unknown_queue"]["unresolved_values"]):
        failures.append("disagreement must be queued with reason candidate_tables_disagree")

    out = {"selftest": "ok" if not failures else "failed", "failures": failures}
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "selftest_enum.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if not failures else 1


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Enum coverage + observed enum value resolution for Editor XML (L2 offline).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    ap.add_argument("--source-root", default=r"<work-root>/fm24",
                    help="main tree with read-only master.json (never written)")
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

    enum_fields = {k for k, v in master.get("field_codes", {}).items() if v.get("type") == "enum"}
    scans = []
    for raw in args.input:
        p = Path(raw)
        if not p.is_file():
            print(f"fatal: input not found: {p}", file=sys.stderr)
            return 2
        try:
            scans.append(scan(p, enum_fields))
        except ET.ParseError as exc:
            print(f"fatal: XML parse error in {p}: {exc}", file=sys.stderr)
            return 2

    report = analyze(scans, master)
    report["inputs"] = [s["path"] for s in scans]

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "enum_coverage.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "enum_unknown_queue.json").write_text(
        json.dumps(report["unknown_queue"], ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "enum_fields_observed": report["observed"]["enum_fields_observed"],
        "observations": report["observed"]["observations"],
        "status_by_field": report["observed"]["status_by_field"],
        "unresolved_occurrences": report["observed"]["unresolved_occurrences"],
        "out": str(out.resolve()),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
