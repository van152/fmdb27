#!/usr/bin/env python3
"""Extract constants, field offsets, RIP-relative targets, and call targets
from the line-by-line disassembly of the 4 target functions.
"""
import json, re, sys
from pathlib import Path

DISASM_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("out/disasm")
OUT_JSON = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("out/constant_catalog.json")

LINE_RE = re.compile(r"^(0x[0-9a-fA-F]+):\s+(\S+)\s+(.*)$")
F32_RE = re.compile(r"f32=([-0-9.]+)")
F64_RE = re.compile(r"f64=([-0-9.]+)")
RIP_RE = re.compile(r";\s*\[(0x[0-9a-fA-F]+)\]\s*(.*)")
CALL_RE = re.compile(r"\bcall\s+(0x[0-9a-fA-F]+)")
JMP_RE = re.compile(r"\bjmp\s+(0x[0-9a-fA-F]+)")
MEM_OFF_RE = re.compile(r"\[(r[a-z0-9]{2,4}|rbp|rsp|rbx|r1[0-5])\s*\+\s*(0x[0-9a-fA-F]+)\]")
MEM_OFF_RE2 = re.compile(r"\[(r[a-z0-9]{2,4}|rbp|rsp|rbx|r1[0-5])\s*-\s*(0x[0-9a-fA-F]+)\]")
IMM_HEX_RE = re.compile(r",\s*(0x[0-9a-fA-F]+)\s*$")
IMM_DEC_RE = re.compile(r",\s*(-?\d+)\s*$")
CMP_IMM_RE = re.compile(r"\b(cmp|test|add|sub|imul|xor|or|and|shl|shr|sar)\b.*(0x[0-9a-fA-F]+)$")

def parse_file(path):
    rec = {
        "file": path.name,
        "instructions": 0,
        "int_imm": [],
        "f32_consts": [],
        "f64_consts": [],
        "rip_reads": [],
        "calls": [],
        "jmps": [],
        "mem_field_offsets": [],
        "movzx_byte": [],
    }
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE_RE.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16)
        mnemonic = m.group(2)
        opstr = m.group(3)
        full = mnemonic + " " + opstr
        rec["instructions"] += 1

        # f32/f64 annotation (after ;)
        ann = ""
        if ";" in full:
            _, ann = full.split(";", 1)
            ann = ann.strip()

        fm = F32_RE.search(ann)
        if fm:
            rec["f32_consts"].append({"addr": hex(addr), "value": float(fm.group(1))})
        fm = F64_RE.search(ann)
        if fm:
            rec["f64_consts"].append({"addr": hex(addr), "value": float(fm.group(1))})

        # RIP-relative target annotation (ann has no leading ';')
        rm = re.search(r"\[(0x[0-9a-fA-F]+)\]\s*(.*)", ann)
        if rm:
            rec["rip_reads"].append({
                "addr": hex(addr), "target": rm.group(1),
                "annotation": rm.group(2).strip(),
                "mnemonic": mnemonic,
            })

        # Calls / Jumps
        cm = CALL_RE.search(full)
        if cm:
            rec["calls"].append({"addr": hex(addr), "target": cm.group(1)})
        jm = JMP_RE.search(full)
        if jm:
            rec["jmps"].append({"addr": hex(addr), "target": jm.group(1)})

        # Integer immediates (hex at end of opstr)
        im = IMM_HEX_RE.search(opstr)
        if im:
            rec["int_imm"].append({
                "addr": hex(addr), "value_hex": im.group(1), "value_dec": int(im.group(1), 16),
                "mnemonic": mnemonic, "op": opstr.strip(),
            })
        else:
            imd = IMM_DEC_RE.search(opstr)
            if imd and mnemonic not in ("jmp","je","jne","jg","jl","jge","jle","ja","jb","jbe","jae","jz","jnz","js","jns"):
                rec["int_imm"].append({
                    "addr": hex(addr), "value_hex": hex(int(imd.group(1)) & 0xFFFFFFFF),
                    "value_dec": int(imd.group(1)), "mnemonic": mnemonic, "op": opstr.strip(),
                })

        # Memory field offsets [reg+off] / [reg-off]
        for om in MEM_OFF_RE.finditer(opstr):
            rec["mem_field_offsets"].append({
                "addr": hex(addr), "offset": om.group(2), "sign": "+", "reg": om.group(1), "mnemonic": mnemonic,
            })
        for om in MEM_OFF_RE2.finditer(opstr):
            rec["mem_field_offsets"].append({
                "addr": hex(addr), "offset": om.group(2), "sign": "-", "reg": om.group(1), "mnemonic": mnemonic,
            })

        # movzx byte ptr [reg+off]
        if "movzx" in mnemonic and "byte ptr" in opstr:
            mm = re.search(r"\[(r[a-z0-9]{2,4}|rbp|rsp|rbx|r1[0-5])\s*\+\s*(0x[0-9a-fA-F]+)\]", opstr)
            if mm:
                rec["movzx_byte"].append({
                    "addr": hex(addr), "reg": mm.group(1), "offset": mm.group(2),
                })

    return rec

def main():
    results = {}
    for f in sorted(DISASM_DIR.glob("*.txt")):
        r = parse_file(f)
        results[f.stem] = r
        print(f"== {f.name}: {r['instructions']} insns, "
              f"{len(r['int_imm'])} ints, {len(r['f32_consts'])} f32, {len(r['f64_consts'])} f64, "
              f"{len(r['rip_reads'])} rip, {len(r['calls'])} calls, {len(r['jmps'])} jmps, "
              f"{len(r['mem_field_offsets'])} memrefs")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nWrote {OUT_JSON}")

if __name__ == "__main__":
    main()
