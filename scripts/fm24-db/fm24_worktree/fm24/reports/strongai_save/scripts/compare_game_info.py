from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
CORPUS = json.loads((ROOT / "reports" / "small_member_corpus.json").read_text(encoding="utf-8"))
OUT = ROOT / "reports" / "game_info_diff.json"

def main():
    infos = []
    for s in CORPUS:
        x = s["game_info.dat"]
        infos.append((s["sample"], x))
    lists = {name: [z["text"] for z in x["patch_like_strings"]] for name, x in infos}
    base_name, base = infos[0]
    base_list = lists[base_name]
    comparisons = []
    for name, x in infos[1:]:
        a = bytes.fromhex(base["first_128_hex"]) if "first_128_hex" in base else None
        b = bytes.fromhex(x["first_128_hex"]) if "first_128_hex" in x else None
        comparisons.append({"a": base_name, "b": name,
                            "same_patch_strings": base_list == lists[name],
                            "patch_string_count_a": len(base_list),
                            "patch_string_count_b": len(lists[name]),
                            "only_a": [v for v in base_list if v not in lists[name]][:20],
                            "only_b": [v for v in lists[name] if v not in base_list][:20]})
    result = {"patch_string_lists_identical": len(set(tuple(v) for v in lists.values())) == 1,
              "patch_string_count": len(base_list), "patch_string_lists": lists,
              "pairwise_patch_comparisons": comparisons}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"patch_string_lists_identical": result["patch_string_lists_identical"],
                      "patch_string_count": result["patch_string_count"],
                      "pairwise_patch_comparisons": comparisons}, ensure_ascii=False, indent=2))
    print("report:", OUT)

if __name__ == "__main__":
    main()