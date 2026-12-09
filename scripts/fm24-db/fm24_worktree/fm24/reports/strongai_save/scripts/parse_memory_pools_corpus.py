from __future__ import annotations
import collections
import json
import re
import struct
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
SAMPLES = [("dalian", ROOT / "reports" / "save_decode" / "extracted_dalian" / "1 1-大连人")]
for i in range(1, 4):
    SAMPLES.append((f"career_{i}", ROOT / "reports" / "save_decode" / "compare_members" / f"save{i}" / "1 1- 失\u200b业中"))
OUT = ROOT / "reports" / "memory_pools_corpus.json"

def parse(path: Path):
    data = path.read_bytes()
    if data[2:6] != b"tad.":
        raise ValueError(f"not tad.: {path}")
    version = struct.unpack_from("<H", data, 6)[0]
    count, aux = struct.unpack_from("<HH", data, 8)
    runs = list(re.finditer(rb"[\x20-\x7e]{4,}", data))
    if not runs or runs[0].group() != b"tad.":
        raise ValueError("expected tad. as first printable run")
    pool_runs = runs[1:]
    entries = []
    errors = []
    for i, m in enumerate(pool_runs):
        next_start = pool_runs[i+1].start() if i+1 < len(pool_runs) else len(data)
        gap = next_start - m.end()
        if i == len(pool_runs) - 1 and gap == 4:
            name_raw = data[m.start():m.end()]
            tail = data[m.end():next_start]
            entries.append({"index": i, "offset": m.start(),
                            "name": name_raw.decode("ascii", "replace"),
                            "metadata_bytes": 4, "metadata_hex": tail.hex(),
                            "metadata_u32_0": struct.unpack("<I", tail)[0],
                            "metadata_u32_1": None, "special_terminal": True})
            continue
        trim = 8 - gap
        if trim < 0 or trim > 4:
            errors.append({"index": i, "offset": m.start(), "gap": gap, "error": "unexpected metadata gap"})
            continue
        name_end = m.end() - trim
        name_raw = data[m.start():name_end]
        meta = data[name_end:next_start]
        if len(meta) != 8:
            errors.append({"index": i, "offset": m.start(), "gap": gap, "error": f"metadata length {len(meta)}"})
            continue
        a, b = struct.unpack("<II", meta)
        entries.append({"index": i, "offset": m.start(),
                        "name": name_raw.decode("ascii", "replace"),
                        "name_length": len(name_raw), "metadata_bytes": 8,
                        "metadata_hex": meta.hex(), "metadata_u32_0": a,
                        "metadata_u32_1": b, "special_terminal": False})
    return {
        "sample": path.parent.name, "path": str(path), "size": len(data),
        "sha256": __import__("hashlib").sha256(data).hexdigest(),
        "version": version, "header_count_u16": count, "header_aux_u16": aux,
        "ascii_run_count_including_magic": len(runs),
        "pool_entry_count_from_strings": len(pool_runs),
        "header_count_matches_string_count": len(pool_runs) == count,
        "parsed_entry_count": len(entries), "errors": errors,
        "terminal_entry": entries[-1] if entries else None,
        "name_histogram": dict(collections.Counter(e["name"] for e in entries)),
        "metadata_u0_histogram": dict(collections.Counter(str(e.get("metadata_u32_0")) for e in entries)),
        "metadata_u1_histogram": dict(collections.Counter(str(e.get("metadata_u32_1")) for e in entries)),
        "entries": entries,
    }

def main():
    samples = [parse(base / "memory_pools.dat") for _, base in SAMPLES]
    diffs = []
    for i, a in enumerate(samples):
        for b in samples[i+1:]:
            na, nb = [e["name"] for e in a["entries"]], [e["name"] for e in b["entries"]]
            ca, cb = collections.Counter(na), collections.Counter(nb)
            diffs.append({"a": a["sample"], "b": b["sample"],
                          "shared_unique_names": len(set(na) & set(nb)),
                          "only_a_names": dict(ca - cb), "only_b_names": dict(cb - ca),
                          "sequence_identical": na == nb})
    result = {"samples": samples, "pairwise_name_diffs": diffs}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for s in samples:
        print(f"{s['sample']}: size={s['size']} header_count={s['header_count_u16']} aux={s['header_aux_u16']} strings={s['pool_entry_count_from_strings']} parsed={s['parsed_entry_count']} errors={len(s['errors'])} unique_names={len(s['name_histogram'])} terminal={s['terminal_entry']}")
        print("  common names:", collections.Counter(e['name'] for e in s['entries']).most_common(8))
    print("pairwise:")
    for d in diffs:
        print(f"  {d['a']} <> {d['b']}: shared_unique={d['shared_unique_names']} sequence_identical={d['sequence_identical']} only_a={len(d['only_a_names'])} only_b={len(d['only_b_names'])}")
    print("report:", OUT)

if __name__ == "__main__":
    main()