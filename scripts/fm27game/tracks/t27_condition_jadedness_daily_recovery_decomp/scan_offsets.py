#!/usr/bin/env python3
"""T27-16 fast byte-scan: locate .xtext/.text/.xcode instructions that reference
player fields 0x258/0x25A/0x25C and the -500 / 10000 comparands.

Read-only static analysis of game_plugin.dll on disk. No live-process access here.
"""
from __future__ import annotations

import bisect
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, r"<fm27game>/scripts")

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
IMAGE_BASE = 0x180000000

# Field offsets (u16/u16/u16) and comparands
FIELD_OFFSETS = {
    0x258: "match_sharpness",
    0x25A: "jadedness",
    0x25C: "condition",
}
COMPARANDS = {
    0x00002710: "10000 (0x2710)",
    0xFFFFFE0C: "-500 (0xFFFFFE0C imm32)",
    0x0000FE0C: "-500 (0xFE0C imm16)",
}

EXEC_SECTIONS = [".xtext", ".text", ".xcode"]


def load_pe():
    import pefile

    pe = pefile.PE(str(DLL))
    secs = []
    for s in pe.sections:
        name = s.Name.rstrip(b"\0").decode("latin1")
        secs.append(
            {
                "name": name,
                "va": s.VirtualAddress,
                "vsz": s.Misc_VirtualSize,
                "rsz": s.SizeOfRawData,
                "rp": s.PointerToRawData,
                "chars": s.Characteristics,
            }
        )
    # pdata / exception directory
    ed = pe.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXCEPTION"]]
    pdata_rva, pdata_size = ed.VirtualAddress, ed.Size
    pe.close()
    return secs, pdata_rva, pdata_size


def read_rva(secs, mm, rva, size):
    for s in secs:
        if s["va"] <= rva < s["va"] + max(s["vsz"], s["rsz"]):
            off = s["rp"] + (rva - s["va"])
            return mm[off : off + size]
    return b""


def load_pdata(secs, mm, pdata_rva, pdata_size):
    raw = read_rva(secs, mm, pdata_rva, pdata_size)
    cnt = len(raw) // 12
    begs, ends = [], []
    for i in range(cnt):
        b, e, _ = struct.unpack_from("<III", raw, i * 12)
        begs.append(b)
        ends.append(e)
    return begs, ends


def find_func(begs, ends, rva):
    idx = bisect.bisect_right(begs, rva) - 1
    if idx >= 0 and begs[idx] <= rva < ends[idx]:
        return begs[idx], ends[idx]
    return None


def confirm_instruction(mm, sec_start, sec_end, hit_rva, pat_len):
    """Disassemble a window around hit_rva and check whether an instruction's
    trailing disp32/imm32 (or imm16) bytes sit exactly at hit_rva."""
    import capstone

    win_start = max(sec_start, hit_rva - 24)
    win_end = min(sec_end, hit_rva + 8)
    code = read_rva(secs_global, mm, win_start, win_end - win_start)
    if not code:
        return None
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    hits = []
    for ins in md.disasm(code, IMAGE_BASE + win_start):
        irva = ins.address - IMAGE_BASE
        iend = irva + ins.size
        # trailing 4 bytes (disp32/imm32) or trailing 2 bytes (imm16)
        if pat_len == 4 and irva <= hit_rva < iend and hit_rva >= iend - 4:
            hits.append(ins)
        elif pat_len == 2 and irva <= hit_rva < iend and hit_rva == iend - 2:
            hits.append(ins)
    return hits


def main():
    global secs_global
    secs, pdata_rva, pdata_size = load_pe()
    secs_global = secs
    exec_secs = [s for s in secs if s["name"] in EXEC_SECTIONS]
    print("Executable sections:")
    for s in exec_secs:
        print("  %s va=0x%X rsz=0x%X" % (s["name"], s["va"], s["rsz"]))

    mm = mmap_module = None
    import mmap

    f = open(DLL, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

    begs, ends = load_pdata(secs, mm, pdata_rva, pdata_size)
    print("pdata entries: %d (functions)" % len(begs))

    from collections import defaultdict, Counter

    # results: instruction_rva -> list of (kind, value)
    instr_hits = defaultdict(list)

    def scan_pattern(name, pat, pat_len, value):
        for s in exec_secs:
            sec_start, sec_end = s["va"], s["va"] + s["rsz"]
            buf = mm[s["rp"] : s["rp"] + s["rsz"]]
            pos = 0
            while True:
                pos = buf.find(pat, pos)
                if pos < 0:
                    break
                rva = s["va"] + pos
                hits = confirm_instruction(mm, sec_start, sec_end, rva, pat_len)
                for ins in hits:
                    irva = ins.address - IMAGE_BASE
                    instr_hits[irva].append((name, value, ins.mnemonic, ins.op_str))
                pos += 1

    for off, name in FIELD_OFFSETS.items():
        scan_pattern("field_0x%X" % off, struct.pack("<I", off), 4, off)
    for val, label in COMPARANDS.items():
        if val > 0xFFFF:
            scan_pattern("imm32_0x%X" % val, struct.pack("<I", val & 0xFFFFFFFF), 4, val)
        else:
            scan_pattern("imm16_0x%X" % val, struct.pack("<H", val), 2, val)

    f.close()
    mm.close()

    # Aggregate by function
    func_scores = defaultdict(lambda: {"insns": set(), "fields": set(), "comp": set(), "kinds": Counter()})
    for irva, lst in instr_hits.items():
        fn = find_func(begs, ends, irva)
        fn_rva = fn[0] if fn else irva
        fs = func_scores[fn_rva]
        fs["insns"].add(irva)
        for name, value, mnem, op in lst:
            if name.startswith("field_"):
                fs["fields"].add(value)
            else:
                fs["comp"].add(value)
            fs["kinds"][name] += 1

    ranked = []
    for fn_rva, fs in func_scores.items():
        score = len(fs["fields"]) * 100 + len(fs["comp"]) * 50 + len(fs["insns"])
        ranked.append(
            {
                "func_rva": hex(fn_rva),
                "score": score,
                "n_insns": len(fs["insns"]),
                "fields": sorted(hex(x) for x in fs["fields"]),
                "field_names": [FIELD_OFFSETS.get(x, hex(x)) for x in sorted(fs["fields"])],
                "comps": sorted(hex(x) for x in fs["comp"]),
                "comp_labels": [COMPARANDS.get(x, hex(x)) for x in sorted(fs["comp"])],
                "top_kinds": fs["kinds"].most_common(6),
            }
        )
    ranked.sort(key=lambda d: -d["score"])

    out = {
        "dll": str(DLL),
        "image_base": hex(IMAGE_BASE),
        "n_instruction_hits": len(instr_hits),
        "n_functions": len(ranked),
        "top_functions": ranked[:40],
    }
    out_path = Path(r"<fm27game>/tracks/t27_condition_jadedness_daily_recovery_decomp/scan_result.json")
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\nInstruction hit sites: %d  Functions touched: %d" % (len(instr_hits), len(ranked)))
    print("\nTop functions by score:")
    for d in ranked[:20]:
        print("  %s score=%d insns=%d fields=%s comps=%s" % (d["func_rva"], d["score"], d["n_insns"], d["field_names"], d["comp_labels"]))
    print("saved", out_path)


if __name__ == "__main__":
    main()
