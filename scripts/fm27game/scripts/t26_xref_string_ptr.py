#!/usr/bin/env python3
"""T26: scan data sections for qword pointers to given string RVAs (read-only static)."""
import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from t25_re_toolkit import PluginToolkit

tk = PluginToolkit()
base = tk.image_base
mm = tk.mm

def find_str(s):
    raw = s.encode("latin1")
    p = mm.find(raw)
    return tk.off2rva(p) if p >= 0 else None

targets = {
    "TEAM_PICKING_STYLE": find_str("TEAM_PICKING_STYLE"),
    "TEAM_SELECTION": find_str("TEAM_SELECTION"),
    "SQUAD_SELECTION": find_str("SQUAD_SELECTION"),
    "SUBSTITUTION": find_str("SUBSTITUTION"),
    "ROTATION": find_str("ROTATION"),
    "CONDITION": find_str("CONDITION"),
    "AGREED_PLAYING_TIME": find_str("AGREED_PLAYING_TIME"),
}
print("string RVAs:", {k: (hex(v) if v is not None else None) for k, v in targets.items()})

str_vas = {k: (base + v) for k, v in targets.items() if v is not None}
vas_set = set(str_vas.values())
# reverse map va -> name
va2name = {v: k for k, v in str_vas.items()}

# scan non-exec data sections for qword pointers into these strings
data_secs = [s for s in tk.secs if not (s["chars"] & 0x20000000) and s["rsz"] > 0]
hits = []
for s in data_secs:
    start, end = s["rp"], s["rp"] + s["rsz"]
    # iterate qwords
    off = start
    while off + 8 <= end:
        q = struct.unpack_from("<Q", mm, off)[0]
        if q in va2name:
            rva = s["va"] + (off - start)
            hits.append({"str": va2name[q], "str_rva": hex(targets[va2name[q]]),
                         "ptr_rva": hex(rva), "ptr_va": hex(q), "section": s["name"]})
        off += 8

print(f"\nptr hits: {len(hits)}")
for h in hits[:80]:
    print(h)
tk.close()
