import bisect
import json
import struct
from collections import Counter
from pathlib import Path

import pefile

root = Path(__file__).resolve().parents[1]
path = root / "input" / "editor.exe"
raw = path.read_bytes()
pe = pefile.PE(str(path), fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
pdata = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
runs = [(0x1421A8900, 1605), (0x1429550F0, 1650)]
entries = [struct.unpack_from("<III", pe.get_data(pdata.VirtualAddress, pdata.Size), off)
           for off in range(0, pdata.Size - 11, 12)]
entries.sort()
begins = [e[0] for e in entries]
for start, count in runs:
    off = pe.get_offset_from_rva(start - base)
    vals = list(struct.unpack_from("<Q", raw, off + i * 8)[0] for i in range(count))
    exact = in_owner = 0
    owner_rows = []
    for i, va in enumerate(vals):
        rva = va - base
        j = bisect.bisect_right(begins, rva) - 1
        if j >= 0 and entries[j][0] == rva:
            exact += 1
        if j >= 0 and entries[j][0] <= rva < entries[j][1]:
            in_owner += 1
            if len(owner_rows) < 20:
                owner_rows.append((i, hex(va), hex(base + entries[j][0]), hex(base + entries[j][1])))
    print("\nRUN", hex(start), count, "end", hex(start + count * 8), "fileoff", hex(off))
    print("prev_qword", hex(struct.unpack_from("<Q", raw, off - 8)[0]), "after", hex(struct.unpack_from("<Q", raw, off + count * 8)[0]))
    print("exact_RF_starts", exact, "inside_RF", in_owner, "no_RF", count - in_owner, "unique", len(set(vals)))
    print("first", [(i, hex(vals[i])) for i in range(16)])
    print("around80", [(i, hex(vals[i])) for i in range(76, 85)])
    print("last", [(i, hex(vals[i])) for i in range(count - 12, count)])
    print("top targets", [(hex(v), n) for v, n in Counter(vals).most_common(10)])
    print("sample owners", owner_rows)
