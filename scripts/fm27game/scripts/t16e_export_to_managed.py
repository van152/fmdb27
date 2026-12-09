#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T16e: 量化"外围解析成果"对 game_plugin.dll 逆向的复用率
—— 用 T03 已解析的 IL2CPP 元数据，逐个给 282 个原生导出找托管侧对端。
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import il2cpp_v39  # noqa: E402

META = Path(r"<game-root>/Football Manager 27 v27.0.1/fm_Data/il2cpp_data/Metadata/global-metadata.dat")
OUT = ROOT / "tracks" / "t16_game_plugin_pe" / "out"

meta = il2cpp_v39.MetadataV39(META)
types = meta.types()
print("元数据类型", len(types), "方法", len(meta.methods()), "字段", len(meta.fields()))

type_by_name = defaultdict(list)
for t in types:
    type_by_name[str(t["name"]).lower()].append(t)
type_set = set(type_by_name)
method_set = {m.lower() for m in meta.methods()}

# 每个类型的方法名集合（按类型名索引）
meth_by_type = defaultdict(set)
for t in types:
    for m in meta.type_methods(t):
        meth_by_type[str(t["name"]).lower()].add(str(m["name"]).lower())

FIELD_WORDS = {"tick", "create", "release", "get", "set", "update", "send", "initialise",
               "shutdown", "clear", "seek", "setup", "flush", "begin", "end", "new", "next"}


def pascal(toks):
    return "".join(w[:1].upper() + w[1:] for w in toks if w)


def candidates(name):
    """返回 (类型候选, 方法候选) 列表"""
    n = name
    for suf in ("_pod_signature", "_layout_signature", "_signature"):
        if n.startswith("get_") and n.endswith(suf):
            n = n[4:-len(suf)]
            parts = [p for p in n.split("__") if p]
            last = parts[-1]
            toks = last.split("_")
            cand = [pascal(toks)]
            # get_blittablebool / get_float 这类：去掉常见前缀/后缀再试
            for pre in ("blittable", "unity", "unityengine"):
                if last.startswith(pre) and len(toks) == 1:
                    cand.append(pascal([last[len(pre):]]))
            return cand, []
    parts = [p for p in n.split("__") if p]
    if len(parts) < 2:
        return [pascal(n.split("_"))], []
    body = parts[-1]
    toks = body.split("_")
    out_t, out_m = [], []
    for k in range(1, len(toks)):
        head, tail = toks[:k], toks[k:]
        if head and head[0] == "i":
            tn = "I" + pascal(head[1:]) if len(head) > 1 else "I" + pascal(tail[:1])
        else:
            tn = pascal(head)
        out_t.append(tn)
        out_m.append(pascal(tail))
    return out_t, out_m


exports = json.load((OUT / "game_plugin_exports.json").open(encoding="utf-8"))["exports"]
rows = []
stat = Counter()
by_cat = defaultdict(Counter)
for e in exports:
    tn_list, mn_list = candidates(e["name"])
    hit_t = hit_m = None
    for tn in tn_list:
        if tn.lower() in type_set:
            hit_t = tn
            break
    for mn in mn_list:
        if mn.lower() in method_set:
            hit_m = mn
            break
    both = bool(hit_t) and bool(hit_m) and (hit_m.lower() in meth_by_type.get(hit_t.lower(), set()))
    if both:
        level = "type+method"
    elif hit_t and hit_m:
        level = "type+method(不同类)"
    elif hit_t:
        level = "type"
    elif hit_m:
        level = "method"
    else:
        level = "none"
    stat[level] += 1
    by_cat[e["category"]][level] += 1
    ns = ""
    if hit_t:
        ns = str(type_by_name[hit_t.lower()][0]["namespace"])
    rows.append(dict(name=e["name"], category=e["category"], level=level,
                     managed_type=hit_t, managed_ns=ns, managed_method=hit_m,
                     fields=len(meta.type_fields(type_by_name[hit_t.lower()][0])) if hit_t else 0))

print("\n== 282 导出在托管侧的命中情况 ==")
for k, v in stat.most_common():
    print(f"  {k:<20} {v:>4}  {v/len(exports)*100:.1f}%")

print("\n== 按类别 ==")
for c, cnt in by_cat.items():
    tot = sum(cnt.values())
    ok = cnt["type+method"] + cnt["type+method(不同类)"]
    print(f"  {c:<24} 共{tot:>4}  类型+方法命中 {ok:>4} ({ok/tot*100:.0f}%)  {dict(cnt)}")

print("\n== 未命中的导出（抽样 30）==")
none = [r for r in rows if r["level"] == "none"]
for r in none[:30]:
    print("  ", r["name"])
print("未命中合计", len(none))

print("\n== 命中样例（类型+方法+字段数）==")
for r in [x for x in rows if x["level"] == "type+method"][:20]:
    print(f'  {r["name"][:62]:<62} -> {r["managed_ns"]}.{r["managed_type"]}.{r["managed_method"]}  字段{r["fields"]}')

(OUT / "export_to_managed_map.json").write_text(
    json.dumps(dict(summary=dict(stat), by_category={k: dict(v) for k, v in by_cat.items()}, rows=rows),
               ensure_ascii=False, indent=2), encoding="utf-8")
