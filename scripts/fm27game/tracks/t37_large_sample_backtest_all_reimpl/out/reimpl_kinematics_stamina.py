#!/usr/bin/env python3
"""T32 evidence harness, not a fabricated match-physics simulator.

Only exposes binary facts established by disassembly. Exact gameplay coefficients,
frame state and integration order have not been recovered, so a numerical 90-min
simulation would be speculation; simulate_90_minutes intentionally refuses.
"""
from __future__ import annotations
import json, struct
from pathlib import Path

DLL = Path(r"<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll")
# File-backed ASCII labels referenced by the observed attribute-map routine.
ATTRIBUTE_RVAS = {
    "Acceleration": 0x4E8CD2D,
    "Agility": 0x4E8CD52,
    "Balance": 0x4E8CD67,
    "Natural Fitness": 0x4E8CE68,
    "Pace": 0x4E8CE84,
    "Stamina": 0x4E8CECC,
    "Strength": 0x4E8CED4,
}
ATTRIBUTE_MAP_ROUTINE_RVA = 0x35E12C0
ATTRIBUTE_LOOKUP_LEAF_RVA = 0x2EF4700
ENVIRONMENT_CANDIDATE_RVA = 0x380DEA0
EXPECTED_ENV_PROLOGUE = bytes.fromhex("5541574156415541545657534881ec28")

class UnresolvedModelError(RuntimeError):
    pass

def _pe_sections(blob: bytes):
    pe = struct.unpack_from("<I", blob, 0x3C)[0]
    n = struct.unpack_from("<H", blob, pe + 6)[0]
    opt = pe + 24
    nopt = struct.unpack_from("<H", blob, pe + 20)[0]
    for i in range(n):
        p = opt + nopt + 40*i
        name = blob[p:p+8].split(b"\0",1)[0].decode("ascii", "replace")
        vs, va, rawsz, raw = struct.unpack_from("<IIII", blob, p+8)
        flags = struct.unpack_from("<I", blob, p+36)[0]
        yield name, va, rawsz, raw, flags

def _rva_bytes(blob: bytes, rva: int, n: int) -> bytes:
    for _, va, rawsz, raw, _ in _pe_sections(blob):
        if va <= rva and rva+n <= va+rawsz:
            return blob[raw+rva-va:raw+rva-va+n]
    raise ValueError(f"RVA {rva:#x} is not backed by a file section")

def inspect_binary(path: Path = DLL) -> dict:
    blob = path.read_bytes()
    pe = struct.unpack_from("<I", blob, 0x3C)[0]
    timestamp = struct.unpack_from("<I", blob, pe+8)[0]
    image_size = struct.unpack_from("<I", blob, pe+24+56)[0]
    strings = {name: _rva_bytes(blob, rva, len(name)+1).split(b"\0",1)[0].decode("ascii")
               for name, rva in ATTRIBUTE_RVAS.items()}
    prologue = _rva_bytes(blob, ENVIRONMENT_CANDIDATE_RVA, len(EXPECTED_ENV_PROLOGUE))
    return {
        "file_size": len(blob), "timestamp": hex(timestamp), "size_of_image": hex(image_size),
        "attribute_labels": strings,
        "attribute_labels_match": all(strings[k] == k for k in strings),
        "environment_candidate_prologue": prologue.hex(),
        "environment_candidate_prologue_match": prologue == EXPECTED_ENV_PROLOGUE,
        "rvas": {"attribute_map_routine": hex(ATTRIBUTE_MAP_ROUTINE_RVA),
                 "attribute_lookup_leaf": hex(ATTRIBUTE_LOOKUP_LEAF_RVA),
                 "environment_candidate_only": hex(ENVIRONMENT_CANDIDATE_RVA)},
        "interpretation": "attribute labels/lookup and a candidate environment routine only; no motion model coefficients recovered"
    }

def simulate_90_minutes(*args, **kwargs):
    """Refuse to invent trajectories when the original model is not known."""
    raise UnresolvedModelError(
        "Exact player/ball integration, time step, attribute transforms, condition costs "
        "and environmental coefficients are not established; refusing to emit a toy curve."
    )

if __name__ == "__main__":
    print(json.dumps(inspect_binary(), indent=2))
