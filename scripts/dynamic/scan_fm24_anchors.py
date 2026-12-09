#!/usr/bin/env python3
"""Locate FM24 fm.exe PE layout, RTTI vtables, CA weight tables, and core globals."""
from __future__ import annotations

import json
import pathlib
import struct
import pefile
import os

FM24_EXE = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "fm24" + "/" + "fm.exe")
FM27_DLL = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "bin" + "/" + "game_plugin.dll")

def main():
    pe = pefile.PE(str(FM24_EXE), fast_load=True)
    data = pe.__data__
    img_base = pe.OPTIONAL_HEADER.ImageBase
    print(f"FM24 ImageBase={hex(img_base)} SizeOfImage={hex(pe.OPTIONAL_HEADER.SizeOfImage)}")
    for s in pe.sections:
        nm = s.Name.decode("latin1", errors="ignore").rstrip("\x00")
        print(f"  {nm:<10} VA={hex(s.VirtualAddress)} VS={hex(s.Misc_VirtualSize)} Raw={hex(s.PointerToRawData)} RS={hex(s.SizeOfRawData)}")

    # Check PCG multiplier
    pcg = struct.pack("<Q", 0x5851F42D4C957F2D)
    c = 0
    idx = 0
    while True:
        idx = data.find(pcg, idx)
        if idx == -1:
            break
        c += 1
        idx += 8
    print("PCG 0x5851F42D4C957F2D hits in FM24:", c)

    # Check RTTI & strings
    pats = [
        b".?AVACTUAL_PLAYER@@",
        b".?AVFULL_CONTRACT@@",
        b".?AVCLUB@@",
        b".?AVNON_PLAYER@@",
        b".?AVPERSON@@",
        b".?AVPLAYER@@",
        b".?AVTEAM@@",
        b"MATCH_MOMENTUM_MANAGER",
        b"PLAYER_VALUATION",
        b"PLAYER_ROLE_DEFINITIONS",
        b"current_date",
        b"simatch",
    ]
    found = {}
    for pat in pats:
        pos = data.find(pat)
        if pos != -1:
            rva = pe.get_rva_from_offset(pos)
            print(f"  FOUND {pat.decode():<28} file={hex(pos)} RVA={hex(rva)}")
            found[pat.decode()] = hex(rva)
        else:
            print(f"  MISS  {pat.decode()}")

    # Check if FM27's exact CA weight table or CA function signature bytes exist in FM24!
    pe27 = pefile.PE(str(FM27_DLL), fast_load=True)
    d27 = pe27.__data__
    # Check 0x017590D0 prologue & unique constants (e.g., 0x1DCD6500 = 500M, 0x3D091 = 250001)
    for label, val in [("500M_0x1DCD6500", 0x1DCD6500), ("250001_0x3D091", 0x3D091)]:
        needle = struct.pack("<I", val)
        hits = []
        i = 0
        while len(hits) < 10:
            i = data.find(needle, i)
            if i == -1:
                break
            try:
                hits.append(hex(pe.get_rva_from_offset(i)))
            except Exception:
                pass
            i += 4
        print(f"  IMM32 {label}: {hits}")

    # Search for FM27 CA position weight floats or 0x0175C030 distinctive bytes
    ca_off27 = pe27.get_offset_from_rva(0x0175C030)
    print("  FM27 0x0175C030 first 32B:", d27[ca_off27:ca_off27+32].hex())
    # Look for exact 16-byte chunks from 0x0175C030..+0x200 in FM24
    ca_matches = []
    for delta in range(0, 0x180, 16):
        chunk = d27[ca_off27+delta:ca_off27+delta+16]
        pos = data.find(chunk)
        if pos != -1:
            ca_matches.append((hex(delta), hex(pe.get_rva_from_offset(pos))))
    print("  FM27 0x0175C030 chunk hits in FM24:", ca_matches[:10])

    # Also check 0x017590D0 (CA calc) chunks in FM24
    ca2_off27 = pe27.get_offset_from_rva(0x017590D0)
    ca2_matches = []
    for delta in range(0, 0x300, 16):
        chunk = d27[ca2_off27+delta:ca2_off27+delta+16]
        pos = data.find(chunk)
        if pos != -1:
            ca2_matches.append((hex(delta), hex(pe.get_rva_from_offset(pos))))
    print("  FM27 0x017590D0 chunk hits in FM24:", ca2_matches[:10])

    # Check if FM24 is unpacked (code entropy / readable RTTI)
    out_p = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "scripts" + "/" + "fm24_static_scan.json")
    out_p.write_text(json.dumps({"image_base": hex(img_base), "pcg_hits": c, "rtti": found, "ca_c030_matches": ca_matches[:10], "ca_90d0_matches": ca2_matches[:10]}, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
