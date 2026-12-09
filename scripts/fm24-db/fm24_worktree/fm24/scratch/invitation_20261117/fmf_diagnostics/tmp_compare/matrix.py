import json
from collections import Counter
from pathlib import Path

ROOT = Path(r"<work-root>/fm24/reports/editor_fmf/tmp_compare")


def load(stem):
    return json.loads((ROOT / f"{stem}.json").read_text(encoding="utf-8"))


type_matrix = Counter()
code_changes = Counter()
removed_codes = Counter()
added_codes = Counter()
removed_by_section = Counter()
list_changes = []


def walk(a, b, section, path=""):
    ta, tb = a.get("wire_type"), b.get("wire_type")
    if ta != tb:
        type_matrix[(ta, tb)] += 1
    if ta == "0x0a" and tb == "0x0a":
        fa, fb = a.get("fields", []), b.get("fields", [])
        for i in range(min(len(fa), len(fb))):
            ac, bc = fa[i].get("field_code_raw"), fb[i].get("field_code_raw")
            if ac != bc:
                code_changes[(ac, bc)] += 1
            walk(fa[i]["value"], fb[i]["value"], section, f"{path}/{ac}")
        for f in fa[len(fb):]:
            removed_codes[f.get("field_code_raw")] += 1
            removed_by_section[(section, f.get("field_code_raw"))] += 1
        for f in fb[len(fa):]:
            added_codes[f.get("field_code_raw")] += 1
    elif ta == "0x0b" and tb == "0x0b":
        ia, ib = a.get("items", []), b.get("items", [])
        if len(ia) != len(ib):
            list_changes.append((section, path, len(ia), len(ib)))
        for i in range(min(len(ia), len(ib))):
            walk(ia[i], ib[i], section, f"{path}[{i}]")


base = load("世界0.3.6")
gen = load("世界0.3.6-修复")

walk({"wire_type": "0x0a", "fields": base["root_properties_before_files"]},
     {"wire_type": "0x0a", "fields": gen["root_properties_before_files"]},
     "root_before")
walk({"wire_type": "0x0a", "fields": base["root_properties_after_files"]},
     {"wire_type": "0x0a", "fields": gen["root_properties_after_files"]},
     "root_after")
for i, (a, b) in enumerate(zip(base["file_records"], gen["file_records"])):
    walk(a, b, "files")
for i, (a, b) in enumerate(zip(base["db_changes_table"]["records"], gen["db_changes_table"]["records"])):
    walk({"wire_type": "0x0a", "fields": a["fields"]},
         {"wire_type": "0x0a", "fields": b["fields"]}, "db_changes")

print("TYPE CHANGE MATRIX (base -> generated):")
for (a, b), n in type_matrix.most_common():
    print(f"  {a} -> {b}: {n}")
print()
print("TOP FIELD CODE CHANGES:")
for (a, b), n in code_changes.most_common(25):
    print(f"  {a!r} -> {b!r}: {n}")
print()
print("REMOVED FIELD CODES (top 25):")
for code, n in removed_codes.most_common(25):
    print(f"  {code!r}: {n}")
print()
print("REMOVED BY SECTION (top 20):")
for (sec, code), n in removed_by_section.most_common(20):
    print(f"  {sec}/{code!r}: {n}")
print()
print("LIST LENGTH CHANGES:", len(list_changes))
for row in list_changes[:20]:
    print("  ", row)
