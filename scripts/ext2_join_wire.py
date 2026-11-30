#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2_join_wire - final L3 join: 4CC <-> mem_off <-> wire_off for all 79 tables.

Joins (all read-only inputs):

  A. ``scratch/ext2_l3_semantics/out/fourcc_mem_map.json``
        4CC -> mem_off per db:: class (ext2_extract_4cc_l3, Hex-Rays L3)
  B. ``scratch/ext2_l3_semantics/out/static_read_plan.json``
        ordered slot[17]/[18]/[19] mem-offset sequences per class
  C. ``scratch/w1_01_unicorn/out/wire_traces_79of79.json``   (main controller)
        per-byte Unicorn wire traces: {wire_pos, n, dst_kind, obj_off, caller}
  D. ``scratch/w1_01_unicorn/out/fm27_rtti_factory.json``    (main controller)
        authoritative table_id -> row class / vtable / slot VAs

Join rules
  * every mem_offset of every 4CC candidate is indexed (not just the primary),
    because FM27's unified handler shares fields across nested variant switches;
  * the owning class of a wire read is resolved from the read's ``caller`` VA
    via PE unwind ranges + RTTI ctor glue sites (ext2_census machinery), so
    sub-object reads (e.g. the TEAM_CONTAINER inside a CLUB row) match against
    the sub-object class, not the row class;
  * hits are ranked: owning-class > row-class > variant/pool classes, then
    primary > within-slot > shared mem_offset, then width match;
  * unmatched reads stay in the ledger verbatim (no guessing).

Deliverables:
  * ``scratch/ext2_l3_semantics/out/wire_join_79of79.json`` - detailed per-table join
  * ``reports/ext2_master_l3_schema.json``                  - final machine-readable ledger

Usage
-----
    py -V:3.12 -I -B scripts/ext2_join_wire.py --selftest
    py -V:3.12 -I -B scripts/ext2_join_wire.py --join [--tables server:0,client:24]

Exit codes: 0 = ok, 1 = selftest failure / partial join, 2 = bad usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

SCHEMA_VERSION = 1

OUTDIR = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"
REPORTS = _cfg.REPORTS_DIR
IDA_DIR = OUTDIR / "ida"
FUNCS_DIR = IDA_DIR / "funcs"
FOURCC_MAP = OUTDIR / "fourcc_mem_map.json"
READ_PLAN = OUTDIR / "static_read_plan.json"
WIRE_TRACES = Path(str(_cfg.SCRATCH_DIR)) / "w1_01_unicorn" / "out" / "wire_traces_79of79.json"
RTTI_FACTORY = Path(str(_cfg.SCRATCH_DIR)) / "w1_01_unicorn" / "out" / "fm27_rtti_factory.json"

MASTER_OUT = REPORTS / "ext2_master_l3_schema.json"
JOIN_OUT = OUTDIR / "wire_join_79of79.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# 4CC index: every mem_offset of every candidate
# --------------------------------------------------------------------------- #
def build_class_index(fmap: dict) -> dict[str, dict]:
    by_class: dict[str, dict] = {}
    for rec in fmap["tables"]:
        cls = rec["class"]
        idx = by_class.setdefault(cls, {"exact": defaultdict(list),
                                        "ranges": [], "arrays": [],
                                        "fourccs": rec["fourccs"]})
        for code, cand in rec["fourccs"].items():
            node = cand
            hops = 0
            while node is not None and hops < 6:
                hops += 1
                po = node.get("primary_off_int")
                w = node.get("width")
                base = {
                    "fourcc": code, "cand": node,
                    "func_va": node.get("func_va"), "line_no": node.get("line_no"),
                    "slot": node.get("slot"), "width": w,
                    "access_kind": node.get("access_kind"),
                }
                if po is not None:
                    idx["exact"][po].append({**base, "via": "primary"})
                    if w:
                        idx["ranges"].append((po, po + w, {**base, "via": "within_slot"}))
                for o in node.get("mem_offsets") or []:
                    oi = o.get("off_int")
                    if oi is None:
                        continue
                    idx["exact"][oi].append({
                        **base, "via": "mem_offset", "off_width": o.get("width"),
                        "off_how": o.get("how"),
                    })
                    # list/array region bases (subscripted or size-annotated reads)
                    if o.get("how") in ("subscript", "address", "address_with_size"):
                        idx["arrays"].append((oi, {**base, "via": "array_region"}))
                sub = node.get("subobj") or {}
                p_int = sub.get("ptr_off_int")
                i_int = sub.get("inner_off_int")
                if p_int is not None and i_int is not None:
                    idx["exact"][p_int + i_int].append({
                        **base, "via": "subobj",
                    })
                    idx["exact"][p_int].append({**base, "via": "subobj_ptr"})
                node = node.get("alt")
        idx["ranges"].sort(key=lambda r: (r[0], r[1]))
        idx["arrays"].sort(key=lambda r: r[0])
        # de-dup per offset bucket
        for off, lst in idx["exact"].items():
            seen = set()
            uniq = []
            for h in lst:
                k = (h["fourcc"], h["via"], h.get("func_va"), h.get("line_no"))
                if k in seen:
                    continue
                seen.add(k)
                uniq.append(h)
            idx["exact"][off] = uniq
    return by_class


