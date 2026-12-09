#!/usr/bin/env python3
"""Batch coverage audit using only read-only FM24 source samples."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from rule_explainer import analyze

MAIN = Path(r"D:\tmp\fm24")
EDGE = Path(__file__).resolve().parent
BASIC = MAIN / "resources_modding" / "comp editor" / "comp editor" / "basic comps"
SPEC = MAIN / "reports" / "editor_gen" / "preset_specs"
OUT = EDGE / "reports"

def main() -> int:
    sources = (
        [("basic", p) for p in sorted(BASIC.glob("*.xml"))
         if p.name.lower() != "config.xml"]
        + [("advanced_xml", p) for p in sorted((SPEC / "output").glob("*.xml"))]
        + [("generator_spec", p) for p in sorted(SPEC.glob("*.spec.json"))]
    )
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind, path in sources:
        try:
            a = analyze(path)
            row = {
                "name": path.name, "family": kind,
                "source": str(path.resolve()), "sha256": a["sha256"],
                "classification": a["classification"],
                "facts": a["stats"]["facts"],
                "issues": a["stats"]["issue_counts"],
                "issue_codes": dict(Counter(x["code"] for x in a["issues"])),
                "first_issues": a["issues"][:8],
                "cup_rounds": a["stats"].get("cup_rounds", 0),
                "stages": a["stats"].get("stages", 0),
                "league_comps": a["stats"].get("league_comps", 0),
                "cup_comps": a["stats"].get("cup_comps", 0),
                "required_teams": a["stats"].get("required_teams", 0),
            }
        except Exception as e:
            row = {
                "name": path.name, "source": str(path.resolve()),
                "family": kind, "exception": f"{type(e).__name__}: {e}"
            }
        rows.append(row)
        print(f"{kind} {path.name}: {row.get('issues', {}) if 'exception' not in row else row['exception']}")
    counts = Counter(row["family"] for row in rows)
    issues = Counter()
    issue_codes = Counter()
    for row in rows:
        issues.update(row.get("issues", {}))
        issue_codes.update(row.get("issue_codes", {}))
    data = {
        "title": "FM24 rules static explainer corpus audit",
        "scope": "official basic comps + preset advanced XML + .spec.json",
        "no_original_writes": True,
        "excluded_non_competition": ["basic comps/config.xml"],
        "sources": len(rows),
        "families": dict(counts),
        "exceptions": sum("exception" in x for x in rows),
        "issue_totals": dict(issues),
        "issue_code_totals": dict(issue_codes.most_common()),
        "total_facts": sum(x.get("facts", 0) for x in rows),
        "total_cup_rounds": sum(x.get("cup_rounds", 0) for x in rows),
        "rows": rows,
    }
    (OUT / "corpus_audit.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = [
        "# 竞赛规则解释器：全样本回归",
        "",
        "来源：官方 basic comps XML + 已生成的 advanced XML + generator .spec.json。",
        "仅只读分析源文件，输出保存在 strongai_rules/reports。",
        "分析结果是静态解释，不等于官方编辑器验证。",
        "",
        f"样本 {len(rows)} 个，异常解析 {data['exceptions']} 个；",
        f"累计 {data['total_facts']} 个事实，"
        f"{data['total_cup_rounds']} 个杯赛轮次条目。",
        f"问题级别计数：{dict(issues)}。",
        "",
        "## 各家族",
        "",
        "| 家族 | 份数 |",
        "| --- | ---: |",
    ]
    md.extend(f"| {k} | {v} |" for k, v in sorted(counts.items()))
    md += ["", "## 需要审查的诊断", ""]
    if issue_codes:
        md.extend(f"- {k}: {v} 次" for k, v in issue_codes.most_common())
    else:
        md.append("暂无")
    md += ["", "## 逐样本", "",
           "| 来源 | 事实 | 错误 | 复核 | 杯赛轮次 |",
           "| --- | ---: | ---: | ---: | ---: |"]
    for row in rows:
        if "exception" in row:
            md.append(f"| {row['family']}/{row['name']} | 解析异常 | - | - | - |")
            continue
        md.append(f"| {row['family']}/{row['name']} | {row['facts']} | "
                  f"{row['issues'].get('error', 0)} | {row['issues'].get('review', 0)} | "
                  f"{row['cup_rounds']} |")
    md.extend(["", "## 解释器边界", "",
               "- 负数上限（尤其 -1）视为未知哨兵，不当成普通大小比较。",
               "- review 是静态疑点，并非游戏文件无效的证明。",
               "- 通用比赛动态行为、跨赛季状态以及 DBC 写入执行器未复现。",
               "- spec 的 passthrough 行为独立警告，不推断原规则被删除。"])
    (OUT / "CORPUS_AUDIT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps({k: data[k] for k in (
        "sources", "families", "exceptions", "issue_totals", "total_facts",
        "total_cup_rounds")}, ensure_ascii=False))
    return 1 if data["exceptions"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
