#!/usr/bin/env python3
"""T26: locate TEAM_PICKING_STYLE strings and xref their readers (read-only static)."""
import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from t25_re_toolkit import PluginToolkit

tk = PluginToolkit()
mm = tk.mm

def find_str(s, lo=0, hi=None):
    raw = s.encode("latin1")
    p = mm.find(raw, lo, hi) if hi is not None else mm.find(raw, lo)
    return tk.off2rva(p) if p >= 0 else None

for s in ["TEAM_PICKING_STYLE", "TPS_SLIGHTLY_RESERVE_PICKING", "TPS_CLUB_NATION_CHOICE_FACTORS",
          "TPS_STREAMLINE_IMPLEMENTATION", "TEAM_SELECTION", "SQUAD_SELECTION", "SUBSTITUTION",
          "ROTATION", "MATCH_SHARPNESS", "CONDITION", "AGREED_PLAYING_TIME"]:
    r = find_str(s)
    print(f"{s:45s} -> {hex(r) if r is not None else 'not-found'}")

print("\n--- xref-data on TEAM_PICKING_STYLE ---")
r = find_str("TEAM_PICKING_STYLE")
if r:
    hits = tk.xref_data(r, limit=40)
    for h in hits:
        print(h)

tk.close()