VIA_RANK = {"primary": 0, "subobj": 1, "within_slot": 2, "mem_offset": 3,
            "subobj_ptr": 4, "array_region": 5}
ARRAY_SPAN = 0x400


def match_off(idx: dict, off: int, wire_len: int | None = None) -> list[dict]:
    hits = list(idx["exact"].get(off, []))
    if not hits:
        for lo, hi, base in idx["ranges"]:
            if lo <= off < hi:
                hits.append(base)
                if len(hits) >= 6:
                    break
    if not hits:
        import bisect as _b

        bases = idx.get("arrays") or []
        starts = [b[0] for b in bases]
        i = _b.bisect_right(starts, off) - 1
        while i >= 0 and off - bases[i][0] < ARRAY_SPAN:
            hits.append({**bases[i][1], "elem_off": off - bases[i][0]})
            i -= 1
            if len(hits) >= 4:
                break

    def score(h):
        w = h.get("off_width") or h.get("width")
        wmatch = 0 if (wire_len and w in (wire_len, 4 if wire_len in (3, 5) else wire_len)) else 1
        return (VIA_RANK.get(h["via"], 9), wmatch, h.get("slot") != "slot02_get_set_prop",
                h.get("func_va") or "")

    hits.sort(key=score)
    seen = set()
    out = []
    for h in hits:
        k = (h["fourcc"], h["via"], h.get("func_va"), h.get("line_no"))
        if k in seen:
            continue
        seen.add(k)
        out.append(h)
    return out


# --------------------------------------------------------------------------- #
# caller VA -> owning class (PE unwind + RTTI ctor glue)
# --------------------------------------------------------------------------- #
class CallerResolver:
    def __init__(self, editor_pe: Path, funcs_dir: Path):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "ext2_census", Path(__file__).resolve().parent / "ext2_census.py")
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.pem = self.mod.PEMap(editor_pe)
        self.funcs = self.mod.load_unwind_functions(self.pem)
        self._starts = [f[0] for f in self.funcs]
        self._ends = [f[1] for f in self.funcs]
        import bisect

        self._bisect = bisect.bisect_right
        self.funcs_dir = funcs_dir
        self._owner_cache: dict[int, int | None] = {}

    def owner_func(self, va: int) -> int | None:
        if va in self._owner_cache:
            return self._owner_cache[va]
        i = self._bisect(self._starts, va) - 1
        res = None
        if i >= 0 and self._starts[i] <= va < self._ends[i]:
            res = self._starts[i]
        self._owner_cache[va] = res
        return res


def build_class_by_owner(resolver: CallerResolver, vtable_by_class: dict[str, str]) -> dict[int, str]:
    import numpy as np

    vas = sorted(int(v, 16) for v in vtable_by_class.values() if v)
    glue = resolver.mod.scan_lea_vtable_refs(resolver.pem, np.array(vas, dtype=np.int64))
    vt_to_cls = {int(v, 16): c for c, v in vtable_by_class.items() if v}
    out = {}
    for vt_va, sites in glue.items():
        cls = vt_to_cls.get(vt_va)
        if not cls:
            continue
        for s in sites:
            owner = resolver.owner_func(s)
            if owner is not None:
                out.setdefault(owner, cls)
    return out


