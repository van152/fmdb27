#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Enrich core training vtable methods with O4 caller/callee and string evidence."""
from __future__ import annotations
import argparse, json, re, sqlite3, sys
from pathlib import Path
import fm27_config as cfg

FIRST = cfg.SCRATCH_DIR / "w9_marathon" / "m4_training_vtable_deep_re" / "out" / "training_vtables.json"
ATLAS = cfg.SCRATCH_DIR / "w8_deep_overnight" / "o4_plugin_v2701_rva_atlas" / "out" / "v2701_plugin_atlas.sqlite"
CORE = re.compile(r"TRAINING_MANAGER|TRAINING_CAMP_MANAGER|PITCH_CONDITION_MANAGER|PLAYER_TRAINING|TRAINING_(?:FOCUS|INTENSITY|LOAD|CONDITION)|INDIVIDUAL_TRAINING|PLAYER_(?:OVERALL_FITNESS|MATCH_FITNESS|SCHEDULE|ABILITY_CHANGE|PROGRESSION|DEVELOPMENT|HAPPINESS|CONDITION|FITNESS|SHARPNESS|ATTRIBUTE)", re.I)
TERMS = re.compile(r"week|daily|day|train|condition|fatigue|sharp|happi|morale|attribute|develop|progress|fitness|recovery|rest|intensity|workload|session|schedule|injur|growth", re.I)
ANCHORS = (0x016E7800, 0x01702100)


def rv(s: str | None) -> int | None:
    return int(s, 16) if s else None


