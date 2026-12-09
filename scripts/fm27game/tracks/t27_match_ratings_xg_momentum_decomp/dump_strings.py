#!/usr/bin/env python3
"""Dump specific strings/bytes from game_plugin.dll at key RVAs for documentation."""
from __future__ import annotations

import pefile

DLL = r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll"
pe = pefile.PE(DLL)


def get_rva(rva, n):
    return pe.get_data(rva, n)


def cstring(rva, maxn=120):
    data = get_rva(rva, maxn)
    b = bytearray()
    for byte in data:
        if byte == 0:
            break
        b.append(byte)
    try:
        return b.decode("utf-8", errors="replace")
    except Exception:
        return repr(bytes(b))


def hexdump(rva, n):
    data = get_rva(rva, n)
    return data.hex()


sites = {
    "rating_string_Calculated_performance_rating": 0x1C5FD4,
    "xg_xg_map": 0x348C5A,
    "xg_xg_table": 0x348C61,
    "xg_momentum": 0x348C6A,
    "momentum_?momentum_weightings_data": 0x34C89F,
    "momentum_MOMENTUM": 0x34C8E9,
    "momentum_maximise_tactical_understanding": 0x34CB99,
    "rating_field@0x4c360a1": 0x4C360A1,
    "rating_field@0x4c360a4": 0x4C360A4,
    "rating_field@0x4c360ac": 0x4C360AC,
    "rating_field@0x4c36255": 0x4C36255,
    "rating_field@0x4c3626b": 0x4C3626B,
    "momentum_[reason": 0x4C5F3BA,
    "momentum_[string@0x4c5f384": 0x4C5F384,
    "momentum_[string@0x4c5f39e": 0x4C5F39E,
    "momentum_[string@0x4c5f3ac": 0x4C5F3AC,
}
for name, rva in sites.items():
    try:
        print(f"=== {name} @ {rva:#x} ===")
        print("  cstring:", repr(cstring(rva)))
        print("  hex16:", hexdump(rva, 16))
    except Exception as e:
        print(f"=== {name} @ {rva:#x} ERROR {e} ===")

# Read weightings data symbol area bytes
print("\n=== momentum_weightings_data area @ 0x34C89F (64 bytes) ===")
print(hexdump(0x34C89F, 64))
print("=== xg_map area @ 0x348C5A (48 bytes) ===")
print(hexdump(0x348C5A, 48))
