#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext3_ida_fill - EXT-3 manifest builder + single-session idalib gap-fill.

``--manifest``  pure-static build of every VA that EXT-3 needs decompiled but
                EXT-2's corpus lacks. Three sources (no idalib needed):

  A. big3 helper chains   - for the 279 ``soft`` codes of club/comp/ntc/nation
                            (big3_field_rows.json x fourcc_mem_map.json), the
                            candidate's owning function plus every ``sub_*``
                            callee in its case body window (1 hop);
  B. hard-enum sites      - ``editor.exe`` immediate-constant sites of the 15
                            FM27 hard-enum 4CCs (ext3_lib.PEMap.imm_sites),
                            resolved to owning functions;
  C. extra-table members  - ``table_extra_3/9/24`` name strings in the PE and
                            their rip-relative ``lea`` xref owner functions.

``--fill``      opens the EXT-2 work copy of the IDA database (read-only
                reuse: ``scratch/ext2_l3_semantics/fm27_editor_work.i64``) in a
                single idalib session and writes every missing pseudocode file
                to ``scratch/ext3_deep_closure/out/ida/funcs/<start:x>.c``.
                EXT-2's corpus is never modified.

Usage
-----
    py -V:3.12 -I -B scripts/ext3_ida_fill.py --manifest
    py -V:3.12 -I -B scripts/ext3_ida_fill.py --selftest
    py -V:3.12 -I -B scripts/ext3_ida_fill.py --fill

Exit codes: 0 = ok, 1 = missing inputs / partial fill, 2 = usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import json
import re
import struct
import sys
import time
from pathlib import Path

import ext3_lib as L

MANIFEST = L.EXT3_WORK / "idamanifest.json"

HARD_ENUM_CODES = ["crrp", "mdbj", "mdjz", "mdjc", "mdnj", "mj+c", "subs", "ovrl",
                   "nprl", "Posi", "foms", "pfms", "sfms", "afms", "dfms"]
EXTRA_MEMBERS = ["table_extra_3", "table_extra_9", "table_extra_24"]
SOFT_BUCKETS = {"hit_confirmed_computed_or_ui", "hit_helper_computed",
                "hit_delegated_or_empty"}


