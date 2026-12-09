import struct
from pathlib import Path

data = Path("input/editor.exe").read_bytes()
for value in (0x1421A8900, 0x1429550F0, 0x1421A8900 + 80 * 8, 0x1429550F0 + 80 * 8):
    needle = struct.pack("<Q", value)
    hits = []
    pos = 0
    while True:
        pos = data.find(needle, pos)
        if pos < 0:
            break
        hits.append(pos)
        pos += 1
    print(hex(value), [hex(p) for p in hits[:20]], "count", len(hits))
