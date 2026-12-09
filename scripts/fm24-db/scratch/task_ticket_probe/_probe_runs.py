import re, json
from pathlib import Path
src = Path(r"<fm24-db>/scratch/task_ticket_probe/extracted/english.ltc")
data = src.read_bytes()
# UTF-8 text runs terminated by control bytes
runs = []
i = 0
n = len(data)
start = None
while i < n:
    b = data[i]
    ok = (0x20 <= b < 0x7F) or b >= 0x80
    if ok:
        if start is None: start = i
    else:
        if start is not None and i - start >= 8:
            runs.append((start, data[start:i]))
        start = None
    i += 1
print("runs", len(runs))
kw = re.compile(r"ticket|gate receipt|gate money|attendance|turnout|willingness to pay|priced out", re.I)
hits = [r for r in runs if kw.search(r[1].decode("utf-8", "ignore"))]
print("kw hits", len(hits))
out = []
seen=set()
for off, raw in hits:
    t = raw.decode("utf-8","ignore")
    if t in seen: continue
    seen.add(t)
    out.append({"offset": off, "text": t})
Path(r"<fm24-db>/scratch/task_ticket_probe/ui_runs.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("unique", len(out))
for o in out[:40]:
    print(repr(o["text"][:160]))
