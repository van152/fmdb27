import json
from pathlib import Path

ROOT = Path(r"<work-root>/fm24/reports/editor_fmf/tmp_compare")
b = json.loads((ROOT / "世界0.3.6.json").read_text(encoding="utf-8"))
f = json.loads((ROOT / "世界0.3.6fixed.json").read_text(encoding="utf-8"))


def sig(v, depth=0):
    t = v.get("wire_type")
    if t == "0x0a":
        return "{" + ", ".join(
            f"{x['field_code_raw']}={sig(x['value'], depth + 1)}"
            for x in v.get("fields", [])) + "}"
    if t == "0x0b":
        return "[" + ", ".join(sig(x, depth + 1) for x in v.get("items", [])) + "]"
    if t == "0x1a":
        return repr(v.get("value"))
    if t == "0x20":
        return "date"
    return f"{t}:{v.get('value')}"


for idx in (12, 13):
    for label, d in (("base", b), ("fixed", f)):
        rec = d["file_records"][idx]
        print("=" * 10, label, "file", idx, "fields", len(rec["fields"]))
        for i, x in enumerate(rec["fields"]):
            s = sig(x["value"])
            print(f"  [{i}] {x['field_code_raw']} {s[:260]}")
