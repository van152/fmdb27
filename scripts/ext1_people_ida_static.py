#!/usr/bin/env python3
"""EXT-1 FM27 people static map, using IDA 9.4 idalib on an isolated I64 copy.

The source I64 and editor.exe are read-only.  Before importing idapro this script
copies cfg.SRC_EDITOR_I64 to scratch/ext1_people/fm27_editor_work.i64.  Outputs
are limited to scratch/ext1_people/{ida,out}.  No game/editor process is started.

Usage:
  py -V:3.12 -B scripts/ext1_people_ida.py --selftest
  py -V:3.12 -B scripts/ext1_people_ida.py --core-only
  py -V:3.12 -B scripts/ext1_people_ida.py --max-hop2 160

Exit: 0 complete, 1 partial/decompile misses, 2 fatal.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import time
import traceback
from collections import defaultdict
from pathlib import Path

_THIS = Path(__file__).resolve()
sys.path.insert(0, str(_THIS.parent))
import fm27_config as cfg  # noqa: E402

ROOT = cfg.ROOT
WORK_I64 = ROOT / "scratch/ext1_people/fm27_editor_work.i64"
IDA_DIR = ROOT / "scratch/ext1_people/ida/static"
OUT_DIR = ROOT / "scratch/ext1_people/out"
INDEX_PATH = IDA_DIR / "people_ida_static_index.json"
MAP_PATH = OUT_DIR / "people_ida_static_map.json"
CORE_SLOTS = {2: "get_property", 3: "set_property", 5: "register_property",
              19: "read_server", 20: "read_client", 21: "write"}
PRIMARY = {"NON_PLAYER", "PLAYER", "ACTUAL_PLAYER", "ACTUAL_NON_PLAYER",
           "ACTUAL_PLAYER_AND_NON_PLAYER", "OFFICIAL", "RETIRED_PERSON",
           "JOURNALIST", "PERSON", "ACTUAL_PERSON", "ACTUAL_PERSON_BASE",
           "BASIC_PERSON"}
# Exact and prefix matching covers namespaced/nested RTTI while excluding unrelated tables.
NAME_RE = re.compile(r"^(?:BASIC_PERSON|PERSON|ACTUAL_PERSON|ACTUAL_PERSON_BASE|"
                     r"PLAYER|ACTUAL_PLAYER|NON_PLAYER|ACTUAL_NON_PLAYER|"
                     r"ACTUAL_PLAYER_AND_NON_PLAYER|HUMAN_NON_PLAYER|VIRTUAL_PLAYER|"
                     r"OFFICIAL|RETIRED_PERSON|JOURNALIST|SPOKESPERSON|AGENT|HUMAN|"
                     r"PLAYER_DATA|NON_PLAYER_DATA|PERSON_DATA|INTERNATIONAL_PLAYER_DATA|"
                     r"CONTRACT|PLAYER_CONTRACT|NON_PLAYER_CONTRACT|STAFF|DIRECTOR|CHAIRPERSON)"
                     r"(?:$|_|DATA|CONTRACT)")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(4 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ensure_isolated_copy() -> dict:
    """Copy, never open, the source database. Reuse only a size-matching task copy."""
    src, dst = cfg.SRC_EDITOR_I64, WORK_I64
    if not src.is_file():
        raise FileNotFoundError(src)
    WORK_I64.parent.mkdir(parents=True, exist_ok=True)
    if not dst.is_file() or dst.stat().st_size != src.stat().st_size:
        tmp = dst.with_suffix(".copying.i64")
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
        action = "copied"
    else:
        action = "reused_existing_isolated_copy"
    return {"source": str(src), "copy": str(dst), "action": action,
            "size": dst.stat().st_size}


def scan_vtables() -> tuple[list[dict], dict]:
    """PE RTTI type-descriptor -> COL -> vtable scan, independent of IDA."""
    import pefile
    pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    raw = cfg.EDITOR_EXE.read_bytes()
    secs = [(s.VirtualAddress, max(s.Misc_VirtualSize, s.SizeOfRawData), s.PointerToRawData)
            for s in pe.sections]

    def off_rva(off: int) -> int | None:
        for va, size, fo in secs:
            if fo <= off < fo + size:
                return va + off - fo
        return None

    descs: dict[int, str] = {}
    all_names = []
    for m in re.finditer(rb"\.\?AV([A-Za-z0-9_]+)@db@@\x00", raw):
        name = m.group(1).decode("ascii")
        all_names.append(name)
        if NAME_RE.match(name):
            rva = off_rva(m.start() - 16)
            if rva is not None:
                descs[rva] = name
    cols: dict[int, str] = {}
    for rva, name in descs.items():
        needle = struct.pack("<IIII", 1, 0, 0, rva)
        pos = 0
        while True:
            off = raw.find(needle, pos)
            if off < 0:
                break
            crva = off_rva(off)
            if crva is not None:
                cols[base + crva] = name
            pos = off + 4
    result = []
    seen = set()
    for col, name in cols.items():
        needle = struct.pack("<Q", col)
        pos = 0
        while True:
            off = raw.find(needle, pos)
            if off < 0:
                break
            # MSVC layout: [COL pointer][slot0][slot1]...; COL is vtable[-1].
            vrva = off_rva(off + 8)
            if vrva is not None:
                vt = base + vrva
                slots = []
                for i in range(64):
                    p = off + 8 + 8 * i
                    if p + 8 > len(raw):
                        break
                    val = struct.unpack_from("<Q", raw, p)[0]
                    if not (base <= val < base + pe.OPTIONAL_HEADER.SizeOfImage):
                        break
                    slots.append(val)
                if len(slots) >= 4 and vt not in seen:
                    seen.add(vt)
                    result.append({"class": name, "col_va": hex(col),
                                   "vtable_va": hex(vt), "slot_count": len(slots),
                                   "slots": [hex(x) for x in slots],
                                   "core": {CORE_SLOTS[i]: hex(slots[i])
                                            for i in CORE_SLOTS if i < len(slots)}})
            pos = off + 8
    result.sort(key=lambda x: (x["class"], int(x["vtable_va"], 16)))
    return result, {"image_base": hex(base), "db_rtti_class_count": len(all_names),
                    "matching_rtti_classes": sorted(set(descs.values())),
                    "matching_vtable_count": len(result)}


def selftest() -> int:
    copy_info = ensure_isolated_copy()
    vts, meta = scan_vtables()
    names = {v["class"] for v in vts}
    required = {"PERSON", "BASIC_PERSON", "PLAYER", "ACTUAL_PLAYER_AND_NON_PLAYER", "OFFICIAL"}
    ok = required <= names and len(vts) >= 10 and WORK_I64.stat().st_size == cfg.SRC_EDITOR_I64.stat().st_size
    print(json.dumps({"ok": ok, "copy": copy_info, "pe": meta,
                      "missing_required": sorted(required - names)}, indent=2))
    return 0 if ok else 1


def run(args: argparse.Namespace) -> int:
    t0 = time.time()
    IDA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    copy_info = ensure_isolated_copy()
    vts, pe_meta = scan_vtables()
    (IDA_DIR / "rtti_vtables.json").write_text(json.dumps(vts, indent=2), encoding="utf-8")
    print(f"PE RTTI: {len(vts)} matching vtables; isolated I64 {copy_info['action']}", flush=True)
    if args.scan_only:
        print("scan-only complete", flush=True)
        return 0

    sys.path.insert(0, str(cfg.IDA_LIB_DIR))
    import idapro  # noqa: E402
    import ida_auto  # noqa: E402
    import ida_bytes  # noqa: E402
    import ida_funcs  # noqa: E402
    import ida_hexrays  # noqa: E402
    import ida_lines  # noqa: E402
    import ida_name  # noqa: E402
    import ida_segment  # noqa: E402
    import idautils  # noqa: E402
    import idc  # noqa: E402
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64
    from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP

    md = Cs(CS_ARCH_X86, CS_MODE_64)
    md.detail = True
    rc = idapro.open_database(str(WORK_I64), False)
    if rc:
        raise RuntimeError(f"idapro.open_database returned {rc}")
    ida_auto.enable_auto(False)
    if not ida_hexrays.init_hexrays_plugin():
        idapro.close_database(False)
        raise RuntimeError("Hex-Rays initialization failed")

    def unwrap(va: int) -> tuple[int, str | None]:
        cur, note = va, None
        for _ in range(6):
            b = ida_bytes.get_bytes(cur, 32)
            if not b:
                break
            ins = list(md.disasm(b, cur))
            if ins and ins[0].mnemonic == "jmp" and ins[0].op_str.startswith("0x"):
                note = note or f"jmp thunk {hex(cur)}"
                cur = int(ins[0].op_str, 16)
                continue
            if len(ins) >= 5 and ins[4].mnemonic == "jmp" and ins[4].op_str.startswith("0x"):
                note = note or f"this-adjust thunk {hex(cur)}"
                cur = int(ins[4].op_str, 16)
                continue
            break
        return cur, note

    funcs: dict[int, dict] = {}
    misses: list[dict] = []
    call_edges: dict[int, list[int]] = defaultdict(list)
    reader_tags: dict[int, list[str]] = defaultdict(list)

    def decompile(va: int, tag: str, priority: int = 50) -> dict:
        real, thunk = unwrap(va)
        if real in funcs:
            rec = funcs[real]
            rec.setdefault("input_vas", []).append(hex(va))
            rec.setdefault("tags", []).append(tag)
            reader_tags[real].append(tag)
            return rec
        f = ida_funcs.get_func(real)
        if f is None:
            ida_funcs.add_func(real)
            f = ida_funcs.get_func(real)
        rec = {"va": hex(real), "input_vas": [hex(va)], "tags": [tag],
               "name": ida_name.get_name(real) or f"sub_{real:x}", "thunk": thunk,
               "ok": False, "priority": priority, "lines": 0,
               "file": f"{real:x}.c", "callees": [], "wire_calls": []}
        funcs[real] = rec
        path = IDA_DIR / rec["file"]
        if path.is_file():
            text = path.read_text(encoding="utf-8", errors="replace")
            rec.update(ok=True, lines=text.count("\n") + 1, cached=True)
            rec["fourccs"] = sorted(set(re.findall(r"'([A-Za-z0-9 ]{4})'", text)))
            rec["callees"] = sorted(set(f"sub_{int(x, 16):x}" for x in
                                        re.findall(r"\bsub_([0-9A-Fa-f]+)\s*\(", text)))
            rec["ordered_call_sequence"] = [f"sub_{int(x, 16):x}" for x in
                                            re.findall(r"\bsub_([0-9A-Fa-f]+)\s*\(", text)]
            rec["call_sites"] = [{"line": i + 1, "callee": f"sub_{int(m.group(1), 16):x}", "text": ln.strip()}
                                 for i, ln in enumerate(text.splitlines())
                                 for m in [re.search(r"\bsub_([0-9A-Fa-f]+)\s*\(", ln)] if m]
            rec["wire_calls"] = [line.strip() for line in text.splitlines()
                                 if "sub_" in line and "(" in line and re.search(r",\s*(?:8|16|32|1|0|\d+)\)", line)]
            rec["version_lines"] = [ln.strip() for ln in text.splitlines()
                                    if re.search(r"0xFA0\b|\b4000\b", ln, re.I)]
            return rec
        try:
            cf = ida_hexrays.decompile(real, flags=ida_hexrays.DECOMP_NO_WAIT)
            if cf is None:
                cf = ida_hexrays.decompile(real)
            if cf is None:
                raise RuntimeError("decompile returned None")
            text = str(cf)
            path.write_text(text, encoding="utf-8")
            rec.update(ok=True, lines=text.count("\n") + 1)
            rec["fourccs"] = sorted(set(re.findall(r"'([A-Za-z0-9 ]{4})'", text)))
            rec["callees"] = sorted(set(f"sub_{int(x, 16):x}" for x in
                                        re.findall(r"\bsub_([0-9A-Fa-f]+)\s*\(", text)))
            rec["ordered_call_sequence"] = [f"sub_{int(x, 16):x}" for x in
                                            re.findall(r"\bsub_([0-9A-Fa-f]+)\s*\(", text)]
            rec["call_sites"] = [{"line": i + 1, "callee": f"sub_{int(m.group(1), 16):x}", "text": ln.strip()}
                                 for i, ln in enumerate(text.splitlines())
                                 for m in [re.search(r"\bsub_([0-9A-Fa-f]+)\s*\(", ln)] if m]
            for line in text.splitlines():
                # Calls receiving a stream/this pointer and size/flag are wire candidates.
                if "sub_" in line and "(" in line and re.search(r",\s*(?:8|16|32|1|0|\d+)\)", line):
                    rec["wire_calls"].append(line.strip())
            rec["version_lines"] = [ln.strip() for ln in text.splitlines()
                                    if re.search(r"0xFA0\b|\b4000\b", ln, re.I)]
        except Exception as exc:
            rec["error"] = str(exc)
            misses.append({"va": hex(real), "tag": tag, "error": str(exc)})
        print(f"  [{priority:02d}] {tag:44s} {hex(real):>14} ok={rec['ok']} lines={rec['lines']}", flush=True)
        return rec

    def refs_to(va: int, data: bool = False) -> list[int]:
        try:
            return list(idautils.DataRefsTo(va) if data else idautils.CodeRefsTo(va, 0))
        except Exception:
            return []

    def containing(va: int) -> int | None:
        f = ida_funcs.get_func(va)
        if f:
            return unwrap(f.start_ea)[0]
        return None

    # PE xref fallback: the prebuilt I64 has sparse RTTI data-xrefs.  RIP-relative
    # LEA/MOV and direct E8 calls are recovered from immutable editor.exe bytes.
    import pefile
    pe = pefile.PE(str(cfg.EDITOR_EXE), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    pe_raw = cfg.EDITOR_EXE.read_bytes()
    pe_secs = [(s.VirtualAddress, max(s.Misc_VirtualSize, s.SizeOfRawData), s.PointerToRawData)
               for s in pe.sections]

    def raw_off_to_va(off: int) -> int | None:
        for va, size, fo in pe_secs:
            if fo <= off < fo + size:
                return image_base + va + off - fo
        return None

    raw_riprefs: dict[int, list[int]] = defaultdict(list)
    raw_callrefs: dict[int, list[int]] = defaultdict(list)
    raw_qwordrefs: dict[int, list[int]] = defaultdict(list)
    wanted_vts = {int(v["vtable_va"], 16) for v in vts}
    for target in wanted_vts:
        pos = 0
        needle = struct.pack("<Q", target)
        while True:
            off = pe_raw.find(needle, pos)
            if off < 0:
                break
            va = raw_off_to_va(off)
            if va is not None:
                raw_qwordrefs[target].append(va)
            pos = off + 8
    for m in re.finditer(rb"[\x40-\x4f][\x8b\x8d\x89][\x05\x0d\x15\x1d\x25\x2d\x35\x3d].{4}", pe_raw, re.S):
        va = raw_off_to_va(m.start())
        if va is not None:
            disp = struct.unpack_from("<i", pe_raw, m.start() + 3)[0]
            raw_riprefs[va + 7 + disp].append(va)
    for m in re.finditer(rb"\xe8.{4}", pe_raw, re.S):
        va = raw_off_to_va(m.start())
        if va is not None:
            disp = struct.unpack_from("<i", pe_raw, m.start() + 1)[0]
            raw_callrefs[va + 5 + disp].append(va)

    # Factory: constructors reference class vtables; the common caller of constructors
    # for >=3 concrete person classes is the polymorphic person factory.
    ctor_refs: dict[str, set[int]] = defaultdict(set)
    for v in vts:
        if v["class"] not in PRIMARY or v["class"] in {"PERSON", "BASIC_PERSON", "ACTUAL_PERSON_BASE"}:
            continue
        vt = int(v["vtable_va"], 16)
        for x in sorted(set(refs_to(vt, True)) | set(raw_riprefs.get(vt, [])) | set(raw_qwordrefs.get(vt, []))):
            ctor = containing(x)
            if ctor:
                ctor_refs[v["class"]].add(ctor)
    votes: dict[int, set[str]] = defaultdict(set)
    for cls, ctors in ctor_refs.items():
        for ctor in ctors:
            for x in sorted(set(refs_to(ctor)) | set(raw_callrefs.get(ctor, []))):
                caller = containing(x)
                if caller:
                    votes[caller].add(cls)
    candidates = sorted(votes.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    allocator_votes = defaultdict(list)
    for site in raw_callrefs.get(0x140817EA0, []):
        owner = containing(site)
        if owner:
            allocator_votes[owner].append(site)
    probe = {"allocator_factory_votes": [{"va": hex(va), "name": ida_name.get_name(va),
                                          "calls": len(sites), "sites": [hex(x) for x in sites]}
                                         for va, sites in sorted(allocator_votes.items(), key=lambda kv: -len(kv[1]))],
             "constructor_refs": {k: sorted(v) for k, v in ctor_refs.items()},
             "vtable_names": {v["class"]: {"va": v["vtable_va"], "name": ida_name.get_name(int(v["vtable_va"], 16)),
                                           "raw_riprefs": [hex(x) for x in raw_riprefs.get(int(v["vtable_va"], 16), [])]}
                              for v in vts},
             "caller_votes": [{"va": hex(va), "classes": sorted(classes), "name": ida_name.get_name(va)}
                              for va, classes in candidates]}
    (IDA_DIR / "factory_votes.json").write_text(json.dumps(probe, indent=2), encoding="utf-8")
    print("Factory vote leaders: " + ", ".join(f"{hex(va)}={len(c)}" for va, c in candidates[:20]), flush=True)
    if args.factory_probe:
        idapro.close_database(False)
        return 0
    factory_recs = []
    selected_factory = None
    # Generic record factory sub_1406FCAB0 delegates person types to this one-argument
    # constructor dispatcher (observed at its BASIC_PERSON cases).
    factory_targets = [0x140C09F10] + [va for va, _ in candidates[:12] if va != 0x140C09F10]
    for va in factory_targets:
        classes = votes.get(va, set())
        rec = decompile(va, "person_factory_candidate", 1)
        rec["factory_votes"] = sorted(classes)
        rec["allocator_call_count"] = len(allocator_votes.get(va, []))
        text_path = IDA_DIR / rec["file"]
        text = text_path.read_text(encoding="utf-8") if rec["ok"] else ""
        cases = len(re.findall(r"\bcase\s+\d+:", text))
        first = text.splitlines()[0] if text else ""
        rec["switch_case_count"] = cases
        rec["parameter_count_estimate"] = first.count(",") + 1 if "(" in first else None
        if (selected_factory is None and rec["parameter_count_estimate"] == 1
                and cases >= 5 and rec["allocator_call_count"] >= 5):
            selected_factory = rec
    if selected_factory is None:
        raise RuntimeError("No one-argument multi-case person factory confirmed")

    # Recover the concrete primary vtables selected by the factory.  Several are
    # anonymous (no RTTI) and therefore cannot be found by a RTTI-only scan.
    factory_vts = []
    known_vts = {int(v["vtable_va"], 16) for v in vts}
    constructor_targets = {2: 0x140D4FC20, 3: 0x141506290, 4: 0x14109E910,
                           9: 0x140CCA750, 18: 0x14150C970}
    constructor_recs = {pt: decompile(va, f"factory_type{pt}_constructor", 2)
                        for pt, va in constructor_targets.items()}
    factory_text = (IDA_DIR / selected_factory["file"]).read_text(encoding="utf-8")
    token_sources = [(factory_text, "factory")]
    for pt, rec in constructor_recs.items():
        if rec["ok"]:
            token_sources.append(((IDA_DIR / rec["file"]).read_text(encoding="utf-8"), f"type{pt}"))
    for text, source in token_sources:
        current_case = int(source[4:]) if source.startswith("type") else None
        for line in text.splitlines():
            cm = re.search(r"\bcase\s+(\d+):", line)
            if cm:
                current_case = int(cm.group(1))
            named = re.findall(r"db::([A-Z0-9_]+)::`vftable'", line)
            tokens = [(t, int(t.split("_")[1], 16)) for t in
                      re.findall(r"(?<![A-Za-z0-9])((?:unk|off)_[0-9A-Fa-f]+)", line)]
            tokens += [(f"named_{n}", ida_name.get_name_ea(0, f"db::{n}::`vftable'")) for n in named]
            for token, ea in tokens:
                if not ea:
                    continue
                # In Hex-Rays, unk_/off_ symbols denote the address itself, not a
                # pointer variable.  Named vftables likewise resolve to their address.
                vt = ea
                if vt not in known_vts and image_base <= vt < image_base + pe.OPTIONAL_HEADER.SizeOfImage:
                    slots = []
                    for i in range(64):
                        q = ida_bytes.get_qword(vt + 8 * i)
                        if not (image_base <= q < image_base + pe.OPTIONAL_HEADER.SizeOfImage):
                            break
                        slots.append(q)
                    if len(slots) >= 4:
                        known_vts.add(vt)
                        factory_vts.append({"class": f"factory_type_{current_case}", "person_type": current_case,
                                            "source": source, "source_token": token, "vtable_va": hex(vt),
                                            "slot_count": len(slots), "slots": [hex(x) for x in slots],
                                            "core": {CORE_SLOTS[i]: hex(slots[i]) for i in CORE_SLOTS if i < len(slots)}})

    # Cross-check concrete primaries against the independent x86 Unicorn factory
    # oracle when available; every address is still parsed from static PE bytes here.
    oracle_path = OUT_DIR / "people_unicorn_oracle.json"
    oracle_crosscheck = []
    if oracle_path.is_file():
        oracle = json.loads(oracle_path.read_text(encoding="utf-8"))
        for pt_s, item in oracle.get("factory", {}).items():
            if "vtable_va" not in item:
                continue
            vt = int(item["vtable_va"], 16)
            slots = []
            for i in range(64):
                q = ida_bytes.get_qword(vt + 8 * i)
                if not (image_base <= q < image_base + pe.OPTIONAL_HEADER.SizeOfImage):
                    break
                slots.append(q)
            oracle_crosscheck.append({"person_type": int(pt_s), "vtable_va": hex(vt),
                                      "slot19_va": item.get("slot19_va"), "static_slot_count": len(slots)})
            if len(slots) >= 4 and vt not in known_vts:
                known_vts.add(vt)
                factory_vts.append({"class": f"factory_type_{pt_s}", "person_type": int(pt_s),
                                    "source": "unicorn_factory_crosscheck", "vtable_va": hex(vt),
                                    "slot_count": len(slots), "slots": [hex(x) for x in slots],
                                    "core": {CORE_SLOTS[i]: hex(slots[i]) for i in CORE_SLOTS if i < len(slots)}})

    # Version global: locate every instruction whose immediate is 0xFA0.
    version_sites = []
    # Find literal 0x0FA0 immediates in immutable bytes, then disassemble only their
    # containing IDA functions (code occupies .text1 and .sdata in this binary).
    literal = struct.pack("<I", cfg.DB_VERSION)
    literal_vas = set()
    pos = 0
    while True:
        off = pe_raw.find(literal, pos)
        if off < 0:
            break
        va = raw_off_to_va(off)
        if va is not None:
            literal_vas.add(va)
        pos = off + 1
    version_owners = {containing(va) for va in literal_vas} - {None}
    for owner in sorted(version_owners):
        f = ida_funcs.get_func(owner)
        if not f:
            continue
        code = ida_bytes.get_bytes(f.start_ea, f.end_ea - f.start_ea) or b""
        for ins in md.disasm(code, f.start_ea):
            if not any(op.type == X86_OP_IMM and op.imm in {0xFA0, 4000} for op in ins.operands):
                continue
            globals_here = [ins.address + ins.size + op.mem.disp for op in ins.operands
                            if op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP]
            version_sites.append({"va": hex(ins.address), "instruction": f"{ins.mnemonic} {ins.op_str}",
                                  "rip_globals": [hex(x) for x in globals_here],
                                  "containing_func": hex(owner)})
    (IDA_DIR / "version_sites.json").write_text(json.dumps(version_sites, indent=2), encoding="utf-8")

    # Priority 10: all slot19/20/21 readers. Priority 20: get/set/register slots.
    queue: list[tuple[int, str, int, int]] = []
    for v in factory_vts + [v for v in vts if v["class"] in PRIMARY]:
            if slotname not in v["core"]:
                continue
            if args.core_only and idx in {2, 3, 5}:
                continue
            if slotname not in v["core"]:
                continue
            va = int(v["core"][slotname], 16)
            priority = 10 if idx in {19, 20, 21} else 20
            queue.append((va, f"{v['class']}.{slotname}", priority, 0))
    for va, tag, priority, depth in sorted(queue, key=lambda x: (x[2], x[0])):
        decompile(va, tag, priority)

    # Reader closure: direct and second-hop callees, excluding tiny common stubs and
    # enormous unrelated routines. Readers are processed before property functions.
    reader_roots = [] if args.skip_hop else [int(r["va"], 16) for r in funcs.values()
                    if any(t.startswith("factory_type_") and t.endswith(".read_server")
                           or t in {"PERSON.read_server", "ACTUAL_PERSON.read_server", "BASIC_PERSON.read_server"}
                           for t in r.get("tags", []))]
    seen_hop1 = set(reader_roots)
    hop2_candidates = set()
    for root in reader_roots:
        rr = funcs[root]
        if not rr["ok"]:
            continue
        for item in rr["callees"]:
            va = int(item.removeprefix("sub_"), 16)
            real, _ = unwrap(va)
            if real in seen_hop1 or real in funcs:
                continue
            seen_hop1.add(real)
            f = ida_funcs.get_func(real)
            size = (f.end_ea - f.start_ea) if f else 0
            if size > 0x6000:
                continue
            child = decompile(real, f"reader_hop1_from_{root:x}", 11)
            call_edges[root].append(real)
            if child["ok"]:
                for c2 in child["callees"][:80]:
                    v2 = int(c2.removeprefix("sub_"), 16)
                    r2, _ = unwrap(v2)
                    f2 = ida_funcs.get_func(r2)
                    if r2 not in seen_hop1 and r2 not in funcs and (not f2 or f2.end_ea - f2.start_ea <= 0x5000):
                        hop2_candidates.add(r2)
    for real in sorted(hop2_candidates)[:args.max_hop2]:
        decompile(real, "reader_hop2", 12)

    # Factory and row-dispatch xrefs identify the actual database walker.
    xrefs = {}
    probes = {"selected_factory": int(selected_factory["va"], 16) if selected_factory else None}
    for v in vts:
        if v["class"] == "PERSON":
            probes["PERSON_vtable"] = int(v["vtable_va"], 16)
    for label, va in probes.items():
        if va:
            xrefs[label] = [{"site": hex(x), "func": hex(containing(x) or 0)} for x in refs_to(va)]
    # Add a small number of walker functions, useful for footer/version provenance.
    walker_vas = sorted({int(x["func"], 16) for vals in xrefs.values() for x in vals
                         if x["func"] != "0x0" and int(x["func"], 16) not in funcs})
    for va in walker_vas[:12]:
        decompile(va, "factory_or_vtable_xref_caller", 13)

    # Correlate version sites with actual reader functions and record precise branches.
    version_refs = defaultdict(list)
    for site in version_sites:
        owner = int(site["containing_func"], 16)
        if owner:
            version_refs[owner].append(site)
    new_branches = []
    branch_re = re.compile(r"0xFA0\b|\b4000\b|0xDF1\b|\b3569\b", re.I)
    for va, rec in funcs.items():
        if not rec["ok"]:
            continue
        text = (IDA_DIR / rec["file"]).read_text(encoding="utf-8")
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if branch_re.search(line):
                new_branches.append({"func_va": hex(va), "tags": rec.get("tags", []),
                                     "line": i + 1, "text": line.strip(),
                                     "context": [x.strip() for x in lines[max(0, i-2):i+3]],
                                     "nearby_calls": [{"line": j + 1, "text": lines[j].strip()}
                                                      for j in range(max(0, i-12), min(len(lines), i+13))
                                                      if "sub_" in lines[j] and "(" in lines[j]]})
        rec["version_sites"] = version_refs.get(va, [])
        rec["direct_call_sequence"] = rec.get("ordered_call_sequence", rec["callees"])

    # Explicit negative result: test whether any 0x0FA0 comparison owner is reachable
    # from the concrete server readers (bounded 4-hop static call graph).
    from collections import deque
    version_owners_set = {int(s["containing_func"], 16) for s in version_sites}
    reachable_roots = [int(r["va"], 16) for r in funcs.values()
                       if any(t.startswith("factory_type_") and t.endswith(".read_server")
                              for t in r.get("tags", []))]
    visited = set(reachable_roots)
    q = deque((va, 0) for va in reachable_roots)
    version_reachable = []
    while q:
        va, depth = q.popleft()
        if va in version_owners_set:
            version_reachable.append({"va": hex(va), "depth": depth})
        rec = funcs.get(va)
        if not rec or not rec["ok"] or depth >= 4:
            continue
        text = (IDA_DIR / rec["file"]).read_text(encoding="utf-8")
        for item in re.findall(r"\bsub_([0-9A-Fa-f]+)\s*\(", text):
            child = int(item, 16)
            if child not in visited:
                visited.add(child)
                q.append((child, depth + 1))
    version_analysis = {"search_depth": 4, "reachable_functions": len(visited),
                        "version_comparison_owners_reachable": version_reachable,
                        "result": "none_observed" if not version_reachable else "found",
                        "interpretation": "No 0x0FA0/3569 guard was observed in the bounded server-reader closure; schema additions are not automatically wire-branch proof."}

    # Schema-only additions: explicitly not claimed as wire proof until reader lines match.
    schema = json.loads(cfg.FM27_VS_FM24_FIELDS.read_text(encoding="utf-8"))
    schema_added = {"person.xml": [], "player.xml": []}
    for item in schema.get("added", []):
        for fn in schema_added:
            if any(str(s.get("file", "")).replace("\\", "/").endswith("/" + fn)
                   for s in item.get("sources", [])):
                schema_added[fn].append(item)

    # Enrich vtables with resolved function starts and decompilation status.
    for v in factory_vts + vts:
        for slotname, vahex in v["core"].items():
            real, _ = unwrap(int(vahex, 16))
            rec = funcs.get(real)
            v["core"][slotname] = {"slot_va": vahex, "real_va": hex(real),
                                   "decompiled": bool(rec and rec["ok"]),
                                   "file": rec["file"] if rec else None}

    result = {
        "schema_version": 1, "task": "EXT-1 IDA static people map",
        "evidence_level": "L3", "status": "complete" if not misses else "partial",
        "binary": str(cfg.EDITOR_EXE), "binary_size": cfg.EDITOR_EXE.stat().st_size,
        "ida_database": copy_info, "pe": pe_meta,
        "factory": {"selected": selected_factory, "candidates": factory_recs,
                    "constructor_votes": {k: sorted(v) for k, v in ctor_refs.items()},
                    "xrefs": xrefs},
        "database_version": {"expected": cfg.DB_VERSION, "hex": hex(cfg.DB_VERSION),
                             "verified_global_address": None,
                             "reader_context_offset": "0x588",
                             "context_evidence": "EXT-1 Unicorn factory/row ABI; confirm in reader pseudocode",
                             "comparison_sites": version_sites,
                             "note": "No RIP-relative global was verified; do not invent one. Reader version is passed in context."},
        "vtables": vts, "factory_primary_vtables": factory_vts,
        "factory_unicorn_crosscheck": oracle_crosscheck,
        "person_type_map": {
            "1": "ACTUAL_NON_PLAYER", "2": "ACTUAL_PLAYER", "3": "ACTUAL_PLAYER_AND_NON_PLAYER",
            "4": "OFFICIAL", "5": "RETIRED_PERSON_NAME_STRINGS", "6": "JOURNALIST",
            "7": "VIRTUAL_PLAYER", "8": "SUPPORT_STAFF", "9": "HUMAN_NON_PLAYER",
            "16": "RETIRED_PERSON_NAME_POINTERS", "17": "BASIC_PERSON", "18": "AGENT",
            "19": "RETIRED_PERSON_REMOVED_FROM_GAME",
            "mapping_status": "confirmed from sub_140C09F10 switch and allocator labels"},
        "functions": [funcs[k] for k in sorted(funcs)],
        "misses": misses, "new_version_branches": new_branches,
        "version_branch_analysis": version_analysis,
        "schema_added_not_yet_wire_proven": schema_added,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    idapro.close_database(False)
    MAP_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    INDEX_PATH.write_text(json.dumps({"map": str(MAP_PATH), "status": result["status"],
                                      "factory_va": selected_factory["va"] if selected_factory else None,
                                      "vtable_count": len(vts), "function_count": len(funcs),
                                      "decompiled": sum(bool(r["ok"]) for r in funcs.values()),
                                      "misses": len(misses), "new_version_branches": len(new_branches),
                                      "elapsed_sec": result["elapsed_sec"]}, indent=2), encoding="utf-8")
    print(f"DONE {result['status']}: factory={selected_factory['va'] if selected_factory else None} "
          f"vtables={len(vts)} funcs={len(funcs)} misses={len(misses)} "
          f"version_branches={len(new_branches)} elapsed={result['elapsed_sec']}s", flush=True)
    return 0 if not misses else 1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true", help="copy-isolation and RTTI/vtable smoke test")
    ap.add_argument("--scan-only", action="store_true", help="copy I64 and scan PE RTTI without opening IDA")
    ap.add_argument("--factory-probe", action="store_true", help="only collect constructor/factory xref votes")
    ap.add_argument("--skip-hop", action="store_true", help="decompile core slots but skip reader callee closure")
    ap.add_argument("--core-only", action="store_true", help="core slots/factory; still decompile reader hop1")
    ap.add_argument("--max-hop2", type=int, default=160, help="maximum reader second-hop functions")
    args = ap.parse_args()
    try:
        return selftest() if args.selftest else run(args)
    except Exception as exc:
        traceback.print_exc()
        print(f"FATAL: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