def run(outdir: Path) -> dict:
    first = json.loads(FIRST.read_text(encoding="utf-8"))
    con = sqlite3.connect(ATLAS.resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        fn_rows = {r["begin_rva"]: dict(r) for r in con.execute("SELECT begin_rva,end_rva,unwind_rva,size FROM functions")}
        # Preserve all query evidence, with explicit direction and graph endpoint RVAs.
        selected_tables = [t for t in first["classes"] if CORE.search(t["type"])]
        methods = {}
        for t in selected_tables:
            for slot in t["virtual_functions"]:
                start = rv(slot["entry_rva"])
                if start not in methods:
                    methods[start] = {"entry_rva": slot["entry_rva"], "entry_va": slot["entry_va"],
                        "disassembly": slot["disassembly"], "owners": []}
                methods[start]["owners"].append({"class": t["type"], "vftable_rva": t["vftable_rva"], "slot": slot["slot"]})
        for start, m in methods.items():
            caller_rows = con.execute("SELECT insn_rva,fn_rva,kind FROM calls WHERE target_fn=? ORDER BY fn_rva,insn_rva", (start,)).fetchall()
            callee_rows = con.execute("SELECT insn_rva,target_rva,target_fn,kind FROM calls WHERE fn_rva=? ORDER BY insn_rva", (start,)).fetchall()
            refs = con.execute("SELECT insn_rva,target_rva,target_text,kind FROM refs WHERE fn_rva=? ORDER BY insn_rva", (start,)).fetchall()
            m["atlas_graph"] = {
                "callers": [{"caller_fn_rva": f"0x{x['fn_rva']:X}", "call_insn_rva": f"0x{x['insn_rva']:X}", "kind": x["kind"]} for x in caller_rows],
                "callees": [{"call_insn_rva": f"0x{x['insn_rva']:X}", "target_rva": f"0x{x['target_rva']:X}",
                    "target_function_rva": f"0x{x['target_fn']:X}" if x["target_fn"] is not None else None, "kind": x["kind"]} for x in callee_rows],
                "string_references": [{"insn_rva": f"0x{x['insn_rva']:X}", "target_rva": f"0x{x['target_rva']:X}", "text": x["target_text"]} for x in refs if x["target_text"]],
                "unlabeled_rip_references": [{"insn_rva": f"0x{x['insn_rva']:X}", "target_rva": f"0x{x['target_rva']:X}"} for x in refs if not x["target_text"]],
            }
            m["atlas_graph"]["counts"] = {"callers": len(caller_rows), "callees": len(callee_rows), "rip_references": len(refs),
                "labeled_string_references": len(m["atlas_graph"]["string_references"])}
            # Rank clues, not semantic conclusions: literal text and operands only.
            ins = m["disassembly"]["instructions"]
            lit = [x["text"] for x in m["atlas_graph"]["string_references"] if x.get("text")]
            candidate_text = " ".join(lit + [i["op_str"] for i in ins])
            m["keyword_clues"] = sorted(set(TERMS.findall(candidate_text)), key=str.lower)
            m["direct_call_sites"] = [i for i in ins if i["mnemonic"] == "call"]
        anchor_evidence = []
        for address in ANCHORS:
            fr = fn_rows.get(address)
            if not fr:
                # O4 anchors can sit inside an unwind range; map to containing interval.
                fr = next((x for x in fn_rows.values() if x["begin_rva"] <= address < x["end_rva"]), None)
            if fr:
                start = fr["begin_rva"]
                callers = con.execute("SELECT insn_rva,fn_rva FROM calls WHERE target_fn=? ORDER BY fn_rva,insn_rva", (start,)).fetchall()
                callees = con.execute("SELECT insn_rva,target_rva,target_fn FROM calls WHERE fn_rva=? ORDER BY insn_rva", (start,)).fetchall()
                refs = con.execute("SELECT insn_rva,target_rva,target_text FROM refs WHERE fn_rva=? ORDER BY insn_rva", (start,)).fetchall()
                anchor_evidence.append({"anchor_rva": f"0x{address:X}", "mapped_function_rva": f"0x{start:X}",
                    "end_rva": f"0x{fr['end_rva']:X}", "callers": [{"fn_rva":f"0x{x['fn_rva']:X}","insn_rva":f"0x{x['insn_rva']:X}"} for x in callers],
                    "callees": [{"insn_rva":f"0x{x['insn_rva']:X}","target_rva":f"0x{x['target_rva']:X}","target_fn_rva":f"0x{x['target_fn']:X}" if x['target_fn'] is not None else None} for x in callees],
                    "string_references": [{"insn_rva":f"0x{x['insn_rva']:X}","target_rva":f"0x{x['target_rva']:X}","text":x['target_text']} for x in refs if x['target_text']]})
            else:
                anchor_evidence.append({"anchor_rva": f"0x{address:X}", "status": "not mapped to O4 function interval"})
    finally:
        con.close()
    # Emphasize potentially relevant methods by evidence volume and keyword matches; this is triage only.
    ranked = sorted(methods.values(), key=lambda m: (len(m["keyword_clues"]), m["atlas_graph"]["counts"]["callers"] + m["atlas_graph"]["counts"]["callees"]), reverse=True)
    result = {"format":"m4-training-round2-graph-v1", "binary_sha256":first["sha256"], "atlas":str(ATLAS),
        "method_count":len(methods), "core_vftable_count":len(selected_tables), "core_classes":selected_tables,
        "methods_by_entry_rva":{f"0x{k:X}":v for k,v in sorted(methods.items())}, "anchor_graphs":anchor_evidence,
        "triage_ranked_methods":[{"entry_rva":m["entry_rva"], "owners":m["owners"], "keyword_clues":m["keyword_clues"], "graph_counts":m["atlas_graph"]["counts"]} for m in ranked],
        "interpretation_limits":["Call edges and RIP references are O4 static linear-decode graph evidence; indirect calls, non-RIP refs and misattributed unwind ranges may be absent.",
          "Keyword clues are string/operand triage only, not semantic proof. This pass does not prove weekly/daily cadence, numeric condition/fatigue/sharpness/happiness formulas, or attribute-write side effects.",
          "Direct-call targets can be null when O4 could not resolve a call to an exact function start."]}
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir/"training_round2_graph.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    # concise markdown per each unique method including xrefs, disassembly, and call graph.
    lines=["# M4 第2轮：核心训练虚函数反汇编与 O4 图谱", "",f"- 核心虚表：{len(selected_tables)}；类：{len({t['type'] for t in selected_tables})}",f"- 唯一虚函数：{len(methods)}",f"- DLL SHA-256：`{first['sha256']}`", "", "## 重点锚点", ""]
    for a in anchor_evidence:
        lines.append(f"- `{a['anchor_rva']}` → `{a.get('mapped_function_rva', a.get('status'))}`；callers={len(a.get('callers',[]))} callees={len(a.get('callees',[]))} strings={len(a.get('string_references',[]))}")
    lines += ["", "## 方法清单与图谱", ""]
    for m in ranked:
        g=m['atlas_graph']; lines.append(f"### {m['entry_rva']} — {', '.join(o['class'] for o in m['owners'])}")
        lines.append(f"Callers {g['counts']['callers']}；callees {g['counts']['callees']}；RIP refs {g['counts']['rip_references']}；字面字符串 {g['counts']['labeled_string_references']}；线索：{', '.join(m['keyword_clues']) or '无'}。")
        lines.append("```asm")
        lines.extend(f"{i['rva']}: {i['mnemonic']} {i['op_str']}" for i in m['disassembly']['instructions'])
        lines.append("```")
        if g['callers']: lines.append("Callers: " + ", ".join(sorted({x['caller_fn_rva'] for x in g['callers']})))
        if g['callees']: lines.append("Callees: " + ", ".join(x['target_function_rva'] or x['target_rva'] for x in g['callees']))
        if g['string_references']: lines.append("Strings: " + " | ".join(x['text'] for x in g['string_references']))
        lines.append("")
    lines += ["## 结论边界", "", "当前结果提供候选函数的指令和静态图谱证据，不能仅据此认定周/日结算入口或具体数值公式；这些语义仍需沿调用图追踪并确认字段读写和时间驱动调用点。"]
    (outdir/"ROUND2_REPORT.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    (outdir/"ROUND2_DONE.md").write_text(f"DONE: core vtables={len(selected_tables)}, unique methods={len(methods)}; see training_round2_graph.json and ROUND2_REPORT.md\n",encoding="utf-8")
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--selftest',action='store_true'); ap.add_argument('--outdir',type=Path,default=FIRST.parent); a=ap.parse_args()
    try:
        if a.selftest:
            if not FIRST.exists() or not ATLAS.exists(): print('FAIL: inputs missing',file=sys.stderr); return 1
            print('PASS: round-1 JSON and O4 atlas present'); return 0
        r=run(a.outdir); print(json.dumps({'core_vftables':r['core_vftable_count'],'methods':r['method_count'],'output':str(a.outdir/'training_round2_graph.json')})); return 0
    except Exception as e: print(f'fatal: {e}',file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
