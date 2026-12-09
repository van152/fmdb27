import json, re
from pathlib import Path
hits = json.loads(Path(r"<fm24-db>/scratch/task_ticket_probe/ui_runs.json").read_text(encoding="utf-8"))
texts = [h["text"] for h in hits]
print("===== ticket price change news family =====")
for t in texts:
    if re.search(r"ticket price", t, re.I):
        print(" *", t[:400].replace("\n"," "))
print()
print("===== gate receipt =====")
for t in texts:
    if re.search(r"gate receipt|gate money", t, re.I):
        print(" *", t[:400].replace("\n"," "))
