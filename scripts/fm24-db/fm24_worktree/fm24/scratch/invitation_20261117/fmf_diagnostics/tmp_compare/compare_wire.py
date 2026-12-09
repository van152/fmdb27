import json
from pathlib import Path

ROOT = Path(r"<work-root>/fm24/reports/editor_fmf/tmp_compare")


def load(stem):
    return json.loads((ROOT / f"{stem}.json").read_text(encoding="utf-8"))


def scalar_value(node):
    t = node.get("wire_type")
    if t in ("0x0a", "0x0b"):
        return None
    if t == "0x20":
        return node.get("raw_hex")
    if t == "0x04" or t == "0x0d":
        return node.get("raw_hex")
    return node.get("value")


class Diff:
    def __init__(self):
        self.kinds = {}
        self.examples = []

    def add(self, kind, node_type, path, extra=""):
        self.kinds[kind] = self.kinds.get(kind, 0) + 1
        if len(self.examples) < 25:
            self.examples.append(f"{kind}: {node_type} at {path} {extra}")

    def cmp_field(self, a, b, path):
        ac, bc = a.get("field_code_raw"), b.get("field_code_raw")
        if ac != bc:
            self.add("field_code_changed", f"{ac}->{bc}", path)
        self.cmp_value(a["value"], b["value"], f"{path}/{ac}")

    def cmp_value(self, a, b, path):
        ta, tb = a.get("wire_type"), b.get("wire_type")
        if ta != tb:
            self.add("wire_type_changed", f"{ta}->{tb}", path,
                     f"({scalar_value(a)!r} vs {scalar_value(b)!r})")
        if ta == "0x0a" and tb == "0x0a":
            fa, fb = a.get("fields", []), b.get("fields", [])
            if len(fa) != len(fb):
                self.add("record_field_count_changed", f"{len(fa)}->{len(fb)}", path)
            for i in range(min(len(fa), len(fb))):
                self.cmp_field(fa[i], fb[i], f"{path}[{i}]")
            for f in fa[len(fb):]:
                self.add("field_removed", f.get("field_code_raw"), path)
            for f in fb[len(fa):]:
                self.add("field_added", f.get("field_code_raw"), path)
        elif ta == "0x0b" and tb == "0x0b":
            ia, ib = a.get("items", []), b.get("items", [])
            if len(ia) != len(ib):
                self.add("list_length_changed", f"{len(ia)}->{len(ib)}", path)
            for i in range(min(len(ia), len(ib))):
                self.cmp_value(ia[i], ib[i], f"{path}[{i}]")
        elif ta == tb:
            va, vb = scalar_value(a), scalar_value(b)
            if va != vb:
                self.add("scalar_value_changed", ta, path, f"({va!r}->{vb!r})")


def compare(a, b):
    d = Diff()
    # header and root prefix count are semantic
    if a["header"] != b["header"]:
        d.add("header_changed", "header", "/", f"{a['header']} -> {b['header']}")
    pa = a["root_properties_before_files"]
    pb = b["root_properties_before_files"]
    if [p["field_code_raw"] for p in pa] != [p["field_code_raw"] for p in pb]:
        d.add("root_before_codes_changed", "before",
              "/", f"{[p['field_code_raw'] for p in pa]} -> {[p['field_code_raw'] for p in pb]}")
    for i in range(min(len(pa), len(pb))):
        d.cmp_field(pa[i], pb[i], f"/before[{i}]")
    fa = a["file_records"]
    fb = b["file_records"]
    if len(fa) != len(fb):
        d.add("file_record_count_changed", "files", "/", f"{len(fa)}->{len(fb)}")
    for i in range(min(len(fa), len(fb))):
        d.cmp_value(fa[i], fb[i], f"/files[{i}]")
    qa = a["root_properties_after_files"]
    qb = b["root_properties_after_files"]
    if [p["field_code_raw"] for p in qa] != [p["field_code_raw"] for p in qb]:
        d.add("root_after_codes_changed", "after",
              "/", f"{[p['field_code_raw'] for p in qa]} -> {[p['field_code_raw'] for p in qb]}")
    for i in range(min(len(qa), len(qb))):
        d.cmp_field(qa[i], qb[i], f"/after[{i}]")
    ra = a["db_changes_table"]["records"]
    rb = b["db_changes_table"]["records"]
    if len(ra) != len(rb):
        d.add("row_count_changed", "db_changes", "/", f"{len(ra)}->{len(rb)}")
    for i in range(min(len(ra), len(rb))):
        fa2, fb2 = ra[i].get("fields", []), rb[i].get("fields", [])
        if [f.get("field_code_raw") for f in fa2] != [f.get("field_code_raw") for f in fb2]:
            d.add("row_field_codes_changed", "row", f"/db[{i}]",
                  f"{[f.get('field_code_raw') for f in fa2]} -> {[f.get('field_code_raw') for f in fb2]}")
        for j in range(min(len(fa2), len(fb2))):
            d.cmp_field(fa2[j], fb2[j], f"/db[{i}][{j}]")
    return d


base = load("世界0.3.6")
fixed = load("世界0.3.6fixed")
gen = load("世界0.3.6-修复")

for label, left, right in [
    ("base vs editor-saved fixed", base, fixed),
    ("base vs script-generated", base, gen),
]:
    d = compare(left, right)
    print("=" * 30, label)
    print("payload:", left["source"]["payload_size"], "->", right["source"]["payload_size"])
    print("type counts:", left["statistics"]["wire_type_counts"], "->",
          right["statistics"]["wire_type_counts"])
    print("diff counts:", dict(sorted(d.kinds.items(), key=lambda kv: -kv[1])))
    for e in d.examples:
        print(" ", e)
    print()
