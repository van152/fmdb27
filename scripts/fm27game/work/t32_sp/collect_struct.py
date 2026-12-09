#!/usr/bin/env python3
"""Collect set-piece routine structural facts from game_plugin.dll (read-only static)."""
from __future__ import annotations
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(r"<fm27game>/scripts")))
sys.path.insert(0, str(Path(r"<fm27game>/work/t32_sp")))
from t25_re_toolkit import PluginToolkit
from rtti_x import Rtti2
import capstone

CLASSES = [
    ".?AVATTACK_CORNER_ROUTINE@simatch@@",
    ".?AVATTACK_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch@@",
    ".?AVATTACK_FREE_KICK_WIDE_ROUTINE@simatch@@",
    ".?AVATTACK_FREE_KICK_DEEP_ROUTINE@simatch@@",
    ".?AVATTACK_THROW_IN_ROUTINE@simatch@@",
    ".?AVDEFEND_CORNER_ROUTINE@simatch@@",
    ".?AVDEFEND_FREE_KICK_EDGE_OF_AREA_ROUTINE@simatch@@",
    ".?AVDEFEND_FREE_KICK_WIDE_ROUTINE@simatch@@",
    ".?AVDEFEND_FREE_KICK_DEEP_ROUTINE@simatch@@",
    ".?AVDEFEND_LONG_THROW_IN_ROUTINE@simatch@@",
    ".?AVSET_PIECE_ROUTINE@simatch@@",
]


def chd_children(tk, rtti, col_bcd_rva, depth=0, max_depth=3):
    """Walk nested CHD of a BCD."""
    out = []
    raw = tk.read_rva(col_bcd_rva, 0x1C)
    if not raw or len(raw) < 0x1C:
        return out
    ptd, ncont = struct.unpack_from("<II", raw, 0)
    name = rtti.td_name.get(ptd) or rtti._name_of_td(ptd)
    pchd = struct.unpack_from("<I", raw, 24)[0]
    out.append({"bcd_rva": hex(col_bcd_rva), "class": name, "num_contained": ncont,
                "chd_rva": hex(pchd), "depth": depth})
    if pchd and depth < max_depth:
        h = tk.read_rva(pchd, 16)
        if h and len(h) == 16:
            sig, attr, nb, pa = struct.unpack("<IIII", h)
            if sig == 0:
                for i in range(nb):
                    b = tk.read_rva(pa + i * 4, 4)
                    if not b:
                        continue
                    bcd = struct.unpack("<I", b)[0]
                    # avoid self-recursion (first base is the class itself)
                    if bcd == col_bcd_rva:
                        continue
                    out.extend(chd_children(tk, rtti, bcd, depth + 1, max_depth))
    return out


def vfunc_const_byte(tk, rva):
    code = tk.read_rva(rva, 16)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    ins = list(md.disasm(code, tk.image_base + rva))
    if len(ins) >= 2 and ins[0].mnemonic == "mov" and ins[0].op_str.startswith("al, "):
        try:
            return int(ins[0].op_str.split(",")[1].strip(), 0)
        except ValueError:
            return None
    return None


def jmp_target(tk, rva):
    code = tk.read_rva(rva, 16)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for i in md.disasm(code, tk.image_base + rva):
        if i.mnemonic == "jmp" and i.op_str.startswith("0x"):
            return int(i.op_str, 16) - tk.image_base
        return None
    return None


def build_list_func(tk, rva):
    """Decompile a 'default player instruction list' vfunc: returns list of (condition_type, bytes)."""
    code = tk.read_rva(rva, 0x400)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    res = []
    cur = None
    pend = []
    for i in md.disasm(code, tk.image_base + rva):
        m, o = i.mnemonic, i.op_str
        if m == "cmp" and o.startswith("al, "):
            try:
                cur = int(o.split(",")[1].strip(), 0)
            except ValueError:
                cur = None
        elif m == "mov" and o.startswith("dword ptr [rax], "):
            pend.append(o.split(",")[1].strip())
        elif m == "mov" and o.startswith("word ptr [rax], "):
            pend.append(o.split(",")[1].strip())
        elif m in ("je", "jne") :
            continue
        elif m == "mov" and o.startswith("byte ptr [rax + 2], "):
            pend.append(o.split(",")[1].strip())
        elif m in ("add", "lea") and pend:
            pass
        if m == "mov" and o.startswith("dword ptr [rax], "):
            pass
    return res


def main():
    tk = PluginToolkit()
    rtti = Rtti2(tk)
    out = {}
    for cls in CLASSES:
        d = rtti.dump(cls)
        if not d["found"]:
            out[cls] = {"found": False}
            continue
        td = int(d["td_rva"], 16)
        rec = {"td_rva": d["td_rva"], "vtables": [], "contained": []}
        for vt in d["vtables"]:
            vr = int(vt["vt_rva"], 16)
            entry = {"vt_rva": vt["vt_rva"], "n_vfuncs": len(vt["vfuncs"]),
                     "vfuncs": vt["vfuncs"]}
            # type id via vfunc[6]
            if len(vt["vfuncs"]) > 6:
                entry["type_id_vfunc6"] = vfunc_const_byte(tk, int(vt["vfuncs"][6], 16))
            # vfunc[8], [9] sizes and constants
            for idx in (8, 9, 13, 22, 23, 24):
                if idx < len(vt["vfuncs"]):
                    r = int(vt["vfuncs"][idx], 16)
                    fn = tk.find_func(r)
                    entry[f"vfunc{idx}"] = {"rva": hex(r),
                                            "size": hex(fn[1] - fn[0]) if fn else None}
            rec["vtables"].append(entry)
        # contained classes via COL/CD/BCD of the class
        for c in rtti.cols:
            if c["td"] != td:
                continue
            raw = tk.read_rva(c["pclass"], 24)
            if not raw or len(raw) < 16:
                continue
            csig, attr, nbase, ptd = struct.unpack_from("<IIII", raw, 0)
            if csig != 0:
                continue
            for i in range(nbase):
                b = tk.read_rva(ptd + i * 4, 4)
                if not b:
                    continue
                bcd = struct.unpack("<I", b)[0]
                rec["contained"].extend(chd_children(tk, rtti, bcd, 0, 1))
        out[cls] = rec
    Path(r"<fm27game>/work/t32_sp/routine_struct.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: {"td": v.get("td_rva"),
                          "type_id": v["vtables"][0].get("type_id_vfunc6") if v.get("vtables") else None,
                          "vt": v["vtables"][0]["vt_rva"] if v.get("vtables") else None}
                      for k, v in out.items()}, indent=2))
    tk.close()


if __name__ == "__main__":
    main()
