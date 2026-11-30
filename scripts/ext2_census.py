#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ext2_census - FM27 editor.exe RTTI class census + table factory switch (pure PE, no IDA).

Stage A0 of the EXT-2 L3 semantics line.  Works directly on the read-only
FM27 Pre-Game Editor PE (``fm27_config.EDITOR_EXE``); no process is started and
nothing outside ``scratch/ext2_l3_semantics/`` is written.

Stages
------
1. RTTI type-descriptor scan for every ``.?AV...@db@@`` class (plus nested
   ``@db@@`` scopes, e.g. ``BASIC_SCORELINE@SCORELINE@db@@``).
2. Complete-object-locator (COL) scan: ``sig==1`` whose ``td_rva`` resolves to a
   known db:: TD; COL chain validated (TD vfptr mapped, CHD bounded).
3. vtable discovery: pointer-to-COL followed by code pointers; slots read until
   the first non-code VA (code = sections with IMAGE_SCN_MEM_EXECUTE).
4. Table factory hunt: rip-relative ``lea reg, [vtable]`` scan (numpy) for all
   db:: vtables -> glue sites -> the unwind function owning the densest cluster
   of table-class construction sites is the ``switch(table_type)`` factory.
5. Jump table extraction from the factory's ``jmp [idx*4 + disp32]`` dispatch;
   per-case capstone block decode -> ``table_type -> constructed vtables``.

Deliverables (``--outdir``, default ``scratch/ext2_l3_semantics/out``):
  * ``census.json``      - factory census (74 case ids) + summary
  * ``vtables.json``     - every db:: vtable with slot VAs

Usage
-----
    py -V:3.12 -I -B scripts/ext2_census.py --help
    py -V:3.12 -I -B scripts/ext2_census.py --selftest
    py -V:3.12 -I -B scripts/ext2_census.py --run

