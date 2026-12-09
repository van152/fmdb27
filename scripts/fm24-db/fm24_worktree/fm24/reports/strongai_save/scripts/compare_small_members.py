from __future__ import annotations
import collections
import hashlib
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
    base = ROOT / "reports" / "save_decode" / "compare_members" / f"save{i}" / "1 1- 失\u200b业中"
    SAMPLES.append((f"career_{i}", base))
OUT = ROOT / "reports" / "small_member_corpus.json"

def runs(data):
    return [{"offset": m.start(), "text": m.group().decode("ascii", "replace")} for m in re.finditer(rb"[\x20-\x7e]{4,}", data)]

def main():
    out = []
    for label, base in SAMPLES:
        rec = {"sample": label}
        for name in ("game_info.dat", "memory_pools.dat", "save_game_summary.dat", "humans.dat"):
            p = base / name
            data = p.read_bytes()
            r = runs(data)
            item = {
                "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                "version": struct.unpack_from("<H", data, 6)[0],
                "u32_at_8": struct.unpack_from("<I", data, 8)[0],
                "ascii_run_count": len(r), "ascii_runs": r,
            }
            if name == "memory_pools.dat":
                count, aux = struct.unpack_from("<HH", data, 8)
                item["header_count_u16"] = count
                item["header_aux_u16"] = aux
                item["run_count_minus_magic"] = max(0, len(r) - 1)
                item["run_count_matches_header"] = (len(r) - 1 == count)
            if name == "game_info.dat":
                item["patch_like_strings"] = [x for x in r if x["offset"] >= 0x100]
            rec[name] = item
        out.append(rec)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for r in out:
        print(f"=== {r['sample']} ===")
        for name in ("game_info.dat", "memory_pools.dat", "save_game_summary.dat", "humans.dat"):
            x = r[name]
            if name == "memory_pools.dat":
                print(f"{name}: size={x['size']} sha={x['sha256']} header_count={x['header_count_u16']} aux={x['header_aux_u16']} ascii_runs={x['ascii_run_count']} count_match={x['run_count_matches_header']}")
                print("  first names:", [z['text'] for z in x['ascii_runs'][1:12]])
                print("  last names:", [z['text'] for z in x['ascii_runs'][-8:]])
            elif name == "game_info.dat":
                print(f"{name}: size={x['size']} sha={x['sha256']} version={x['version']} u32@8={x['u32_at_8']} patch_strings={len(x['patch_like_strings'])}")
                print("  first patches:", [z['text'] for z in x['patch_like_strings'][:8]])
            else:
                print(f"{name}: size={x['size']} sha={x['sha256']} version={x['version']} u32@8={x['u32_at_8']}")
    print("report:", OUT)

if __name__ == "__main__":
    main()