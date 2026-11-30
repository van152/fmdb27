#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2_extract_4cc_l3 - FM27 4CC <-> mem_off L3 extraction v2 (all 79 table classes).

Ports the FM24 pipeline (``t97_extract_4cc_mem.py`` + ``t108_extract_4cc_v2.py``,
strictly read-only) onto the FM27 ``editor.exe`` artefacts produced by
``ext2_census.py`` + ``ext2_ida_batch.py``:

  - builds ``fm27_vtable_index.json``: one entry per db:: vtable (424 classes),
    each with table_type (factory case id, or null for subobject/EXTERN classes),
    class name, entity tag and decompiled slot02/03/05/19/20/21 records;
    every decompiled non-slot helper is exposed as a hop1 target so the
    cross-object delegation walk works like it did on FM24;
  - detects FM27's generic variant/serialiser glue empirically (helpers hit by
    >= --generic-tables classes) instead of hard-coding FM24 VAs;
  - runs the t108 v2 engine: inline 1-2 hop helper tracing with offset_space
    resolution (this / subobject / child_table / confirmed_computed_or_ui),
    role tagging (test/write/read) and sub-object-pointer preference;
  - adds the FM27 EXT-2 extras:
      * ``get_set_check``  - GET(slot02) == SET(slot03) consistency per 4CC;
      * ``static_read_plan`` - ordered slot19/slot20 mem-offset sequences
        (read_server / read_client wire-order hypothesis per class).

Deliverables (``--outdir`` default ``scratch/ext2_l3_semantics/out``):
  * ``fm27_vtable_index.json``   - synthesised vtable index (engine input)
  * ``fourcc_mem_map.json``      - 424 classes, v2 map + helper chains
  * ``static_read_plan.json``    - slot19/20 ordered offset sequences
  * ``ext2_extract_report.md`` / ``DONE.md`` markers live in scratch

Usage
-----
    py -V:3.12 -I -B scripts/ext2_extract_4cc_l3.py --help
    py -V:3.12 -I -B scripts/ext2_extract_4cc_l3.py --selftest
    py -V:3.12 -I -B scripts/ext2_extract_4cc_l3.py --run

Exit codes: 0 = ok, 1 = selftest failure / partial, 2 = bad usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

SCHEMA_VERSION = 2

OUTDIR = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"
IDA_DIR = OUTDIR / "ida"
FUNCS_DIR = IDA_DIR / "funcs"
CENSUS = OUTDIR / "census.json"
IDA_VT_INDEX = IDA_DIR / "vtable_index.json"
FM27_VT_INDEX = OUTDIR / "fm27_vtable_index.json"
WORK_I64 = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "fm27_editor_work.i64"

T97_PATH = Path(str(_cfg.FM24_DB_DIR)) / "scripts" / "t97_extract_4cc_mem.py"
T108_PATH = Path(str(_cfg.FM24_DB_DIR)) / "scripts" / "t108_extract_4cc_v2.py"

PROP_SLOTS = ("slot02_get_set_prop", "slot03_refresh")
READ_SLOTS = (
    "slot17_read_archive",   # FM27 main read-stream entry (78/79 tables, W1-01 L3)
    "slot18_read_alt",       # companion reader slot
    "slot19_read_server",    # FM24 legacy reader; still used by server/29
    "slot20_read_client",
    "slot21_write",
)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- #
# Hex-Rays zero-arg pass-through normalization
# --------------------------------------------------------------------------- #
# Hex-Rays drops arguments when a call forwards registers it already holds
# (e.g. the NATION slot2 wrapper emits ``sub_140AC2960()`` for a
# (this, code, out) pass-through).  t97's delegation walk only follows callees
# whose call site forwards the property code, so those wrappers dead-end.
# Normalization rewrites ``sub_XXX()`` -> ``sub_XXX(a1, ..., aN)`` where N is
# the callee's declared parameter count (capped at the caller's count, max 3
# for property-handler arity).  Wrong guesses cannot poison results silently:
# the stage-E wire join cross-validates every 4CC against the Unicorn traces.
ZERO_ARG_CALL = re.compile(r"\b(sub_[0-9A-Fa-f]+)\(\)")
SIG_RE = re.compile(r"__fastcall\s+\w+\s*\(([^)]*)\)")
PARAM_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\s*$")