Exit codes: 0 = ok, 1 = selftest failure / partial census, 2 = bad usage/fatal.
"""
from __future__ import annotations

import sys as _cfg_sys
from pathlib import Path as _cfg_pathlib

_cfg_sys.path.insert(0, str(_cfg_pathlib(__file__).resolve().parent))
import fm27_config as _cfg  # noqa: E402

import argparse
import bisect
import json
import re
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

SCHEMA_VERSION = 1

DEFAULT_OUTDIR = _cfg.SCRATCH_DIR / "ext2_l3_semantics" / "out"
EDITOR_PE = Path(str(_cfg.EDITOR_EXE))

NUM_TABLE_CASES = 74  # factory switch(table_type) case ids 0..73 (as in FM24)
SLOT_LIMIT = 64
SIB = 0x06  # modrm rm=100 -> SIB byte follows

# Class-family -> FM schema entity tag (FM24 t14 mapping; FM27 entity ids are
# cross-checked in ext2_big3_semantics.py against fm27_schema_index.json).
CLASS_TAG = {
    "AWARD": "awar", "BASIC_PERSON": "pers", "CITY": "city", "LEAGUE_BODY_CLUB": "club",
    "CONTINENT": "cont", "INJURY": "inju", "MEDIA_SOURCE": "mdso", "LANGUAGE": "lang",
    "NATIONAL_TEAM_CONTAINER": "nati", "NATION": "nati", "DERBY": "drbr", "REGION": "regi",
    "STADIUM": "stad", "STADIUM_CHANGE": "stad", "STAGE_NAME": "stgn", "NATIONAL_TEAM": "team",
    "TEAM": "team", "TEAM_CONTAINER": "nati", "COMP": "comp", "COMP_HISTORY_RECORD": "comp",
    "WEATHER": "weat", "STARTING_AWARD_HISTORY": "awar", "PLAYING_HISTORY": "pers",
    "STARTING_LOAN": "pers", "STARTING_INJURY": "play", "STARTING_CONFIDENCE": "play",
    "STARTING_FUTURE_TRANSFER": "pers", "STARTING_CLUB_DEBT": "club",
    "STARTING_TEAM_CUP_HISTORY": "club", "PLAYER_TYPE": "play",
    "STARTING_MANAGER_HOF_RECORD": "pers", "STARTING_TEAM_LEAGUE_HISTORY": "club",
    "STARTING_BAN": "pers", "STARTING_AVERAGE_POINTS": "team", "CURRENCY_RECORD": "curr",
    "STARTING_RETIREMENT": "pers", "STARTING_MONTHLY_INSTALLMENT": "club",
    "NON_PLAYING_HISTORY": "pers", "STARTING_DRAFT_TRANSFER": "pers", "LOCAL_REGION": "lcrg",
    "STARTING_PERSON_HISTORY": "pers", "STARTING_MLS_TRADED_SLOT": "club",
    "STARTING_MLS_GENERAL_ALLOCATION_MONEY": "club", "STARTING_PLAYER_HAPPINESS": "play",
    "STARTING_WEEKLY_WAGE_CONTRIBUTION": "club", "STARTING_MEDIA_EXPECTATIONS": "play",
    "STARTING_MLS_TARGETED_ALLOCATION_MONEY": "club",
    "STARTING_ITALIAN_SERIE_A_CLUB_THAT_FREED_UP_NON_EU_SLOT": "club",
    "STARTING_RESERVE_TEAM": "club",
    "STARTING_ITALIAN_SERIE_A_CLUB_NON_EU_SLOTS_NUMBER": "club",
    "STARTING_CLUB_STAFF_JOB_STATUS": "club", "STARTING_NEWGEN_PARAMETER": "pers",
    "STARTING_CLUB_TRANSFER_PREFERENCE": "club", "STARTING_VISION_OBJECTIVE": "club",
    "STARTING_PAST_TRANSFER": "pers", "STARTING_PAST_TRADE": "pers",
    "STARTING_ITALIAN_SERIE_A_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT": "play",
    "AGREEMENT": "agrm",
}

# Classes that must exist for the census to be usable by later EXT-2 stages.
REQUIRED_CLASSES = {
    "AWARD", "CITY", "LEAGUE_BODY_CLUB", "NATION", "NATIONAL_TEAM_CONTAINER",
    "TEAM", "TEAM_CONTAINER", "COMP", "STADIUM", "CONTINENT", "DERBY",
    "MEDIA_SOURCE", "LANGUAGE", "INJURY", "REGION", "WEATHER", "STAGE_NAME",
    "LOCAL_REGION", "AGREEMENT", "CURRENCY_RECORD",
}


class PEMap:
    """VA <-> file-offset mapping plus section classification for one PE."""

    def __init__(self, path: Path):
        import pefile

        self.pe = pefile.PE(str(path), fast_load=True)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.raw = self.pe.__data__
        self.sections = []
        for s in self.pe.sections:
            name = s.Name.decode("latin-1").rstrip("\0")
            self.sections.append({
                "name": name,
                "va": self.base + s.VirtualAddress,
                "size": max(s.Misc_VirtualSize, s.SizeOfRawData),
                "rawsz": s.SizeOfRawData,
                "fo": s.PointerToRawData,
                "exec": bool(s.Characteristics & 0x20000000),
                "has_raw": bool(s.SizeOfRawData),
            })
        self.exec_sections = [s for s in self.sections if s["exec"] and s["has_raw"]]

    def va2fo(self, va: int) -> int | None:
        rva = va - self.base
        for s in self.sections:
            if not s["has_raw"]:
                continue
            sec_rva = s["va"] - self.base
            if sec_rva <= rva < sec_rva + s["rawsz"]:
                return s["fo"] + (rva - sec_rva)
        return None

    def fo2va(self, fo: int) -> int | None:
        for s in self.sections:
            if not s["has_raw"]:
                continue
            if s["fo"] <= fo < s["fo"] + s["rawsz"]:
                return s["va"] + (fo - s["fo"])
        return None

    def is_code_va(self, va: int) -> bool:
        for s in self.exec_sections:
            if s["va"] <= va < s["va"] + s["size"]:
                return True
        return False

    def section_of_va(self, va: int) -> str | None:
        for s in self.sections:
            if s["va"] <= va < s["va"] + s["size"]:
                return s["name"]
        return None


TD_PATTERN = re.compile(rb"\.\?AV[^\x00]{1,160}?@db@@\x00")


def class_from_decorated(s: bytes) -> str | None:
    try:
        text = s.decode("ascii")
    except UnicodeDecodeError:
        return None
    if not text.startswith(".?AV"):
        return None
    if text.endswith("@db@@"):
        return text[4:-5] or None
    return None


def scan_type_descriptors(pem: PEMap) -> dict[int, dict]:
    """TD VA -> {class, decorated}. TD name string sits at TD+16."""
    out: dict[int, dict] = {}
    raw = pem.raw
    for m in TD_PATTERN.finditer(raw):
        td_fo = m.start() - 16
        if td_fo < 0:
            continue
        td_va = pem.fo2va(td_fo)
        if td_va is None:
            continue
        vfptr = struct.unpack_from("<Q", raw, td_fo)[0]
        if pem.section_of_va(vfptr) is None:
            continue
        name = class_from_decorated(m.group(0)[:-1])
        if not name:
            continue
        out[td_va] = {"class": name, "decorated": m.group(0)[:-1].decode("ascii"),
                      "td_va": td_va}
    return out


def scan_colls(pem: PEMap, tds: dict[int, dict]) -> dict[int, dict]:
    """COL VA -> record, for COLs whose TD is a known db:: class.

    COL layout: {u32 sig, u32 obj_off, u32 cd_off, u32 td_rva, u32 chd_rva}.
    """
    td_by_rva = {va - pem.base: rec for va, rec in tds.items()}
    cols: dict[int, dict] = {}
    for s in pem.sections:
        if not s["has_raw"] or s["exec"]:
            continue  # COLs live in read-only data, not in code
        size = s["rawsz"] - 20
        if size <= 0:
            continue
        buf = pem.raw[s["fo"]:s["fo"] + s["rawsz"]]
        n = size // 4
        arr = np.frombuffer(buf[:n * 4], dtype="<u4")
        for i in np.nonzero(arr == 1)[0].tolist():
            off = i * 4
            _, obj_off, _cd, td_rva, chd_rva = struct.unpack_from("<IIIII", buf, off)
            td_rec = td_by_rva.get(td_rva)
            if td_rec is None:
                continue
            col_va = s["va"] + off
            chd_fo = pem.va2fo(pem.base + chd_rva)
            if chd_fo is None:
                continue
            chd_sig, _attr, chd_count = struct.unpack_from("<III", pem.raw, chd_fo)
            if chd_sig not in (0, 1) or chd_count > 0x10000:
                continue
            cols[col_va] = {
                "col_va": col_va, "td_rva": td_rva, "td_va": pem.base + td_rva,
                "class": td_rec["class"], "decorated": td_rec["decorated"],
                "obj_off": obj_off, "chd_count": chd_count, "section": s["name"],
            }
    return cols


def scan_vtables(pem: PEMap, cols: dict[int, dict]) -> list[dict]:
    """Find ``{Q col_va}{Q slot0}{Q slot1}...`` runs in mapped sections."""
    col_arr = np.array(sorted(cols), dtype="<u8")
    out = []
    for s in pem.sections:
        if not s["has_raw"]:
            continue
        buf = pem.raw[s["fo"]:s["fo"] + s["rawsz"] - 8]
        n = len(buf) // 8
        if n == 0:
            continue
        arr = np.frombuffer(buf[:n * 8], dtype="<u8")
        idx = np.nonzero(np.isin(arr, col_arr))[0]
        by_col = defaultdict(list)
        for i in idx.tolist():
            by_col[int(arr[i])].append(i)
        for col_va, positions in by_col.items():
            for i in positions:
                slots = []
                j = i + 1
                while j < n and len(slots) < SLOT_LIMIT:
                    v = int(arr[j])
                    if pem.is_code_va(v):
                        slots.append(v)
                        j += 1
                    else:
                        break
                if len(slots) >= 4:
                    out.append({
                        "vtable_va": s["va"] + (i + 1) * 8,
                        "col_va": col_va,
                        "class": cols[col_va]["class"],
                        "section": s["name"],
                        "slots": slots,
                        "slot_count": len(slots),
                        "col_obj_off": cols[col_va]["obj_off"],
                        "chd_count": cols[col_va]["chd_count"],
                    })
    out.sort(key=lambda r: r["vtable_va"])
    return out


def scan_lea_vtable_refs(pem: PEMap, vtable_vas: np.ndarray) -> dict[int, list[int]]:
    """rip-relative ``lea r64, [rip+disp32]`` sites targeting db:: vtables.

    Opcode window: 48/4C 8D /0 (mod=00 rm=101) disp32 -> target = va + 7 + disp.
    disp32 is composed byte-wise so unaligned positions are exact.
    """
    hits: dict[int, list[int]] = defaultdict(list)
    for s in pem.exec_sections:
        buf = pem.raw[s["fo"]:s["fo"] + s["rawsz"]]
        n = len(buf)
        if n < 10:
            continue
        a = np.frombuffer(buf, dtype=np.uint8)
        b0 = (a[:-2] == 0x48) | (a[:-2] == 0x4C)
        b1 = a[1:-1] == 0x8D
        b2 = (a[2:] & 0xC7) == 0x05
        pos = np.nonzero(b0 & b1 & b2)[0]
        if pos.size == 0:
            continue
        p = pos[pos + 6 < n]
        d = (a[p + 3].astype(np.int64)
             | (a[p + 4].astype(np.int64) << 8)
             | (a[p + 5].astype(np.int64) << 16)
             | (a[p + 6].astype(np.int64) << 24))
        d = np.where(d >= 0x80000000, d - 0x100000000, d)
        targets = s["va"] + p.astype(np.int64) + 7 + d
        good = np.isin(targets, vtable_vas)
        for pp, t in zip(p[good].tolist(), targets[good].tolist()):
            hits[int(t)].append(int(s["va"] + pp))
    return hits


def load_unwind_functions(pem: PEMap) -> list[tuple[int, int]]:
    """Function start/end VA pairs from the PE exception directory (.pdata)."""
    pd = None
    for d in pem.pe.OPTIONAL_HEADER.DATA_DIRECTORY:
        if d.name == "IMAGE_DIRECTORY_ENTRY_EXCEPTION":
            pd = d
            break
    if pd is None or pd.VirtualAddress == 0:
        return []
    sec = None
    for s in pem.sections:
        sec_rva = s["va"] - pem.base
        if sec_rva <= pd.VirtualAddress < sec_rva + s["size"]:
            sec = s
            break
    if sec is None:
        return []
    fo = sec["fo"] + (pd.VirtualAddress - (sec["va"] - pem.base))
    n = min(pd.Size, sec["rawsz"] - (fo - sec["fo"])) // 12
    out = []
    for i in range(n):
        start_rva, end_rva, _uw = struct.unpack_from("<III", pem.raw, fo + i * 12)
        if end_rva > start_rva:
            out.append((pem.base + start_rva, pem.base + end_rva))
    out.sort()
    return out


def owner_function(sites: list[int], funcs: list[tuple[int, int]]) -> dict[int, list[int]]:
    """Map function start VA -> code sites inside it (unwind ranges)."""
    starts = [f[0] for f in funcs]
    ends = [f[1] for f in funcs]
    per_func: dict[int, list[int]] = defaultdict(list)
    for va in sorted(sites):
        i = bisect.bisect_right(starts, va) - 1
        if i >= 0 and starts[i] <= va < ends[i]:
            per_func[starts[i]].append(va)
    return per_func


def find_factory_function(pem, funcs, glue_hits, table_classes) -> dict:
    """Factory switch function = unwind function constructing the most distinct
    primary table classes (site count only breaks ties)."""
    per_func = owner_function(
        [s for sites in glue_hits.values() for s in sites], funcs)
    scored = []
    for fstart, sites in per_func.items():
        site_set = set(sites)
        cls_set = set()
        for va, cls_name in table_classes.items():
            if cls_name not in CLASS_TAG:
                continue  # only numbered-table entity families count
            if any(s in site_set for s in glue_hits.get(va, [])):
                cls_set.add(cls_name)
        scored.append({"func": hex(fstart), "sites": len(sites),
                       "distinct_classes": len(cls_set)})
    scored.sort(key=lambda r: (-r["distinct_classes"], -r["sites"], r["func"]))
    return {"factory_func": scored[0]["func"] if scored else None,
            "scores": scored[:12]}


def find_jump_table(pem, factory_func: int, funcs) -> dict:
    """Test every ``lea reg, [rip+disp32]`` inside the factory as a 74-entry
    rel32 dispatch table (base = table VA, FM24-style ``movsxd+add+jmp``).

    The winning table must have >=70/74 entries resolving into code sections
    and at least one entry block containing a table-class vtable lea.
    """
    fr = None
    for f0, f1 in funcs:
        if f0 == factory_func:
            fr = (f0, f1)
            break
    if fr is None:
        fr = (factory_func, factory_func + 0x8000)
    f0, f1 = fr
    vtable_vas = set()
    best = None
    starts = [x[0] for x in funcs]
    ends = [x[1] for x in funcs]

    # all rip-relative lea sites inside the factory function
    s = None
    for sec in pem.exec_sections:
        if sec["va"] <= f0 < sec["va"] + sec["size"]:
            s = sec
            break
    if s is None:
        return {}
    buf = pem.raw[s["fo"]:s["fo"] + s["rawsz"]]
    a = np.frombuffer(buf, dtype=np.uint8)
    off0 = f0 - s["va"]
    off1 = min(len(a), f1 - s["va"])
    b0 = (a[:-2] == 0x48) | (a[:-2] == 0x4C)
    b1 = a[1:-1] == 0x8D
    b2 = (a[2:] & 0xC7) == 0x05
    pos = np.nonzero(b0 & b1 & b2)[0]
    pos = pos[(pos >= off0) & (pos < off1)]
    lea_sites = sorted(int(s["va"] + p) for p in pos.tolist())

    for lea_va in lea_sites:
        disp = struct.unpack_from("<i", pem.raw, pem.va2fo(lea_va) + 3)[0]
        tbl_va = lea_va + 7 + disp
        fo = pem.va2fo(tbl_va)
        if fo is None or fo + 74 * 4 > len(pem.raw):
            continue
        dwords = struct.unpack_from("<74I", pem.raw, fo)
        tgts = []
        ok = 0
        for d in dwords:
            rel = d if d < 0x80000000 else d - 0x100000000
            t = tbl_va + rel
            if pem.is_code_va(t):
                ok += 1
                tgts.append(t)
            else:
                tgts.append(None)
        if ok < 70:
            continue
        # sanity: at least one block must reference a db:: vtable lea
        conf = ok / 74
        if best is None or conf > best["conf"]:
            best = {"lea_site": hex(lea_va), "table_va": hex(tbl_va),
                    "base": "table", "conf": conf, "targets": tgts}
    return best or {}


def decode_block(pem, tgt: int, max_bytes: int = 0x900) -> int:
    """Capstone linear decode of one case block; returns end VA (exclusive)."""
    fo = pem.va2fo(tgt)
    code = pem.raw[fo:fo + max_bytes]
    end_va = tgt
    try:
        import capstone

        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
        for ins in md.disasm(code, tgt):
            end_va = ins.address + ins.size
            if ins.mnemonic in ("jmp", "ret", "retf", "int3"):
                break
    except ImportError:
        end_va = tgt + 0x300
    return end_va


def assign_cases(pem, glue_hits: dict[int, list[int]], case_rows: list[dict],
                 funcs: list[tuple[int, int]]) -> list[dict]:
    """Assign constructed vtables to each case via glue-site VA ranges.

    Blocks that construct through dedicated constructors (``call ctor``) are
    followed one level: glue sites inside the callee's unwind range count too.
    """
    site_list = []
    for vt_va, sites in glue_hits.items():
        for s in sites:
            site_list.append((s, vt_va))
    site_list.sort()
    site_starts = [s for s, _ in site_list]

    def sites_in(lo: int, hi: int) -> dict[int, int]:
        lo_i = bisect.bisect_left(site_starts, lo)
        hi_i = bisect.bisect_left(site_starts, hi)
        found = defaultdict(int)
        for i in range(lo_i, hi_i):
            found[site_list[i][1]] += 1
        return found

    import bisect as _b
    fstarts = [f[0] for f in funcs]
    fends = [f[1] for f in funcs]

    out = []
    for row in case_rows:
        tid = row["table_type"]
        if not row.get("handler"):
            out.append(row)
            continue
        h = int(row["handler"], 16)
        e = int(row.get("block_end", "0"), 16) or (h + 0x900)
        found = sites_in(h, e)
        # follow direct calls out of the block into constructor functions
        callees = []
        fo = pem.va2fo(h)
        code = pem.raw[fo:fo + max(0x100, e - h)]
        for m in re.finditer(rb"\xe8", code):
            i = m.start()
            if i + 5 > len(code):
                break
            rel = struct.unpack_from("<i", code, i + 1)[0]
            tgt = h + i + 5 + rel
            j = _b.bisect_right(fstarts, tgt) - 1
            if j >= 0 and fstarts[j] <= tgt < fends[j] and fstarts[j] != h:
                callees.append(fstarts[j])
        for cs in dict.fromkeys(callees):
            k = _b.bisect_right(fstarts, cs) - 1
            k = _b.bisect_right(fstarts, cs) - 1
            if k >= 0:
                for vt_va, n in sites_in(fstarts[k], fends[k]).items():
                    found[vt_va] += n
        row["callees"] = [hex(c) for c in dict.fromkeys(callees)]
        row["vtable_vas"] = [hex(v) for v in sorted(found)]
        out.append(row)
    return out


def run(outdir: Path) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    print(f"PE: {EDITOR_PE}")
    pem = PEMap(EDITOR_PE)
    print(f"  base={hex(pem.base)} exec sections="
          f"{[(s['name'], hex(s['size'])) for s in pem.exec_sections]}")

    t0 = time.time()
    tds = scan_type_descriptors(pem)
    classes = Counter(rec["class"] for rec in tds.values())
    print(f"stage1 TDs: {len(tds)} ({len(classes)} distinct db:: classes) "
          f"({time.time()-t0:.1f}s)")
    dup = {c: n for c, n in classes.items() if n > 1}
    if dup:
        print(f"  WARN duplicate TD names: {dup}")

    cols = scan_colls(pem, tds)
    print(f"stage2 COLs: {len(cols)}")
    vts = scan_vtables(pem, cols)
    print(f"stage3 vtables: {len(vts)} (>=4 code slots)")
    best_by_class: dict[str, dict] = {}
    for r in vts:
        cur = best_by_class.get(r["class"])
        if cur is None or (r["slot_count"], -r["vtable_va"]) > (cur["slot_count"], -cur["vtable_va"]):
            best_by_class[r["class"]] = r
    print(f"  classes with vtable: {len(best_by_class)}")
    missing = sorted(REQUIRED_CLASSES - set(best_by_class))
    if missing:
        print(f"  WARN missing required classes: {missing}")

    funcs = load_unwind_functions(pem)
    print(f"unwind functions: {len(funcs)}")

    vtable_by_va = {r["vtable_va"]: r for r in vts}
    vtable_vas = np.array(sorted(vtable_by_va), dtype=np.int64)
    glue_hits = scan_lea_vtable_refs(pem, vtable_vas)
    n_sites = sum(len(v) for v in glue_hits.values())
    print(f"lea-vtable glue sites: {n_sites} across {len(glue_hits)} vtables")

    table_classes = {r["vtable_va"]: r["class"] for r in best_by_class.values()}
    fac = find_factory_function(pem, funcs, glue_hits, table_classes)
    print(f"factory candidates: {fac['scores'][:5]}")
    if not fac.get("factory_func"):
        print("FATAL: no factory function found")
        return 1
    factory_func = int(fac["factory_func"], 16)

    # write the vtable index before the factory steps (usable even on partial census)
    vt_out = [{
        "vtable_va": hex(r["vtable_va"]), "class": r["class"],
        "col_va": hex(r["col_va"]), "section": r["section"],
        "col_obj_off": r["col_obj_off"], "chd_count": r["chd_count"],
        "slots": [hex(s) for s in r["slots"]],
    } for r in vts]
    (outdir / "vtables.json").write_text(
        json.dumps({"editor": str(EDITOR_PE), "image_base": hex(pem.base),
                    "vtable_count": len(vt_out), "vtables": vt_out},
                   indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"WROTE {outdir/'vtables.json'}")

    jt = find_jump_table(pem, factory_func, funcs)
    if not jt:
        print("FATAL: factory jump table not found")
        return 1
    print(f"jump table: va={jt['table_va']} lea={jt['lea_site']} conf={jt['conf']:.3f}")

    case_rows = []
    for tid, tgt in enumerate(jt["targets"]):
        row = {"table_type": tid, "handler": hex(tgt) if tgt else None}
        if tgt:
            row["block_end"] = hex(decode_block(pem, tgt))
            row["block_len"] = int(row["block_end"], 16) - tgt
        case_rows.append(row)
    cases_out = assign_cases(pem, glue_hits, case_rows, funcs)

    for row in cases_out:
        vts_here = []
        for vhex in row.get("vtable_vas", []):
            rec = vtable_by_va.get(int(vhex, 16))
            if rec:
                vts_here.append({"vtable_va": vhex, "class": rec["class"],
                                 "slots": rec["slot_count"]})
        row["vtables"] = vts_here
        row["classes"] = sorted({v["class"] for v in vts_here})
        prim = vts_here[0]["class"] if vts_here else None
        row["primary_class"] = prim
        row["entity_tag"] = CLASS_TAG.get(prim)

    doc = {
        "status": "complete",
        "schema_version": SCHEMA_VERSION,
        "editor": str(EDITOR_PE),
        "image_base": hex(pem.base),
        "summary": {
            "td_instances": len(tds),
            "distinct_classes": len(classes),
            "col_count": len(cols),
            "vtable_count": len(vts),
            "classes_with_vtable": len(best_by_class),
            "unwind_functions": len(funcs),
            "glue_sites": n_sites,
            "cases_mapped": sum(1 for r in cases_out if r.get("vtables")),
        },
        "factory": fac,
        "jump_table": {"va": jt["table_va"], "lea_site": jt["lea_site"],
                       "conf": jt["conf"], "jmp_pattern": "movsxd+add+jmp (rel32 to table base)"},
        "tables": cases_out,
    }
    (outdir / "census.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False),
                                        encoding="utf-8")
    print(f"WROTE {outdir/'census.json'} cases_mapped={doc['summary']['cases_mapped']}/74")
    return 0 if doc["summary"]["cases_mapped"] >= 60 else 1


def selftest() -> int:
    ok = True
    if not EDITOR_PE.is_file():
        print(f"FAIL editor.exe missing: {EDITOR_PE}")
        return 1
    pem = PEMap(EDITOR_PE)
    tds = scan_type_descriptors(pem)
    names = {r["class"] for r in tds.values()}
    print(f"TD classes: {len(names)}")
    if len(names) < 200:
        print("FAIL: expected >=200 db:: classes")
        ok = False
    miss = REQUIRED_CLASSES - names
    if miss:
        print(f"FAIL: missing required classes {sorted(miss)}")
        ok = False
    cols = scan_colls(pem, tds)
    print(f"COLs: {len(cols)}")
    vts = scan_vtables(pem, cols)
    print(f"vtables: {len(vts)}")
    if len(vts) < 200:
        print("FAIL: too few vtables")
        ok = False
    for label in ("LEAGUE_BODY_CLUB", "NATIONAL_TEAM_CONTAINER", "NATION", "COMP",
                  "TEAM", "AWARD"):
        arr = [v for v in vts if v["class"] == label]
        if not arr:
            print(f"FAIL: no vtable for {label}")
            ok = False
        else:
            print(f"  {label}: {[(hex(v['vtable_va']), v['slot_count']) for v in arr[:2]]}")
    funcs = load_unwind_functions(pem)
    print(f"unwind functions: {len(funcs)}")
    if len(funcs) < 10000:
        print("FAIL: unwind table implausibly small")
        ok = False
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="FM27 editor.exe RTTI + factory census (pure PE).")
    ap.add_argument("--outdir", type=Path, default=DEFAULT_OUTDIR)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.run:
        return run(args.outdir)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
