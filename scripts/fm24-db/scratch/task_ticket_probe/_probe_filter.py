import json, re
from pathlib import Path
hits = json.loads(Path(r"<fm24-db>/scratch/task_ticket_probe/ui_runs.json").read_text(encoding="utf-8"))
pats = {
 "set_price": re.compile(r"set (?:the |your )?ticket price|raise.{0,20}ticket price|lower.{0,20}ticket price|ticket price.{0,30}(?:increase|decrease|reduc|rais)|change.{0,20}ticket price|charge", re.I),
 "willing": re.compile(r"willingness to pay|willing to pay|afford|priced out|too expensive|pay (?:more|less)|maximum price|price.{0,25}supporters|supporters.{0,25}price|fans.{0,25}(?:price|pay)", re.I),
 "limit": re.compile(r"limit|maximum|cap |capped|can't be (?:more|less)|unable to (?:charge|set)", re.I),
 "importance": re.compile(r"importance|attractiveness|reputation|expected attendance|pre.?match attendance", re.I),
}
for name, p in pats.items():
    sel = [h for h in hits if p.search(h["text"])]
    print(f"===== {name} ({len(sel)}) =====")
    for h in sel[:28]:
        t = h["text"]
        print(" *", t[:300].replace("\n"," "))
    print()
