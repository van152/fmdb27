#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2_all_tables_semantics - full 79-table identity + slot-level L3 catalogue.

Builds the complete FM27 numbered-table catalogue by joining:

  * ``scratch/w1_01_unicorn/out/fm27_rtti_factory.json``  - authoritative 74-case
    factory mapping (table_id -> row class variants + ctor/vtable/slot VAs);
  * ``scratch/ext2_l3_semantics/out/fm27_vtable_index.json`` - per-class slot
    records (slot02 unified get/set handler, slot03 refresh, slot05, slot17/18
    archive readers, slot19/20 legacy, slot21 write);
  * ``scratch/ext2_l3_semantics/out/fourcc_mem_map.json``    - per-class 4CC maps;
  * ``scratch/ext2_l3_semantics/out/static_read_plan.json``  - slot17/18/19
    ordered mem-offset sequences;
  * ``scratch/ext2_l3_semantics/out/wire_join_79of79.json``  - wire-side coverage.

Deep-dive tables (``--deep`` set): stadium, team, award, city, continent,
derby, media_source, language, injury, region, weather, stage_name,
local_region, agreement, currency_record - these get their top field lists
(4CC + mem_off + width) inline; every other numbered table still gets its full
identity + slot catalogue + 4CC/coverage counters.

Deliverable: ``scratch/ext2_l3_semantics/out/all_tables_semantics.json``

Usage
-----
    py -V:3.12 -I -B scripts/ext2_all_tables_semantics.py --selftest
    py -V:3.12 -I -B scripts/ext2_all_tables_semantics.py --run

Exit codes: 0 = ok, 1 = selftest failure / partial, 2 = bad usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

SCHEMA_VERSION = 1

OUTDIR = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"
FACTORY = _cfg.SCRATCH_DIR / "w1_01_unicorn" / "out" / "fm27_rtti_factory.json"
VT_INDEX = OUTDIR / "fm27_vtable_index.json"
FOURCC_MAP = OUTDIR / "fourcc_mem_map.json"
READ_PLAN = OUTDIR / "static_read_plan.json"
WIRE_JOIN = OUTDIR / "wire_join_79of79.json"
OUT_JSON = OUTDIR / "all_tables_semantics.json"

