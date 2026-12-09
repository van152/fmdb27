import re
from collections import Counter
from pathlib import Path

p = Path(r"<fm27game>/tracks/t13_ltf_ltc_engine/example_zip_extracted/example#2.ltf")
esc = Counter()
pat = re.compile(rb"\\(.)")
with p.open("rb") as f:
    for raw in f:
        for m in pat.finditer(raw):
            esc[m.group(1)] += 1
print("escape sequences:", esc.most_common(20))