def normalize_zero_arg_calls(funcs_dir: Path, verbose: bool = True) -> dict:
    stats = {"files": 0, "rewrites": 0, "callee_missing": 0}
    sig_cache: dict[str, list[str]] = {}

    def params_of(stem: str) -> list[str] | None:
        if stem in sig_cache:
            return sig_cache[stem]
        p = funcs_dir / f"{stem}.c"
        if not p.exists():
            sig_cache[stem] = None
            return None
        head = p.read_text(encoding="utf-8", errors="replace")[:800]
        m = SIG_RE.search(head)
        if not m:
            sig_cache[stem] = None
            return None
        out = []
        for part in m.group(1).split(","):
            pm = PARAM_RE.search(part.strip())
            if pm:
                out.append(pm.group(0))
        sig_cache[stem] = out
        return out

    for path in sorted(funcs_dir.glob("*.c")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if "()" not in text:
            continue
        sig = SIG_RE.search(text[:800])
        caller_params = params_of(path.stem) or []
        if not caller_params:
            continue
        new_text = text
        rewritten = 0
        for m in list(ZERO_ARG_CALL.finditer(text)):
            callee_stem = m.group(1)[4:]
            cp = params_of(callee_stem)
            if cp is None:
                stats["callee_missing"] += 1
                continue
            if not cp:
                continue  # genuinely zero-arg callee
            n = min(len(cp), len(caller_params), 3)
            if n == 0:
                continue
            args = ", ".join(caller_params[:n])
            new_text = new_text.replace(f"{m.group(1)}()", f"{m.group(1)}({args})", 1)
            rewritten += 1
        if rewritten:
            path.write_text(new_text, encoding="utf-8")
            stats["files"] += 1
            stats["rewrites"] += rewritten
    if verbose:
        print(f"[ext2] zero-arg normalization: {stats['rewrites']} calls in "
              f"{stats['files']} files (callee_missing={stats['callee_missing']})")
    return stats


# --------------------------------------------------------------------------- #
# FM27 vtable index synthesis
# --------------------------------------------------------------------------- #
def build_fm27_vtable_index(verbose: bool = True) -> dict:
    """Join census.json (factory cases) with ida/vtable_index.json (slots)."""
    census = json.loads(CENSUS.read_text(encoding="utf-8"))
    ida_idx = json.loads(IDA_VT_INDEX.read_text(encoding="utf-8"))

    case_by_vt = defaultdict(list)
    # W1-01 authoritative identity first (ctor-site precise; my census block
    # following is over-inclusive across callee constructors)
    rtti_factory = _cfg.SCRATCH_DIR / "w1_01_unicorn" / "out" / "fm27_rtti_factory.json"
    if rtti_factory.is_file():
        fac = json.loads(rtti_factory.read_text(encoding="utf-8"))
        for t in fac["tables"]:
            for v in t.get("variants") or []:
                vt = v.get("vtable_va")
                if vt is not None:
                    case_by_vt[vt].append(t["table_id"])
    else:
        for row in census["tables"]:
            for v in row.get("vtables", []):
                case_by_vt[int(v["vtable_va"], 16)].append(row["table_type"])
    ida_by_vt = {}
    for rec in ida_idx["tables"]:
        ida_by_vt[int(rec["vtable_va"], 16)] = rec["core"]

    # full vtable list (classes) from census scan
    vts_all = json.loads((OUTDIR / "vtables.json").read_text(encoding="utf-8"))["vtables"]

    slot_vas = set()
    tables = []
    for v in vts_all:
        vt = int(v["vtable_va"], 16)
        core = ida_by_vt.get(vt, {})
        cases = case_by_vt.get(vt, [])
        for sname, rec in core.items():
            if rec and rec.get("slot_va"):
                slot_vas.add(int(rec["slot_va"], 16))
            elif rec and rec.get("va"):
                slot_vas.add(int(rec["va"], 16))
        tables.append({
            # a class constructed by several factory cases (e.g. NATION at tt10
            # and inside tt30's block) takes the lowest case id: numbered-table
            # row classes anchor at their primary table; the full set is kept
            # in factory_cases and the wire join (stage E) adjudicates.
            "table_type": min(cases) if cases else -1,
            "factory_cases": cases,
            "class": v["class"],
            "entity_tag": None,  # filled from census CLASS_TAG below
            "vtable_va": v["vtable_va"],
            "slot_count": len(v["slots"]),
            "is_factory_case": bool(cases),
            "core": core,
        })

    # entity tags from census rows
    tag_by_class = {}
    for row in census["tables"]:
        for c in row.get("classes", []):
            tag_by_class.setdefault(c, row.get("entity_tag"))
    for rec in tables:
        if rec["entity_tag"] is None:
            rec["entity_tag"] = tag_by_class.get(rec["class"])

    # W1-01 factory variants whose vtable the db-only TD scan missed (classes
    # outside the db@@ namespace, e.g. global RGB_COLOUR) -> synthetic entries
    rtti_factory = _cfg.SCRATCH_DIR / "w1_01_unicorn" / "out" / "fm27_rtti_factory.json"
    have_vt = {int(t["vtable_va"], 16) for t in tables}
    have_cls = {t["class"] for t in tables}
    if rtti_factory.is_file():
        fac = json.loads(rtti_factory.read_text(encoding="utf-8"))
        for t in fac["tables"]:
            for v in t.get("variants") or []:
                vt = v.get("vtable_va")
                if vt is None or vt in have_vt or v["class_name"] in have_cls:
                    continue
                core = {}
                for k, sname in ((2, "slot02_get_set_prop"), (3, "slot03_refresh"),
                                 (5, "slot05_reg_prop"), (17, "slot17_read_archive"),
                                 (18, "slot18_read_alt"), (19, "slot19_read_server"),
                                 (20, "slot20_read_client"), (21, "slot21_write")):
                    sv = (v.get("slots") or {}).get(str(k))
                    if not sv:
                        continue
                    f = FUNCS_DIR / f"{sv:x}.c"
                    core[sname] = {
                        "va": hex(sv), "slot_va": hex(sv),
                        "func_start": hex(sv),
                        "ok": f.exists(), "file": f"funcs/{sv:x}.c" if f.exists() else None,
                        "why": None if f.exists() else "tiny non-db@@ class, not PE-slot scanned",
                    }
                    if f.exists():
                        slot_vas.add(sv)
                tables.append({
                    "table_type": t["table_id"],
                    "factory_cases": [t["table_id"]],
                    "class": v["class_name"],
                    "entity_tag": None,
                    "vtable_va": hex(vt),
                    "slot_count": len(v.get("slots") or {}),
                    "is_factory_case": True,
                    "core": core,
                    "synthetic_non_db": True,
                })
                have_vt.add(vt)
                have_cls.add(v["class_name"])

    # decompiled non-slot functions = curated hop1 targets
    hop1 = {}
    if FUNCS_DIR.is_dir():
        for p in sorted(FUNCS_DIR.glob("*.c")):
            va = int(p.stem, 16)
            if va in slot_vas:
                continue
            hop1[hex(va)] = {"va": hex(va), "file": f"funcs/{p.stem}.c",
                             "slot": "hop1", "lines": None}
    doc = {
        "status": "complete",
        "schema_version": SCHEMA_VERSION,
        "editor": census.get("editor"),
        "image_base": census.get("image_base"),
        "factory": census.get("factory"),
        "jump_table": census.get("jump_table"),
        "vtable_count": len(tables),
        "hop1_count": len(hop1),
        "hop1_functions": hop1,
        "tables": tables,
    }
    FM27_VT_INDEX.write_text(json.dumps(doc, indent=1, ensure_ascii=False),
                             encoding="utf-8")
    if verbose:
        print(f"[ext2] fm27_vtable_index: {len(tables)} vtables "
              f"({sum(1 for t in tables if t['is_factory_case'])} factory cases), "
              f"hop1={len(hop1)}")
    return doc


# --------------------------------------------------------------------------- #
# FM24 engine loading (read-only import; FM24 repo never written)
# --------------------------------------------------------------------------- #
def load_engine():
    if not T97_PATH.is_file() or not T108_PATH.is_file():
        raise FileNotFoundError(f"FM24 blueprint missing: {T97_PATH} / {T108_PATH}")
    spec = importlib.util.spec_from_file_location("t108_extract_4cc_v2", T108_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["t108_extract_4cc_v2"] = mod
    spec.loader.exec_module(mod)  # loads FM24 t97 into sys.modules too
    mod97 = sys.modules["t97_extract_4cc_mem"]
    return mod, mod97


def patch_paths(mod, mod97) -> None:
    mod97.T95_DIR = IDA_DIR
    mod97.FUNCS_DIR = FUNCS_DIR
    mod97.VTABLE_INDEX = FM27_VT_INDEX
    mod97.XML_COVERAGE = Path(str(_cfg.FM27_SCHEMA_INDEX))
    mod97.L3_SCHEMA = OUTDIR / "_no_l3_schema.json"  # validator -> available=False
    # FM27 slot naming (slot[2] unified get+set, slot[3] refresh; W1-01: archive
    # reader lives in slot[17], not FM24's slot[19])
    mod97.PROP_SLOTS = ("slot02_get_set_prop", "slot03_refresh")
    mod97.SLOT_RANK = {"slot02_get_set_prop": 0, "slot03_refresh": 1}
    mod.T95_DIR = IDA_DIR
    mod.FUNCS_DIR = FUNCS_DIR
    mod.T107_HELPERS = OUTDIR / "_no_t107_helpers.json"  # never reuse FM24 index
    mod.T97_OUT = OUTDIR


# --------------------------------------------------------------------------- #
# generic glue detection (FM27 addresses differ from FM24's fixed list)
# --------------------------------------------------------------------------- #
def detect_generic_helpers(mod97, fmap: dict, min_tables: int) -> set[int]:
    freq = fmap.get("helper_frequency") or {}
    generic = set()
    for h, rec in freq.items():
        try:
            va = int(h, 16)
        except ValueError:
            continue
        if rec.get("tables", 0) >= min_tables:
            generic.add(va)
    return generic


# --------------------------------------------------------------------------- #
# GET == SET consistency check (FM27 unified-handler edition)
# --------------------------------------------------------------------------- #
# FM27 architecture finding (ext2, 2026-11-28): the db:: property API is ONE
# virtual (slot[2], sig (this, code, variant**)) per class handling BOTH get and
# set through the same 4CC switch (slot[3] is "refresh derived data", not
# set_property as in FM24).  So instead of comparing slot02 vs slot03, the
# check records the t108 role tags (read/write/test) of every offset touched by
# the branch: a field whose write role targets the same offset that is read is
# L3-consistent; read-only/write-only is recorded honestly.


def _node_roles(node: dict) -> tuple[set, set, set]:
    writes, reads, tests = set(), set(), set()
    for k, rl in (node.get("roles") or {}).items():
        try:
            off = int(k, 16)
        except (TypeError, ValueError):
            continue
        rl = rl or []
        if "write" in rl:
            writes.add(off)
        if "read" in rl:
            reads.add(off)
        if "test" in rl:
            tests.add(off)
    return writes, reads, tests


def get_set_check(fmap: dict) -> dict:
    rows = []
    counts = Counter()
    for rec in fmap["tables"]:
        for code, cand in rec["fourccs"].items():
            variants = []
            node = cand
            while node is not None:
                variants.append(node)
                node = node.get("alt")
            all_w, all_r = set(), set()
            for v in variants:
                w, r, _t = _node_roles(v)
                all_w |= w
                all_r |= r
            # helper-resolved fields carry member roles separately
            for v in variants:
                for k, rl in (v.get("helper_member_roles") or {}).items():
                    try:
                        off = int(k, 16)
                    except (TypeError, ValueError):
                        continue
                    if "write" in (rl or []):
                        all_w.add(off)
                    if "read" in (rl or []):
                        all_r.add(off)
            primary = None
            for v in variants:
                if v.get("primary_off_int") is not None:
                    primary = v["primary_off_int"]
                    break
            if all_w and all_r:
                status = "rw_same_off" if all_w <= all_r or primary in all_w else "rw_mixed"
            elif all_w:
                status = "write_only"
            elif all_r:
                status = "read_only"
            else:
                status = "no_roles"
            counts[status] += 1
            rows.append({
                "table_type": rec["table_type"],
                "class": rec["class"],
                "fourcc": code,
                "status": status,
                "primary_off": hex(primary) if primary is not None else None,
                "write_offsets": [hex(o) for o in sorted(all_w)][:8],
                "read_offsets": [hex(o) for o in sorted(all_r)][:8],
                "slot": cand.get("slot"),
                "func_va": cand.get("func_va"),
            })
    return {"totals": dict(counts), "rows": rows}


# --------------------------------------------------------------------------- #
# static slot19/slot20 read plan (ordered mem-offset sequences)
# --------------------------------------------------------------------------- #
def static_read_plan(mod97) -> dict:
    """Ordered mem-offset sequence of slot19/slot20 per vtable.

    read_server/read_client do not dispatch on 4CC; they stream fields in wire
    order via Read(this + off, size) / member writes, so the C listing order is
    the wire-order hypothesis to join against Unicorn traces.
    """
    vt_index = json.loads(mod97.VTABLE_INDEX.read_text(encoding="utf-8"))
    cache = {}

    def get_func(file_rel):
        if not file_rel:
            return None
        if file_rel in cache:
            return cache[file_rel]
        p = mod97.T95_DIR / file_rel
        f = None
        if p.exists():
            try:
                f = mod97.CFunc(p, int(p.stem, 16))
            except ValueError:
                f = mod97.CFunc(p)
        cache[file_rel] = f
        return f

    DELEGATE = re.compile(
        r"^return\s+(?:\([^)]*\)\s*)?sub_([0-9A-Fa-f]+)\s*\(\s*(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*[,)]")

    def _ensure_cfunc(f):
        # CFunc skips alias bookkeeping when the signature has no parameters
        for attr, default in (("_bv_cache", {}), ("base_vars", {}), ("alias_defs", {}),
                              ("_base_candidates", []), ("code_vars", set()),
                              ("this_name", None)):
            if not hasattr(f, attr):
                setattr(f, attr, default)
        return f

    def collect(f, depth=0, seen=None):
        if seen is None:
            seen = set()
        rows = []
        if f is None or f.va in seen or depth > 2:
            return rows, False
        seen.add(f.va)
        _ensure_cfunc(f)
        if not f.params or getattr(f, "this_name", None) is None:
            # no `this` pointer -> no object-relative offsets to extract
            return rows, False
        for i, text in enumerate(f.clean):
            if not text.strip():
                continue
            for base, elem in f.base_vars_at(i).items():
                if base not in text:
                    continue
                for o in mod97.extract_offsets(text, base, elem, i + 1):
                    rows.append({
                        "line": i + 1,
                        "off_int": o["off_int"], "off": o["off"],
                        "width": o["width"], "c_type": o["c_type"],
                        "how": o["how"], "bitop": o.get("bitop"),
                        "depth": depth, "func": hex(f.va),
                    })
        # same-object tail delegation (thin wrapper -> real reader)
        for t in (t.strip() for t in f.clean):
            m = DELEGATE.match(t)
            if m and f.params and m.group(2) == f.params[0][0]:
                callee = int(m.group(1), 16)
                cf = get_func("funcs/%x.c" % callee)
                sub, ok = collect(cf, depth + 1, seen)
                rows.extend(sub)
                if ok:
                    break
        return rows, True

    out = []
    totals = Counter()
    for rec in vt_index["tables"]:
        entry = {"vtable_va": rec["vtable_va"], "class": rec["class"],
                 "table_type": rec["table_type"], "slots": {}}
        for slot in READ_SLOTS:
            core = rec["core"].get(slot) or {}
            f = get_func(core.get("file"))
            if f is None:
                entry["slots"][slot] = None
                continue
            rows, ok = collect(f)
            entry["slots"][slot] = {
                "func": core.get("va") or core.get("slot_va"),
                "ok": ok,
                "offsets": rows,
                "count": len(rows),
                "widths": dict(Counter(str(r["width"]) for r in rows)),
            }
            totals[slot] += len(rows)
        out.append(entry)
    return {"totals": dict(totals), "tables": out}


# --------------------------------------------------------------------------- #
# targeted gap-fill decompilation (idalib in-process)
# --------------------------------------------------------------------------- #
def gap_fill_decompile(vas: list[int], verbose: bool = True) -> int:
    """Decompile exactly the missing-subcall VAs into the funcs dir."""
    if not vas:
        return 0
    sys.path.insert(0, str(_cfg.IDA_LIB_DIR))
    import idapro  # noqa: E402
    import ida_auto  # noqa: E402
    import ida_funcs  # noqa: E402
    import ida_hexrays  # noqa: E402
    import ida_name  # noqa: E402

    t0 = time.time()
    rc = idapro.open_database(str(WORK_I64), False)
    if rc:
        print(f"[ext2] FATAL gap-fill open rc={rc}")
        return 0
    ida_auto.enable_auto(False)
    if not ida_hexrays.init_hexrays_plugin():
        idapro.close_database(False)
        return 0
    FUNCS_DIR.mkdir(parents=True, exist_ok=True)
    ok = 0
    for va in vas:
        if (FUNCS_DIR / f"{va:x}.c").exists():
            ok += 1
            continue
        f = ida_funcs.get_func(va)
        if f is None:
            ida_funcs.add_func(va)
            f = ida_funcs.get_func(va)
        if f is None:
            continue
        try:
            cf = ida_hexrays.decompile(f.start_ea)
            if cf is None:
                continue
            text = str(cf)
            (FUNCS_DIR / f"{f.start_ea:x}.c").write_text(text, encoding="utf-8")
            ok += 1
        except Exception:
            continue
    idapro.close_database(False)
    if verbose:
        print(f"[ext2] gap-fill decompiled {ok}/{len(vas)} VAs ({time.time()-t0:.0f}s)")
    return ok


# --------------------------------------------------------------------------- #
# main run
# --------------------------------------------------------------------------- #
def run(outdir: Path, generic_tables: int = 40) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    build_fm27_vtable_index()
    normalize_zero_arg_calls(FUNCS_DIR)
    mod, mod97 = load_engine()
    patch_paths(mod, mod97)

    n_files = len(list(FUNCS_DIR.glob("*.c")))
    print(f"[ext2] funcs available: {n_files} .c files")
    if n_files < 100:
        print("FATAL: ida batch output too small; run scripts/ext2_ida_batch.py first")
        return 2

    fmap = None
    for round_no in range(3):
        # pass 1 (first round only): no generic exclusion -> measure helper spread
        if round_no == 0:
            mod97.GENERIC_HELPERS = set()
            mod.GENERIC_HELPERS = set()
            fmap = mod.build_v2(verbose=True)
            generic = detect_generic_helpers(mod97, fmap, generic_tables)
            print(f"[ext2] generic glue candidates (>= {generic_tables} tables): "
                  f"{sorted(hex(v) for v in generic)}")
            if generic:
                mod97.GENERIC_HELPERS = generic
                mod.GENERIC_HELPERS = generic
        fmap = mod.build_v2(verbose=False)
        missing = fmap.get("missing_subcalls") or []
        todo = []
        seen = set()
        for m in missing:
            va = m.get("va")
            if not va:
                continue
            v = int(va, 16)
            if v in seen or (FUNCS_DIR / f"{v:x}.c").exists():
                continue
            seen.add(v)
            todo.append(v)
        # round >=1: also decompile helpers left as helper_computed without files
        if round_no >= 1:
            for rec in fmap["tables"]:
                for cand in rec["fourccs"].values():
                    node = cand
                    while node is not None:
                        if node.get("access_kind") == "helper_computed":
                            for h in node.get("helper_calls") or []:
                                try:
                                    hv = int(h, 16)
                                except ValueError:
                                    continue
                                if hv not in seen and not (FUNCS_DIR / f"{hv:x}.c").exists():
                                    seen.add(hv)
                                    todo.append(hv)
                        node = node.get("alt")
        print(f"[ext2] round {round_no}: missing_subcalls={len(missing)} "
              f"newly-decompilable={len(todo)}")
        if not todo:
            if round_no == 0:
                continue  # round 1 adds the helper_computed gap-fill sweep
            break
        gap_fill_decompile(todo)
        normalize_zero_arg_calls(FUNCS_DIR, verbose=False)

    generic = detect_generic_helpers(mod97, fmap, generic_tables)
    fmap["generic_helpers"] = [hex(v) for v in sorted(generic)]
    fmap["schema_id"] = "fm27.ext2.fourcc_mem_map"
    fmap["schema_version"] = SCHEMA_VERSION
    fmap["generated_by"] = "ext2_extract_4cc_l3"
    fmap["inputs"]["fm27_vtable_index"] = {
        "path": str(FM27_VT_INDEX), "sha256": sha256_of(FM27_VT_INDEX)}

    # EXT-2 extras
    gs = get_set_check(fmap)
    fmap["get_set_check"] = gs["totals"]
    plan = static_read_plan(mod97)

    out_map = outdir / "fourcc_mem_map.json"
    out_map.write_text(json.dumps(fmap, indent=1, ensure_ascii=False), encoding="utf-8")
    (outdir / "get_set_check.json").write_text(json.dumps(gs, indent=1, ensure_ascii=False),
                                               encoding="utf-8")
    (outdir / "static_read_plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False),
                                                  encoding="utf-8")

    n_tables = fmap["table_count"]
    n_4cc = fmap["unique_fourcc_count"]
    direct = sum(1 for r in fmap["tables"] for c in r["fourccs"].values()
                 if c.get("access_kind") in ("direct_field", "bitfield", "subobj_deref",
                                             "resolved_via_helper"))
    print(f"[ext2] DONE {time.time()-t0:.0f}s tables={n_tables} 4cc={n_4cc} "
          f"resolved={direct} get_set={gs['totals']}")
    return 0 if n_tables >= 200 and n_4cc >= 2000 else 1


def selftest() -> int:
    ok = True
    for p in (CENSUS, IDA_VT_INDEX, FM27_VT_INDEX if FM27_VT_INDEX.exists() else CENSUS):
        if not p.is_file():
            print(f"FAIL missing {p}")
            ok = False
    if not T97_PATH.is_file():
        print(f"FAIL missing FM24 blueprint {T97_PATH}")
        ok = False
    n = len(list(FUNCS_DIR.glob("*.c"))) if FUNCS_DIR.is_dir() else 0
    print(f"funcs={n}")
    if n < 100:
        print("FAIL funcs dir too small (run scripts/ext2_ida_batch.py)")
        ok = False
    if ok:
        mod, mod97 = load_engine()
        patch_paths(mod, mod97)
        f = mod97.CFunc(next(FUNCS_DIR.glob("*.c")))
        brs = f.find_branches()
        print(f"engine loads; sample parse {f.name}: params={len(f.params)} branches={len(brs)}")
        if not hasattr(mod, "build_v2"):
            print("FAIL t108 engine missing build_v2")
            ok = False
        idx = json.loads(FM27_VT_INDEX.read_text(encoding="utf-8")) if FM27_VT_INDEX.exists() else None
        if idx is not None:
            # dedicated factory cases covered via factory_cases lists (shared
            # vtables such as tt65/67/68/69 -> one class are counted per id)
            covered = set()
            for t in idx["tables"]:
                covered.update(t.get("factory_cases") or [])
            print(f"dedicated factory-case coverage: {len(covered)}/63 ids")
            if len(covered) < 63:
                print("FAIL factory case coverage too low")
                ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="FM27 4CC<->mem_off L3 extraction v2.")
    ap.add_argument("--outdir", type=Path, default=OUTDIR)
    ap.add_argument("--generic-tables", type=int, default=40,
                    help="helper hit by >= N classes counts as generic glue")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run(args.outdir, args.generic_tables)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
