import re
from pathlib import Path
p = Path(r"<fm24-db>/scratch/task_ticket_probe/extracted/english.ltc")
data = p.read_bytes()
print("size", len(data))
print("head", data[:64].hex())
# count utf-16le hits
for enc in ("utf-16-le", "utf-8"):
    try:
        t = data.decode(enc, errors="ignore")
    except Exception as e:
        print(enc, "fail", e); continue
    n = t.lower().count("ticket")
    print(enc, "len", len(t), "ticket occurrences", n)
