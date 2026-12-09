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
OUT = ROOT / "reports" / "small_member_triage.json"
NAMES = ["game_info.dat", "memory_pools.dat", "save_game_summary.dat", "humans.dat"]

def printable_runs(data: bytes, min_len: int = 4):
    pattern = re.compile(rb"[\x20-\x7e]{%d,}" % min_len)
    return [{"offset": m.start(), "text": m.group().decode("ascii", "replace")} for m in pattern.finditer(data)]

def main():
    result = []
    for name in NAMES:
        path = BASE / name
        data = path.read_bytes()
        rec = {
            "name": name, "size": len(data), "sha256": __import__("hashlib").sha256(data).hexdigest(),
            "magic": data[2:6].decode("ascii", "replace") if len(data) >= 6 else None,
            "version_u16_at_6": struct.unpack_from("<H", data, 6)[0] if len(data) >= 8 else None,
            "u32_at_8": struct.unpack_from("<I", data, 8)[0] if len(data) >= 12 else None,
            "first_128_hex": data[:128].hex(),
            "ascii_runs": printable_runs(data),
        }
        result.append(rec)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for r in result:
        print(f"=== {r['name']} size={r['size']} magic={r['magic']} version={r['version_u16_at_6']} u32@8={r['u32_at_8']} ===")
        print("first128:", r["first_128_hex"])
        for s in r["ascii_runs"]:
            print(f"  +0x{s['offset']:04x} {s['text']}")
    print("report:", OUT)

if __name__ == "__main__":
    main()