# --------------------------------------------------------------------------- #
# join
# --------------------------------------------------------------------------- #
def join(table_filter: set | None = None, max_rows_per_table: int = 12) -> dict:
    t0 = time.time()
    fmap = load_json(FOURCC_MAP)
    plan = load_json(READ_PLAN)
    factory = load_json(RTTI_FACTORY)
    print(f"[join] loading wire traces ({WIRE_TRACES.stat().st_size/1e6:.1f} MB) ...", flush=True)
    traces = load_json(WIRE_TRACES)
    print(f"[join] wire tables={len(traces['tables'])} ({time.time()-t0:.0f}s)", flush=True)

    class_index = build_class_index(fmap)
    plan_by_class = {}
    for rec in plan["tables"]:
        plan_by_class.setdefault(rec["class"], rec)

    resolver = CallerResolver(Path(str(_cfg.EDITOR_EXE)), FUNCS_DIR)
    vtable_by_class = {rec["class"]: rec.get("vtable_va") or "" for rec in fmap["tables"]}
    class_by_owner = build_class_by_owner(resolver, vtable_by_class)
    # reader-function owners too (a wire read inside slot17/18/19 belongs to
    # that class even when the function is not a ctor)
    reader_owner = {}
    for cls, pr in plan_by_class.items():
        for slot in ("slot17_read_archive", "slot18_read_alt", "slot19_read_server"):
            rec_ = (pr.get("slots") or {}).get(slot)
            if rec_ and rec_.get("func"):
                ov = resolver.owner_func(int(rec_["func"], 16))
                if ov is not None:
                    reader_owner.setdefault(ov, cls)
    class_by_owner = dict(class_by_owner)
    class_by_owner.update(reader_owner)
    print(f"[join] ctor/reader-owner classes: {len(class_by_owner)}", flush=True)

    # global exact-primary fallback: off -> [(class, entry)] over all classes
    global_primary = defaultdict(list)
    for cls, idx in class_index.items():
        for off, lst in idx["exact"].items():
            for h in lst:
                if h["via"] == "primary":
                    global_primary[off].append((cls, h))
    for off in global_primary:
        global_primary[off].sort(key=lambda x: x[0])

    fac_tables = {t["table_id"]: t for t in factory["tables"]}
    vt_to_class = {}
    for cls_rec in factory["classes"]:
        for v in cls_rec.get("vtables") or []:
            if v.get("vtable_va") is not None:
                vt_to_class[v["vtable_va"]] = cls_rec["class_name"]

    def reader_paths_for(classes: list[str]) -> list[Path]:
        paths = []
        for cls in classes:
            pr = plan_by_class.get(cls)
            if not pr:
                continue
            for slot in ("slot17_read_archive", "slot18_read_alt", "slot19_read_server"):
                rec_ = (pr.get("slots") or {}).get(slot)
                if rec_ and rec_.get("func"):
                    paths.append(FUNCS_DIR / ("%x.c" % int(rec_["func"], 16)))
        return paths

    joined = []
    totals = Counter()
    for wt in traces["tables"]:
        archive = wt["archive"]
        tid = wt["table_id"]
        key = f"{archive}/{tid}"
        if table_filter and key not in table_filter:
            continue
        fac = fac_tables.get(tid, {})
        variants = fac.get("variants") or []
        var_classes = [v["class_name"] for v in variants]
        rows = wt.get("wire_traces") or []
        entry = {
            "archive": archive,
            "table_id": tid,
            "rows_header": wt.get("rows_header"),
            "rows_target": wt.get("rows_target"),
            "rows_ok": wt.get("rows_ok"),
            "factory_variants": var_classes,
            "row_vtables": sorted({hex(r["vtable_va"]) for r in rows if r.get("vtable_va")}),
            "fields": [],
            "wire_order": [],
            "coverage": {},
            "read_plan_check": {},
            "unmatched_reads": [],
        }
        match_classes = list(dict.fromkeys(var_classes))
        by_wire = {}
        order_seen = []
        total_reads = 0
        this_reads = 0
        matched_reads = 0
        off_set = set()
        for r in rows[:max_rows_per_table]:
            rowcls = vt_to_class.get(r.get("vtable_va"))
            for rd in r.get("reads") or []:
                total_reads += 1
                if rd.get("dst_kind") != "this" or rd.get("obj_off") is None:
                    continue
                this_reads += 1
                off = rd["obj_off"]
                off_set.add(off)
                wp = rd["wire_pos"]
                if wp not in [x[0] for x in order_seen]:
                    order_seen.append((wp, off, rd.get("n")))
                if wp in by_wire:
                    continue
                caller = rd.get("caller")
                owner_cls = None
                if caller:
                    ov = resolver.owner_func(int(caller, 16))
                    owner_cls = class_by_owner.get(ov)
                order = list(dict.fromkeys(
                    ([owner_cls] if owner_cls else [])
                    + ([rowcls] if rowcls else []) + match_classes))
                hits = []
                used_cls = None
                used_src = None
                for cls in order:
                    if cls and cls in class_index:
                        hits = match_off(class_index[cls], off, rd.get("n"))
                        if hits:
                            used_cls = cls
                            used_src = ("caller_owner" if cls == owner_cls else
                                        "row_class" if cls == rowcls else "variant")
                            break
                if not hits and off in global_primary:
                    cls, h0 = global_primary[off][0]
                    hits = [h0]
                    used_cls = cls
                    used_src = "global_exact_primary"
                rec_entry = {
                    "wire_pos": wp,
                    "wire_len": rd.get("n"),
                    "obj_off": off,
                    "row_class": rowcls,
                    "matched_class": used_cls,
                    "match_source": used_src,
                    "caller": caller,
                    "u_val_first_row": rd.get("u_val"),
                }
                if hits:
                    matched_reads += 1
                    h0 = hits[0]
                    cand = h0["cand"]
                    rec_entry.update({
                        "fourcc": h0["fourcc"],
                        "fourcc_all": [h["fourcc"] for h in hits[:4]],
                        "mem_off": hex(off),
                        "match_via": h0["via"],
                        "width": h0.get("off_width") or h0.get("width"),
                        "c_type": cand.get("c_type"),
                        "access_kind": h0.get("access_kind"),
                        "offset_space": cand.get("offset_space"),
                        "ida_slot": h0.get("slot"),
                        "getter_cite": (f"{h0.get('func_va')}:{h0.get('line_no')}"
                                        if h0.get("func_va") else None),
                        "bitmask": cand.get("bitmask_or_shift"),
                    })
                else:
                    rec_entry.update({
                        "fourcc": None,
                        "mem_off": hex(off),
                    })
                    if len(entry["unmatched_reads"]) < 40:
                        entry["unmatched_reads"].append(rec_entry)
                by_wire[wp] = rec_entry
        entry["wire_order"] = [
            {"wire_pos": wp, "obj_off": hex(off), "n": n}
            for wp, off, n in sorted(order_seen)
        ]
        entry["fields"] = [by_wire[wp] for wp in sorted(by_wire)]
        distinct_fourcc = {f["fourcc"] for f in entry["fields"] if f.get("fourcc")}
        cls_cov = {}
        for cls in dict.fromkeys(var_classes):
            idx = class_index.get(cls)
            if not idx:
                continue
            all_cc = set(idx["fourccs"])
            cls_cov[cls] = {
                "fourcc_map_count": len(all_cc),
                "fourcc_wired": len(distinct_fourcc & all_cc),
                "distinct_obj_offs": len(off_set),
                "distinct_obj_offs_matched": len(
                    {f["obj_off"] for f in entry["fields"] if f.get("fourcc")}),
            }
        entry["coverage"] = {
            "reads_total": total_reads,
            "reads_this": this_reads,
            "reads_matched_4cc": matched_reads,
            "match_ratio_this": round(matched_reads / this_reads, 4) if this_reads else None,
            "distinct_obj_offs": len(off_set),
            "distinct_wire_fields": len(by_wire),
            "distinct_fourccs": len(distinct_fourcc),
            "per_class": cls_cov,
        }
        for cls in dict.fromkeys(var_classes):
            pr = plan_by_class.get(cls)
            if not pr:
                continue
            for slot in ("slot17_read_archive", "slot18_read_alt", "slot19_read_server"):
                sp = (pr.get("slots") or {}).get(slot)
                if not sp or not sp.get("offsets"):
                    continue
                seq_plan = [o["off_int"] for o in sp["offsets"]]
                seq_wire = [off for _wp, off, _n in sorted(order_seen)]
                m = min(len(seq_plan), len(seq_wire))
                eq = sum(1 for i in range(m) if seq_plan[i] == seq_wire[i])
                entry["read_plan_check"][f"{cls}.{slot}"] = {
                    "plan_len": len(seq_plan), "wire_len": len(seq_wire),
                    "prefix_agree": f"{eq}/{m}" if m else None,
                }
        joined.append(entry)
        cov = entry["coverage"]
        print(f"[join] {key:12s} {','.join(var_classes) or '?':34s} "
              f"fields={cov['distinct_wire_fields']:4d} 4cc={cov['distinct_fourccs']:4d} "
              f"match={cov['match_ratio_this']}", flush=True)
        totals["tables"] += 1
        totals["fields"] += cov["distinct_wire_fields"]
        totals["matched"] += matched_reads
        totals["this_reads"] += this_reads

    summary = {
        "tables_joined": totals["tables"],
        "wire_fields": totals["fields"],
        "this_reads": totals["this_reads"],
        "matched_reads": totals["matched"],
        "match_ratio": round(totals["matched"] / totals["this_reads"], 4) if totals["this_reads"] else None,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    return {"summary": summary, "tables": joined}


def write_master(join_doc: dict) -> Path:
    fmap = load_json(FOURCC_MAP)
    factory = load_json(RTTI_FACTORY)
    doc = {
        "schema_id": "fm27.ext2.master_l3_schema",
        "schema_version": SCHEMA_VERSION,
        "evidence_level": "L3 (editor.exe static Hex-Rays + Unicorn machine-code traces)",
        "editor": fmap.get("editor"),
        "inputs": {
            "fourcc_mem_map": {"tables": fmap["table_count"],
                               "fourccs": fmap["unique_fourcc_count"]},
            "wire_traces": str(WIRE_TRACES),
            "rtti_factory": str(RTTI_FACTORY),
        },
        "fm27_architecture": {
            "property_api": "slot[2] = unified get+set 4CC handler (FM27 change vs FM24 slot2/3 split)",
            "slot3": "refresh derived data (was set_property in FM24)",
            "archive_reader_slot": factory.get("archive_reader_slot", 17),
            "archive_reader_callsite_va": hex(factory.get("archive_reader_callsite_va", 0)),
            "factory_va": hex(factory.get("factory_va", 0)),
            "jump_table_va": hex(factory.get("jump_table_va", 0)),
            "archive_reader_slot_note": "78/79 tables read via slot[17]; server/29 via slot[19] (W1-01 L3)",
        },
        "join_summary": join_doc["summary"],
        "tables": join_doc["tables"],
        "class_fourcc_maps": {
            rec["class"]: {
                "table_type": rec["table_type"],
                "vtable_va": rec.get("vtable_va"),
                "entity_tag": rec.get("entity_tag"),
                "fourccs": rec["fourccs"],
                "fourcc_count": rec["fourcc_count"],
            }
            for rec in fmap["tables"]
        },
    }
    MASTER_OUT.parent.mkdir(parents=True, exist_ok=True)
    MASTER_OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    return MASTER_OUT


def selftest() -> int:
    ok = True
    for p in (FOURCC_MAP, READ_PLAN, RTTI_FACTORY):
        if not p.is_file():
            print(f"FAIL missing {p}")
            ok = False
    if not WIRE_TRACES.is_file():
        print(f"FAIL missing {WIRE_TRACES}")
        ok = False
    else:
        print(f"wire_traces: {WIRE_TRACES.stat().st_size/1e6:.1f} MB")
    if ok:
        fmap = load_json(FOURCC_MAP)
        if fmap["table_count"] < 200 or fmap["unique_fourcc_count"] < 1000:
            print("FAIL fourcc map implausibly small")
            ok = False
        idx = {"exact": {216: [{"fourcc": "Cnat", "via": "primary", "cand": {"width": 4},
                                "func_va": "0x1400", "line_no": 1, "slot": "s2"}],
                         218: [{"fourcc": "Cnat", "via": "mem_offset", "cand": {"width": 4},
                                "func_va": "0x1400", "line_no": 1, "slot": "s2",
                                "off_width": 1}]},
               "ranges": [(216, 220, {"fourcc": "Cnat", "via": "within_slot",
                                      "cand": {"width": 4}})], "fourccs": {}}
        if match_off(idx, 216)[0]["fourcc"] != "Cnat":
            print("FAIL exact match")
            ok = False
        h = match_off(idx, 218, 1)
        if h[0]["via"] != "primary" and h[0]["fourcc"] != "Cnat":
            print("FAIL mem_offset match")
            ok = False
        if match_off(idx, 999):
            print("FAIL negative match")
            ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="FM27 4CC<->mem<->wire L3 join.")
    ap.add_argument("--join", action="store_true")
    ap.add_argument("--tables", type=str, default="",
                    help="comma list like server:0,client:24 (default all)")
    ap.add_argument("--max-rows", type=int, default=12)
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.join:
        filt = set(x.strip().replace(":", "/") for x in args.tables.split(",") if x.strip()) or None
        doc = join(filt, args.max_rows)
        JOIN_OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
        master = write_master(doc)
        print(f"[join] wrote {JOIN_OUT}")
        print(f"[join] wrote {master}")
        s = doc["summary"]
        return 0 if s["tables_joined"] >= 79 else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
