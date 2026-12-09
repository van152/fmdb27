import json
from pathlib import Path

ROOT = Path(r"<work-root>/fm24/reports/editor_fmf/tmp_compare")


def load(stem):
    return json.loads((ROOT / f"{stem}.json").read_text(encoding="utf-8"))


def scalar(node):
    t = node.get("wire_type")
    if t in ("0x0a", "0x0b"):
        return None
    if t in ("0x04", "0x0d", "0x20"):
        return node.get("raw_hex")
    return node.get("value")


def lcs_map(a, b):
    # return list of (i,j) matched index pairs, preserving order
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if a[i] == b[j]:
                dp[i][j] = 1 + dp[i + 1][j + 1]
            else:
                dp[i][j] = max(dp[i + 1][j], dp[i][j + 1])
    pairs = []
    i = j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            pairs.append((i, j))
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


changes = []


def walk_value(a, b, path):
    ta, tb = a.get("wire_type"), b.get("wire_type")
    if ta != tb:
        changes.append(("type", path, ta, tb, scalar(a), scalar(b)))
        return
    if ta == "0x0a":
        fa, fb = a.get("fields", []), b.get("fields", [])
        codes_a = [f.get("field_code_raw") for f in fa]
        codes_b = [f.get("field_code_raw") for f in fb]
        pairs = lcs_map(codes_a, codes_b)
        matched_a = {i for i, _ in pairs}
        matched_b = {j for _, j in pairs}
        for i, f in enumerate(fa):
            if i not in matched_a:
                changes.append(("field_removed", path, f.get("field_code_raw"), None, None, None))
        for j, f in enumerate(fb):
            if j not in matched_b:
                changes.append(("field_added", path, None, f.get("field_code_raw"), None, None))
        for i, j in pairs:
            walk_value(fa[i]["value"], fb[j]["value"], f"{path}/{codes_a[i]}")
    elif ta == "0x0b":
        ia, ib = a.get("items", []), b.get("items", [])
        if len(ia) != len(ib):
            changes.append(("list_len", path, len(ia), len(ib), None, None))
        for i in range(min(len(ia), len(ib))):
            walk_value(ia[i], ib[i], f"{path}[{i}]")
    else:
        va, vb = scalar(a), scalar(b)
        if va != vb:
            changes.append(("value", path, ta, tb, va, vb))


base = load("世界0.3.6")
fixed = load("世界0.3.6fixed")
gen = load("世界0.3.6-修复")

for label, other in (("editor-saved fixed", fixed), ("script-generated", gen)):
    changes.clear()
    walk_value({"wire_type": "0x0a", "fields": base["root_properties_before_files"]},
               {"wire_type": "0x0a", "fields": other["root_properties_before_files"]},
               "/before")
    for i, (a, b) in enumerate(zip(base["file_records"], other["file_records"])):
        walk_value(a, b, f"/files[{i}]")
    walk_value({"wire_type": "0x0a", "fields": base["root_properties_after_files"]},
               {"wire_type": "0x0a", "fields": other["root_properties_after_files"]},
               "/after")
    for i, (a, b) in enumerate(zip(base["db_changes_table"]["records"], other["db_changes_table"]["records"])):
        walk_value({"wire_type": "0x0a", "fields": a["fields"]},
                   {"wire_type": "0x0a", "fields": b["fields"]}, f"/db[{i}]")
    print("=" * 25, "base ->", label)
    print("total changes:", len(changes))
    for c in changes[:60]:
        print("  ", c)
    print()
