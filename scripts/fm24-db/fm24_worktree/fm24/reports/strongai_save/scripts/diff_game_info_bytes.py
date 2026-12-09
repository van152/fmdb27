from __future__ import annotations
import json
import sys
from pathlib import Path
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=Path(__file__).resolve().parents[1]
paths={"dalian":ROOT/"reports/save_decode/extracted_dalian/1 1-大连人/game_info.dat"}
for i in range(1,4):
    paths[f"career_{i}"]=ROOT/f"reports/save_decode/compare_members/save{i}/1 1- 失\u200b业中/game_info.dat"
base=paths["dalian"].read_bytes()
out={}
for name,p in paths.items():
    data=p.read_bytes()
    diffs=[i for i,(a,b) in enumerate(zip(base,data)) if a!=b]
    ranges=[]
    for off in diffs:
        if not ranges or off>ranges[-1][1]+1: ranges.append([off,off])
        else: ranges[-1][1]=off
    out[name]={"size":len(data),"diff_byte_count_vs_dalian":len(diffs),"diff_ranges":[{"start":a,"end":b,"base_hex":base[a:b+1].hex(),"other_hex":data[a:b+1].hex()} for a,b in ranges]}
print(json.dumps(out,indent=2))
(ROOT/"reports/game_info_byte_diffs.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")