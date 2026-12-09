import json, re
from pathlib import Path
hits = json.loads(Path(r"<fm24-db>/scratch/task_ticket_probe/ui_runs.json").read_text(encoding="utf-8"))
pats = {
 "expected_att": re.compile(r"expected attendance|attendance (?:for|at|of) the|expect.{0,25}attendance|crowd of", re.I),
 "season_ticket_cup": re.compile(r"season ticket.{0,40}(?:cup|competition|match)|(?:cup|competition).{0,30}season ticket", re.I),
 "sellout": re.compile(r"sell ?out|sold out|full house|capacity", re.I),
 "price_up": re.compile(r"(?:raise|increase|lower|decrease|reduc|chang)\w*\s+(?:the\s+)?(?:ticket|matchday|gate)?\s*pric", re.I),
}
for name,p in pats.items():
    sel=[h["text"] for h in hits if p.search(h["text"])]
    print(f"===== {name} ({len(sel)}) =====")
    for t in sel[:20]:
        print(" *", t[:280].replace("\n"," "))
    print()
