from __future__ import annotations
import collections
import json
import struct
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "reports" / "save_decode" / "extracted_dalian" / "1 1-大连人" / "memory_pools.dat"
OUT = ROOT / "reports" / "memory_pools_decoded.json"

def main():
    data = INPUT.read_bytes()
    if data[2:6] != b"tad.":
        raise ValueError("not tad. data")
    version = struct.unpack_from("<H", data, 6)[0]
    count, aux = struct.unpack_from("<HH", data, 8)
    pos = 14
    records = []
    errors = []
    for i in range(count):
        start = pos
        end = data.find(b"\x00", pos)
        if end < 0:
            errors.append({"index": i, "error": "missing NUL", "offset": pos})
            break
        raw_name = data[pos:end]
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError:
            name = raw_name.decode("utf-8", "replace")
        meta = data[end:end+8]
        if len(meta) != 8:
            errors.append({"index": i, "error": "short metadata", "offset": end})
            break
        word0, word1 = struct.unpack("<II", meta)
        records.append({
            "index": i, "offset": start, "name": name,
            "name_length": len(raw_name), "metadata_offset": end,
            "metadata_hex": meta.hex(), "metadata_u32le": [word0, word1],
            "word0_is_zero": word0 == 0,
            "word1_equals_name_length": word1 == len(raw_name),
        })
        pos = end + 8
    summary = {
        "input": str(INPUT), "size": len(data), "magic": "tad.", "version": version,
        "header_u16_at_8": count, "header_u16_at_10": aux,
        "announced_record_count": count, "parsed_record_count": len(records),
        "end_offset": pos, "trailing_bytes": len(data) - pos,
        "word0_zero_count": sum(r["word0_is_zero"] for r in records),
        "word1_name_length_count": sum(r["word1_equals_name_length"] for r in records),
        "name_histogram": dict(collections.Counter(r["name"] for r in records)),
        "errors": errors, "records": records,
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in (
        "size", "version", "header_u16_at_8", "header_u16_at_10",
        "announced_record_count", "parsed_record_count", "end_offset", "trailing_bytes",
        "word0_zero_count", "word1_name_length_count", "errors")}, ensure_ascii=False, indent=2))
    print("first:", [r["name"] for r in records[:15]])
    print("last:", [r["name"] for r in records[-15:]])
    print("unique_names:", len(set(r["name"] for r in records)))
    print("report:", OUT)

if __name__ == "__main__":
    main()