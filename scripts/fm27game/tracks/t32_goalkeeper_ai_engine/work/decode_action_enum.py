#!/usr/bin/env python3
"""Decode simatch GK/player ACTION enum: id -> jump-table target -> name + anim flag bytes."""
from __future__ import annotations
import bisect, json, mmap, struct
from pathlib import Path
import capstone

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")


class Img:
    def __init__(self, path=DLL):
        self.f = open(path, "rb")
        self.mm = mmap.mmap(self.f.fileno(), 0, access=mmap.ACCESS_READ)
        e = struct.unpack_from("<I", self.mm, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.mm, e + 6)[0]
        optsz = struct.unpack_from("<H", self.mm, e + 20)[0]
        opt = e + 24
        self.image_base = struct.unpack_from("<Q", self.mm, opt + 24)[0]
        sh = opt + optsz
        self.secs = []
        for i in range(nsec):
            o = sh + i * 40
            name = self.mm[o:o + 8].rstrip(b"\0").decode("latin1")
            vsz, va, rsz, rp = struct.unpack_from("<IIII", self.mm, o + 8)
            ch = struct.unpack_from("<I", self.mm, o + 36)[0]
            self.secs.append(dict(name=name, va=va, vsz=vsz, rsz=rsz, rp=rp, chars=ch))

    def rva2off(self, rva):
        for s in self.secs:
            if s["va"] <= rva < s["va"] + s["rsz"]:
                return s["rp"] + (rva - s["va"])
        return None

    def read(self, rva, n):
        o = self.rva2off(rva)
        return b"" if o is None else self.mm[o:o + n]

    def str_at(self, rva, maxlen=64):
        raw = self.read(rva, maxlen)
        nul = raw.find(b"\x00")
        if nul >= 3:
            try:
                s = raw[:nul].decode("ascii")
            except UnicodeDecodeError:
                return None
            if s.isprintable():
                return s
        return None


def main():
    img = Img()
    FALLBACK = 0x7DA100          # shared tail: call add_action
    base = 0x4CA5C7C
    n = 45                        # ids 1..0x2d
    entries = struct.unpack_from(f"<{n}i", img.read(base, n * 4))
    rows = []
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for i, rel in enumerate(entries):
        aid = i + 1
        tgt = (base + rel) & 0xFFFFFFFF
        code = img.read(tgt, 0x60)
        name = None
        flags = {}
        path = []
        for ins in md.disasm(code, img.image_base + tgt):
            irva = ins.address - img.image_base
            if irva > FALLBACK and ins.mnemonic in ("jmp", "ret"):
                break
            path.append((hex(irva), ins.mnemonic, ins.op_str))
            if ins.mnemonic == "lea" and "rip" in ins.op_str:
                # lea r9,[rip + X]
                disp = int(ins.op_str.split("+")[-1].split("]")[0].strip(), 16)
                trva = ins.address + ins.size + disp - img.image_base
                s = img.str_at(trva)
                if s:
                    name = s
            if ins.mnemonic == "mov" and "byte ptr [rsp + 0x" in ins.op_str and ", 1" in ins.op_str:
                off = ins.op_str.split("[rsp + ")[1].split("]")[0]
                flags[off] = 1
            if ins.mnemonic == "or" and "byte ptr [rsp + 0x" in ins.op_str:
                off = ins.op_str.split("[rsp + ")[1].split("]")[0]
                imm = ins.op_str.split(", ")[-1]
                flags[off] = flags.get(off, 0) | int(imm, 16)
            if ins.mnemonic == "mov" and "byte ptr [rsp + 0x2b]" in ins.op_str:
                flags["0x2b"] = int(ins.op_str.split(", ")[-1], 16)
            if len(path) > 26:
                break
        rows.append(dict(action_id=aid, action_id_hex=hex(aid), target=hex(tgt),
                         name=name, flags=flags, flow=path[:14]))
    out = Path(r"<fm27game>/tracks/t32_goalkeeper_ai_engine/work/action_enum.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(table_rva=hex(base), n=n, fallback=hex(FALLBACK), rows=rows), indent=1),
                   encoding="utf-8")
    for r in rows:
        print(f"id=0x{r['action_id']:02X} {str(r['name']):26s} flags={r['flags']} tgt={r['target']}")


if __name__ == "__main__":
    main()