def build_manifest(pem: L.PEMap | None = None) -> dict:
    pem = pem or L.PEMap()
    corpus = L.CCorpus([L.EXT2_FUNCS], pem)

    # --- A. big3 soft-code helper chains -----------------------------------
    rows = L.load_json(L.BIG3_ROWS)["rows"]
    fmap = L.load_json(L.FOURCC_MAP)
    by_class = {r["class"]: r["fourccs"] for r in fmap["tables"]}
    cand_by_code = {}
    for r in rows:
        if r.get("bucket") not in SOFT_BUCKETS:
            continue
        cand_by_code.setdefault((r["entity"], r["code"]), r)
    func_of_candidate = {}
    for r in rows:
        key = (r["entity"], r["code"])
        if key not in cand_by_code:
            continue
        fa = r.get("func_va")
        if fa:
            func_of_candidate[key] = int(fa, 16)

    big3_needs: dict[int, str] = {}
    for (ent, code), r in cand_by_code.items():
        fa = r.get("func_va")
        if not fa:
            continue
        fva = int(fa, 16)
        if not corpus.has(fva):
            big3_needs[fva] = f"big3:{ent}:{code}:candidate_fn"
            continue
        text = corpus.get(fva)
        body = corpus.body_window(text, r.get("line_no") or 1, 60)
        body_text = "\n".join(body)
        for c in corpus.callees(body_text)[:8]:
            if not corpus.has(c):
                big3_needs.setdefault(c, f"big3:{ent}:{code}:hop1")
    # also: the big shared handler bodies referenced via `via` delegates
    for r in rows:
        if r.get("bucket") not in SOFT_BUCKETS:
            continue
        via = r.get("helper_chain") or []
        for h in via:
            hv = h.get("helper_va")
            if hv and not corpus.has(int(hv, 16)):
                big3_needs.setdefault(int(hv, 16), f"big3:{r['entity']}:{r['code']}:helper_chain")

    # --- B. hard-enum immediate sites --------------------------------------
    enum_values = {L.cc_int(c): c for c in HARD_ENUM_CODES}
    sites = pem.imm_sites(set(enum_values))
    enum_needs: dict[int, str] = {}
    enum_site_index = {}
    for v, lst in sites.items():
        enum_site_index[hex(v)] = [hex(s) for s in lst]
        for s in lst:
            owner = pem.owner_func(s)
            if owner is not None and not corpus.has(owner):
                enum_needs.setdefault(owner, f"enum:{enum_values[v]}:owner")

    # --- C. extra-table member strings -------------------------------------
    extra_needs: dict[int, str] = {}
    extra_report = {}
    xrefs = pem.build_lea_xrefs()
    # FM27 builds member names at runtime from the shared template
    # "table_extra_" (editor.exe .udata 0x141d41054) + decimal suffix.
    tmpl_va = None
    for vs, sz, fo, sec in pem.sections:
        if sec not in (".udata", ".rdata", ".sdata", ".data"):
            continue
        i = pem.raw.find(b"table_extra_\x00", fo, fo + sz)
        if i >= 0:
            tmpl_va = pem.base + vs + (i - fo)
            break
    extra_report["__template__"] = {"string_va": hex(tmpl_va) if tmpl_va else None}
    if tmpl_va is not None:
        for site in xrefs.get(tmpl_va, []):
            owner = pem.owner_func(site)
            extra_report["__template__"].setdefault("sites", []).append(
                {"site": hex(site), "owner": hex(owner) if owner else None})
            if owner is not None and not corpus.has(owner):
                extra_needs.setdefault(owner, "extra:template:owner")
    for name in EXTRA_MEMBERS:
        needle = name.encode("ascii") + b"\x00"
        blob_va = None
        for vs, sz, fo, sec in pem.sections:
            if sec not in (".udata", ".rdata", ".sdata", ".data", ".rodata"):
                continue
            i = pem.raw.find(needle, fo, fo + sz)
            if i >= 0:
                blob_va = pem.base + vs + (i - fo)
                break
        info = {"string_va": hex(blob_va) if blob_va else None, "sites": []}
        if blob_va is not None:
            for site in xrefs.get(blob_va, []):
                owner = pem.owner_func(site)
                info["sites"].append({"site": hex(site), "owner": hex(owner) if owner else None})
                if owner is not None and not corpus.has(owner):
                    extra_needs.setdefault(owner, f"extra:{name}:owner")
        extra_report[name] = info

    # --- D. special-member descriptor candidates ---------------------------
    # descriptor of "table_for_old_save_" (.udata 0x141d3b008) is preceded by
    # three function pointers; same family expected to serve the extra tables.
    desc_needs: dict[int, str] = {}
    for va, tag in ((0x140E55E10, "extra_desc_ptr0"), (0x140E55E20, "extra_desc_ptr1"),
                    (0x140E55E30, "extra_desc_ptr2"), (0x141B1BE90, "extra_desc_ptr3")):
        if not corpus.has(va):
            desc_needs.setdefault(va, f"desc:{tag}")

    manifest = {
        "schema_version": 1,
        "generated_by": "ext3_ida_fill --manifest",
        "big3_missing": {hex(k): v for k, v in sorted(big3_needs.items())},
        "enum_missing": {hex(k): v for k, v in sorted(enum_needs.items())},
        "enum_imm_sites": enum_site_index,
        "extra_missing": {hex(k): v for k, v in sorted(extra_needs.items())},
        "desc_missing": {hex(k): v for k, v in sorted(desc_needs.items())},
        "extra_strings": extra_report,
    }
    all_missing = sorted(set(big3_needs) | set(enum_needs) | set(extra_needs) | set(desc_needs))
    manifest["all_vas"] = [hex(v) for v in all_missing]
    L.write_json(MANIFEST, manifest)
    print(f"[manifest] big3={len(big3_needs)} enum={len(enum_needs)} "
          f"extra={len(extra_needs)} total={len(all_missing)} -> {MANIFEST}")
    return manifest