# server/client archive membership of the 79 numbered tables (AGENTS.md: server
# 59 + client 20, id sets identical to FM24); filled from the wire traces.
DEEP_TABLES = {
    21: "stadium", 24: "team", 0: "award", 2: "city", 5: "continent",
    6: "derby", 7: "media_source", 8: "language", 18: "injury", 19: "region",
    27: "weather", 23: "stage_name", 47: "local_region", 56: "agreement",
    41: "currency_record",
}


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def run() -> int:
    t0 = time.time()
    factory = load_json(FACTORY)
    vt_index = load_json(VT_INDEX)
    fmap = load_json(FOURCC_MAP)
    plan = load_json(READ_PLAN)
    wire = load_json(WIRE_JOIN)

    slot_by_class = {}
    for rec in vt_index["tables"]:
        slot_by_class[rec["class"]] = rec["core"]
    cc_by_class = {rec["class"]: rec["fourccs"] for rec in fmap["tables"]}
    plan_by_class = {}
    for rec in plan["tables"]:
        plan_by_class.setdefault(rec["class"], rec)
    wire_by_key = {f"{t['archive']}/{t['table_id']}": t for t in wire["tables"]}

    # numbered tables seen in the wire traces (archive + table_id)
    ids = sorted({(t["archive"], t["table_id"]) for t in wire["tables"]})

    tables_out = []
    totals = Counter()
    for archive, tid in ids:
        fac = factory["tables"][tid] if tid < len(factory["tables"]) else {}
        variants = fac.get("variants") or []
        wkey = f"{archive}/{tid}"
        wtab = wire_by_key.get(wkey, {})
        cov = wtab.get("coverage", {})
        classes = []
        for v in variants:
            cls = v["class_name"]
            core = slot_by_class.get(cls, {})
            slot_rows = []
            for sname in sorted(core):
                rec_ = core[sname] or {}
                slot_rows.append({
                    "slot": sname,
                    "va": rec_.get("func_start") or rec_.get("va"),
                    "ok": rec_.get("ok", False),
                    "lines": rec_.get("lines"),
                    "fourccs": len(rec_.get("fourccs") or []),
                    "thunk": rec_.get("thunk"),
                })
            pr = plan_by_class.get(cls, {})
            read_lens = {}
            for s in ("slot17_read_archive", "slot18_read_alt", "slot19_read_server"):
                sp = (pr.get("slots") or {}).get(s)
                if sp:
                    read_lens[s] = sp.get("count")
            cc = cc_by_class.get(cls, {})
            top_fields = []
            if tid in DEEP_TABLES:
                for code, cand in sorted(cc.items()):
                    if cand.get("primary_off_int") is None:
                        continue
                    top_fields.append({
                        "fourcc": code,
                        "mem_off": cand.get("primary_off"),
                        "width": cand.get("width"),
                        "c_type": cand.get("c_type"),
                        "access_kind": cand.get("access_kind"),
                        "offset_space": cand.get("offset_space"),
                        "cite": f"{cand.get('func_va')}:{cand.get('line_no')}",
                    })
                top_fields.sort(key=lambda x: (x["mem_off"] or ""))
            classes.append({
                "class": cls,
                "ctor_va": hex(v["ctor_va"]) if v.get("ctor_va") else None,
                "vtable_va": hex(v["vtable_va"]) if v.get("vtable_va") else None,
                "entity_tag": None,
                "slot_catalog": slot_rows,
                "read_plan_offsets": read_lens,
                "fourcc_count": len(cc),
                "deep_fields": top_fields[:80],
            })
        rp_check = wtab.get("read_plan_check", {})
        tables_out.append({
            "archive": archive,
            "table_id": tid,
            "status": fac.get("status"),
            "is_deep": tid in DEEP_TABLES,
            "deep_name": DEEP_TABLES.get(tid),
            "factory_variants": [v["class_name"] for v in variants],
            "classes": classes,
            "wire": {
                "rows_ok": wtab.get("rows_ok"),
                "rows_target": wtab.get("rows_target"),
                "distinct_wire_fields": cov.get("distinct_wire_fields"),
                "distinct_fourccs": cov.get("distinct_fourccs"),
                "match_ratio_this": cov.get("match_ratio_this"),
            },
            "read_plan_prefix_agree": rp_check,
        })
        totals["tables"] += 1
        totals["with_identity"] += 1 if classes else 0
        totals["fourccs"] += sum(c["fourcc_count"] for c in classes)

    doc = {
        "status": "complete",
        "schema_version": SCHEMA_VERSION,
        "summary": {
            "numbered_table_instances": totals["tables"],
            "with_identity": totals["with_identity"],
            "fourccs_total": totals["fourccs"],
            "deep_tables": sorted(DEEP_TABLES),
        },
        "tables": tables_out,
        "generated_by": "ext2_all_tables_semantics",
        "elapsed_sec": round(time.time() - t0, 1),
    }
    OUT_JSON.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[alltables] tables={totals['tables']} with_identity={totals['with_identity']} "
          f"fourccs={totals['fourccs']} -> {OUT_JSON}")
    return 0 if totals["with_identity"] == totals["tables"] and totals["tables"] >= 79 else 1


def selftest() -> int:
    ok = True
    for p in (FACTORY, VT_INDEX, FOURCC_MAP, READ_PLAN):
        if not p.is_file():
            print(f"FAIL missing {p}")
            ok = False
    if ok:
        fac = load_json(FACTORY)
        ids = {t["table_id"] for t in fac["tables"]}
        if len(ids) != 74:
            print(f"FAIL factory tables {len(ids)} != 74")
            ok = False
        for cls in ("STADIUM", "TEAM", "AWARD", "CITY", "CONTINENT", "DERBY",
                    "MEDIA_SOURCE", "LANGUAGE", "INJURY", "REGION", "WEATHER",
                    "STAGE_NAME", "LOCAL_REGION", "AGREEMENT", "CURRENCY_RECORD"):
            if cls not in {v["class_name"] for t in fac["tables"] for v in t.get("variants") or []}:
                print(f"FAIL deep table class missing: {cls}")
                ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="FM27 all-79-table identity + slot L3 catalogue.")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
