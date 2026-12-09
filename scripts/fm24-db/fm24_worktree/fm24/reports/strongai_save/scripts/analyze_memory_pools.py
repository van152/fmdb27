from __future__ import annotations
import json
import re
import struct
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "reports" / "save_decode" / "extracted_dalian" / "1 1-大连人"
OUT = ROOT / "reports" / "memory_pools_record_probe.json"

def main():
    data = (BASE / "memory_pools.dat").read_bytes()
    runs = list(re.finditer(rb"[\x20-\x7e]{4,}", data))
    records = []
    for i, m in enumerate(runs):
        end = m.end()
        next_start = runs[i+1].start() if i+1 < len(runs) else len(data)
        gap = next_start - end
        meta = data[end:next_start]
        u32s = [struct.unpack_from("<I", meta, j)[0] for j in range(0, len(meta)-3, 4)]
        records.append({
            "offset": m.start(), "name": m.group().decode("ascii", "replace"),
            "name_bytes": len(m.group()), "gap_to_next": gap,
            "metadata_hex": meta[:16].hex(), "metadata_u32le": u32s[:4],
        })
    len_match = sum(1 for r in records if len(r["metadata_u32le"]) >= 2 and r["metadata_u32le"][1] == r["name_bytes"])
    first_counts = {}
    for r in records:
        if r["metadata_u32le"]:
            k = str(r["metadata_u32le"][0])
            first_counts[k] = first_counts.get(k, 0) + 1
    summary = {
        "size": len(data), "version": struct.unpack_from("<H", data, 6)[0],
        "u32_at_8": struct.unpack_from("<I", data, 8)[0],
        "ascii_run_count": len(records),
        "gap_histogram": {str(k): sum(1 for r in records if r["gap_to_next"] == k) for k in sorted(set(r["gap_to_next"] for r in records))},
        "second_u32_equals_name_length": len_match,
        "first_u32_histogram": first_counts,
        "records": records,
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("size", "version", "u32_at_8", "ascii_run_count", "gap_histogram", "second_u32_equals_name_length", "first_u32_histogram")}, indent=2))
    for r in records[:100]:
        print(f"+{r['offset']:04x} {r['name'][:70]!r} len={r['name_bytes']} gap={r['gap_to_next']} meta={r['metadata_hex']} u32={r['metadata_u32le']}")
    print("report:", OUT)

if __name__ == "__main__":
    main()