def fill(manifest_path: Path = MANIFEST) -> int:
    man = L.load_json(manifest_path)
    vas = [int(v, 16) for v in man["all_vas"]]
    if not vas:
        print("[fill] nothing to do")
        return 0
    i64 = L.EXT2_OUT.parent / "fm27_editor_work.i64"
    if not i64.is_file():
        print(f"FATAL missing work i64 {i64}")
        return 2
    funcs_dir = L.EXT3_FUNCS
    funcs_dir.mkdir(parents=True, exist_ok=True)

    sys.path.insert(0, str(_cfg.IDA_LIB_DIR))
    import idapro  # noqa: E402
    import ida_auto  # noqa: E402
    import ida_funcs  # noqa: E402
    import ida_hexrays  # noqa: E402
    import ida_name  # noqa: E402
    import ida_ua  # noqa: E402

    t0 = time.time()
    print(f"[fill] opening {i64} ...", flush=True)
    rc = idapro.open_database(str(i64), False)
    print(f"[fill] open_database rc={rc} elapsed={time.time() - t0:.1f}s", flush=True)
    if rc:
        return 2
    ida_auto.enable_auto(False)
    if not ida_hexrays.init_hexrays_plugin():
        idapro.close_database(False)
        return 2

    owner = pem_owner_fn()

    misses: list[dict] = []
    done = 0
    for va in vas:
        f = ida_funcs.get_func(va)
        start = f.start_ea if f is not None else owner(va)
        if start is None:
            misses.append({"va": hex(va), "why": "no function"})
            continue
        out = funcs_dir / f"{start:x}.c"
        if out.is_file():
            done += 1
            continue
        try:
            cf = ida_hexrays.decompile(start, flags=ida_hexrays.DECOMP_NO_WAIT)
            if cf is None:
                cf = ida_hexrays.decompile(start)
            if cf is None:
                misses.append({"va": hex(start), "why": "decompile None"})
                continue
            text = str(cf)
            out.write_text(text, encoding="utf-8")
            done += 1
        except Exception as exc:  # noqa: BLE001 - record and continue
            misses.append({"va": hex(start), "why": str(exc)[:200]})
    idapro.close_database(False)
    doc = {"status": "complete" if not misses else "partial",
           "requested": len(vas), "written": done,
           "misses": misses, "elapsed_sec": round(time.time() - t0, 1)}
    L.write_json(L.EXT3_OUT / "ida_fill_result.json", doc)
    print(f"[fill] requested={len(vas)} written={done} misses={len(misses)} "
          f"elapsed={doc['elapsed_sec']}s")
    return 0 if not misses else 1


def pem_owner_fn():
    pem = L.PEMap()

    def owner(va: int) -> int | None:
        r = pem.unwind_ranges()
        import bisect

        i = bisect.bisect_right(r, (va, 1 << 62)) - 1
        if i >= 0 and r[i][0] <= va < r[i][1]:
            return r[i][0]
        return None

    return owner


def selftest() -> int:
    ok = True
    for p in (L.BIG3_ROWS, L.FOURCC_MAP):
        if not p.is_file():
            print(f"FAIL missing {p}")
            ok = False
    if not Path(str(_cfg.EDITOR_EXE)).is_file():
        print(f"FAIL missing editor.exe { _cfg.EDITOR_EXE}")
        ok = False
    if MANIFEST.is_file():
        man = L.load_json(MANIFEST)
        if not isinstance(man.get("all_vas"), list):
            print("FAIL manifest malformed")
            ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="EXT-3 idalib manifest + gap-fill.")
    ap.add_argument("--manifest", action="store_true")
    ap.add_argument("--fill", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.manifest:
        build_manifest()
        return 0
    if args.fill:
        return fill()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
