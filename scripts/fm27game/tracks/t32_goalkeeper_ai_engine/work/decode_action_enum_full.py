#!/usr/bin/env python3
"""Fully decode the simatch ACTION enum from function 0x007DA0A0.

Two jump tables:
  primary   0x4CA5C7C  indexed by (id-1)  for id in 1..0x2D
  secondary 0x4CA5D30  indexed by id       for id > 0x2D
Each target sets a 5-byte action descriptor at [rsp+0x20..0x2B]:
  0x20 category code (1/4/5)   0x28 "ball involvement" flag
  0x29 behaviour bitmask       0x2A behaviour bitmask   0x2B anim id
and passes r9 = pointer to a name string in .text/.data ("GK_SAVE_CATCH" etc).
"""
from __future__ import annotations
import json, mmap, struct
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
FUNC_LO, FUNC_HI = 0x7DA0A0, 0x7DA550
PRIMARY, SECONDARY = 0x4CA5C7C, 0x4CA5D30


class Img:
    def __init__(self):
        self.f = open(DLL, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e + 20)[0]
        opt = e + 24
        self.base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        sh = opt + optsz
        self.secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            self.secs.append((name, va, vsz, rsz, rp))

    def r2o(self, rva):
        for name, va, vsz, rsz, rp in self.secs:
            if va <= rva < va + rsz:
                return rp + (rva - va)
        return None

    def read(self, rva, n):
        o = self.r2o(rva)
        return b"" if o is None else self.mm[o:o + n]

    def cstr(self, rva, maxlen=64):
        o = self.r2o(rva)
        if o is None:
            return None
        raw = self.mm[o:o + maxlen]
        nul = raw.find(b"\x00")
        if nul < 2:
            return None
        try:
            s = raw[:nul].decode("ascii")
        except UnicodeDecodeError:
            return None
        return s if s.replace("_", "").isalnum() else None


def main():
    img = Img()
    prim = struct.unpack_from("<45i", img.read(PRIMARY, 45 * 4))
    sec = struct.unpack_from("<64i", img.read(SECONDARY, 64 * 4))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    rows = []
    for aid in range(1, 64):
        if aid <= 0x2D:
            tgt = (PRIMARY + prim[aid - 1]) & 0xFFFFFFFF
        else:
            tgt = (SECONDARY + sec[aid]) & 0xFFFFFFFF
        if not (FUNC_LO <= tgt < FUNC_HI):
            rows.append(dict(action_id=aid, target=hex(tgt), valid=False))
            continue
        # Walk forward capturing descriptor stores and the name pointer until
        # reaching the shared tail (call to 0x81FFF0 at >= 0x7DA100).
        code = img.read(tgt, 0x60)
        desc = {}
        name = None
        tail = None
        for ins in md.disasm(code, tgt):
            if ins.mnemonic == "call":
                tail = int(ins.op_str, 16)
                break
            if ins.mnemonic == "jmp":
                tail = int(ins.op_str, 16)
                break
            op = ins.op_str
            if "byte ptr [rsp + 0x" in op:
                off = int(op.split("[rsp + 0x")[1].split("]")[0], 16)
                if off in (0x20, 0x28, 0x29, 0x2A, 0x2B):
                    src = op.split(", ")[-1]
                    try:
                        val = int(src, 16)
                    except ValueError:
                        val = None
                    if val is not None:
                        if ins.mnemonic == "mov":
                            desc[f"0x{off:02x}"] = val
                        elif ins.mnemonic == "or":
                            desc[f"0x{off:02x}"] = desc.get(f"0x{off:02x}", 0) | val
                        elif ins.mnemonic == "and":
                            desc[f"0x{off:02x}"] = desc.get(f"0x{off:02x}", 0) & val
                    elif ins.mnemonic == "mov" and off == 0x2A:
                        # textual variant: movzx ecx, byte ptr [rsp+0x2a]; and cl, X; or cl, Y
                        pass
            if ins.mnemonic == "lea" and "r9," in ins.op_str and "rip" in ins.op_str:
                disp = int(op.split("+")[-1].split("]")[0].strip(), 16)
                name = img.cstr((ins.address + ins.size + disp) & 0xFFFFFFFF)
            # stop at the block-terminating unconditional jump
            if ins.mnemonic == "jmp" and "rsp + 0x20" in op:
                # final tail call: lea r8,[rsp+0x20]; ... (handled by call above)
                continue
        rows.append(dict(action_id=aid, target=hex(tgt), valid=True, name=name,
                         desc=desc, tail_in_func=(tail is not None and FUNC_LO <= tail < FUNC_HI)))
    out = Path("<fm27game>/tracks/t32_goalkeeper_ai_engine/work/action_enum_full.json")
    out.write_text(json.dumps(dict(
        func="0x007DA0A0", primary_table=hex(PRIMARY), secondary_table=hex(SECONDARY),
        descriptor_layout=dict(category_0x20="action category (1,4,5)",
                               flag_0x28="ball-contact flag",
                               mask_0x29="behaviour bitmask A",
                               mask_0x2a="behaviour bitmask B",
                               anim_0x2b="animation index (e.g. 0x2d for GK_SAVE_PARRY)"),
        rows=rows), indent=1), encoding="utf-8")
    for r in rows:
        if r.get("valid"):
            print(f"0x{r['action_id']:02X} {str(r.get('name')):24s} {r['desc']}")


if __name__ == "__main__":
    main()
