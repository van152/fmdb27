import json
import struct
from collections import Counter
from pathlib import Path

import pefile

root = Path(__file__).resolve().parents[1]
pe_path = root / "input" / "editor.exe"
raw = pe_path.read_bytes()
pe = pefile.PE(str(pe_path), fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
exec_sections = [(base + s.VirtualAddress,
                  base + s.VirtualAddress + min(s.SizeOfRawData, max(s.Misc_VirtualSize, s.SizeOfRawData)),
                  s.Name.rstrip(bytes([0])).decode("latin1"))
                 for s in pe.sections if s.Characteristics & 0x20000000 and s.SizeOfRawData]
rows = []
for section in pe.sections:
    name = section.Name.rstrip(bytes([0])).decode("latin1")
    if name not in {".debug", ".reloc", ".rdata"}:
        continue
    start = base + section.VirtualAddress
    blob = raw[section.PointerToRawData:section.PointerToRawData + section.SizeOfRawData]
    run_start = None
    run = []
    for off in range(0, len(blob) - 7, 8):
        target = struct.unpack_from("<Q", blob, off)[0]
        target_section = next((n for a, b, n in exec_sections if a <= target < b), None)
        if target_section:
            if run_start is None:
                run_start = start + off
            run.append((target, target_section))
        else:
            if len(run) >= 20:
                counts = Counter(v for v, _ in run)
                rows.append({"section": name, "start_va": run_start,
                             "end_va_exclusive": run_start + 8 * len(run),
                             "pointer_count": len(run),
                             "unique_target_count": len(counts),
                             "target_section_counts": dict(Counter(s for _, s in run)),
                             "first_targets": [hex(v) for v, _ in run[:5]],
                             "target80": hex(run[80][0]) if len(run) > 80 else None})
            run_start, run = None, []
    if len(run) >= 20:
        counts = Counter(v for v, _ in run)
        rows.append({"section": name, "start_va": run_start,
                     "end_va_exclusive": run_start + 8 * len(run),
                     "pointer_count": len(run),
                     "unique_target_count": len(counts),
                     "target_section_counts": dict(Counter(s for _, s in run)),
                     "first_targets": [hex(v) for v, _ in run[:5]],
                     "target80": hex(run[80][0]) if len(run) > 80 else None})
rows.sort(key=lambda r: (-r["pointer_count"], r["start_va"]))
(root / "tmp_b52" / "exec_pointer_runs.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
for row in rows[:80]:
    print(row["section"], hex(row["start_va"]), row["pointer_count"], row["unique_target_count"], row["target_section_counts"], row["target80"])
print("runs>=20", len(rows), "max", rows[0]["pointer_count"] if rows else 0)
