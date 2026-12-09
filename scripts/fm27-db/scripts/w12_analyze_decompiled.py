from __future__ import annotations
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / 'scratch/w12_full_field_semantics/w1_club_stadium/out/ida/decompiled'
OUT = ROOT / 'scratch/w12_full_field_semantics/w1_club_stadium/out/ida/analysis_index.json'

def main() -> int:
    records = []
    for path in sorted(SRC.glob('*.c')):
        text = path.read_text(encoding='utf-8', errors='replace')
        records.append({
            'file': path.name,
            'bytes': len(text),
            'calls': sorted(set(re.findall(r'\b(sub_14[0-9A-Fa-f]{7})\s*\(', text))),
            'strings': sorted(set(re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', text))),
            'fourcc_constants': sorted(set(re.findall(r'0x[0-9A-Fa-f]{8}', text))),
        })
    OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{len(records)} pseudocode files indexed: {OUT}')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
