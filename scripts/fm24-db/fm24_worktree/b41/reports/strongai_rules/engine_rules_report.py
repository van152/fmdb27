#!/usr/bin/env python3
"""Build a reviewable machine-code evidence report from saved Hex-Rays output."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import rule_explainer as ex

EDGE = Path(__file__).resolve().parent
DECOMP = EDGE / "reports" / "ida_rule_decompilation.json"
EXE = EDGE / "editor_source.exe"
OUT = EDGE / "reports" / "ENGINE_RULES.md"
TARGETS = [
    ("LEAGUE-REQ-BACKUP", "league_required_backup", ["For divisions which change size", "0xFFFF"]),
    ("STAGE-DUP-INDEX", "stage_duplicate_index", ["stage already found at index", "+ 640LL"]),
    ("REQ-STAGE-GAMES-RANGE", "league_stage_games_range",
     ["Actual max games from stage", "Actual min games from stage", "invalid number of league games"]),
    ("REQ-TEAMS-RANKING", "teams_from_rankings", ["Number of teams in competition", "v119"]),
    ("REQ-RANKING-STAGE-RESOLVE", "ranking_level_count_resolver",
     ["no league stage found for league ranking level info", "+ 312LL"]),
]

def snippets(text: str, needles: list[str], before: int = 7, after: int = 10) -> list[str]:
    lines = text.splitlines()
    ranges = []
    for needle in needles:
        for i, line in enumerate(lines):
            if needle.lower() in line.lower():
                lo, hi = max(0, i-before), min(len(lines), i+after+1)
                if any(not (hi <= a or lo >= b) for a,b in ranges):
                    continue
                ranges.append((lo,hi))
    return ["\n".join(f"{i+1:04d}: {lines[i]}" for i in range(lo,hi))
            for lo,hi in sorted(ranges)]

def main() -> int:
    data=json.loads(DECOMP.read_text(encoding="utf-8"))
    out=[
        "# FM24 竞赛规则引擎：Hex-Rays 证据报告","",
        f"- 输入镜像：{EXE}",
        f"- SHA256：{hashlib.sha256(EXE.read_bytes()).hexdigest() if EXE.exists() else 'unavailable'}",
        f"- IDA：{data.get('ida_version')}",
        f"- 分析方式：{data.get('analysis_scope')}",
        "- IDB 持久化：否；所有 IDA 分析只在内存进行，主项目数据库未写入。",
        "- 说明：以下是反编译控制流证据；虚函数语义未恢复处明确保留为未知。",
        "",
        "## 结论矩阵","",
        "| 规则 | 函数 | 证据结论 | 尚未解决 |",
        "| --- | --- | --- | --- |",
        "| LEAGUE-REQ-BACKUP | sub_1408DDCC0 | 规模变化时缺 fallback 会报错 | 运行时结构 +50 槽位与 XML backup_teams 的精确字段映射 |",
        "| STAGE-DUP-INDEX | sub_140981550 | 重复索引错误受既有阶段虚函数谓词控制 | vtable +640 的确切语义 |",
        "| REQ-STAGE-GAMES-RANGE | sub_140C68830 | 实际最小/最大联赛场次必须落入 expected range | expected range 的 XML 字段映射 |",
        "| REQ-TEAMS-RANKING | sub_140934CF0 | 对 ranking rows 解析出的队数求和并与实际队伍列表比较 | 每个 ranking row 的完整运行时解析规则 |",
        "| REQ-RANKING-STAGE-RESOLVE | sub_14093B0C0 | 每条 ranking level 必须解析到适用 league stage | 各虚函数过滤条件与分组/跨阶段细节 |",
        "",
        "## 逐条反编译证据","",
    ]
    fence=chr(96)*3
    for rid,key,needles in TARGETS:
        rule=next(x for x in ex.ENGINE_RULE_EVIDENCE if x["id"]==rid)
        fn=data["functions"].get(key,{})
        out += [
            f"### {rid}","",
            f"- 函数：{rule['function']}，范围 {rule['function_range']}",
            f"- 源文件/符号：{rule.get('source_file', 'unknown')} / {rule.get('source_function', 'unknown')}",
            f"- 代码引用：{rule['reference_va']}",
            f"- 错误字符串：{', '.join(rule.get('message_vas', [rule.get('message_va')]))} — {rule.get('message')}",
            f"- 结论：{rule['finding']}",
            f"- 证据等级：{rule['confidence']}",
            f"- 反编译函数长度：{len(fn.get('pseudocode') or '')} 字符",
            "",
        ]
        found=snippets(fn.get("pseudocode") or "",needles)
        if found:
            for item in found:
                out += [fence+"cpp",item,fence,""]
        else:
            out += ["未在当前 Hex-Rays 输出中找到预设锚点；请检查 JSON 中的完整函数伪代码。",""]
    out += [
        "## 重要语义修正","",
        "1. required_teams 的人数范围不应与 league_comps 做简单逐字段相等比较。Schema 明确区分范围、固定人数和 use_min_or_max 的端点约束；当前解释器改为检查实际范围是否超出允许范围。",
        "2. maximum_number_teams=-1 在 56 国样本中出现 606 次。它按候选 min-only sentinel 保留，不作普通负数上限；Schema 的 min-only 说明可用于解释候选语义，但 raw -1 到运行时字段的精确映射仍未证明。",
        "3. backup_teams 不是所有可变区间都必须静态填写；机器码检查针对的是联赛规模实际发生变化、且运行时 fallback 槽位未设置的条件。",
        "4. 阶段重复 index 不能直接判错。代码还会调用现有阶段对象的 vtable +640 谓词；该方法尚未反编译，解释器只发 review。",
        "5. ranking_level_info.number_teams 的静态求和不能冒充引擎最终 expected count。引擎会逐条解析 ranking level、查找对应 league stage，再比较实际 competition team-list count。",
        "",
        "## 下一步最有价值的逆向点","",
        "- 恢复 stage vtable +640：确定重复 stage index 的合法互斥条件。",
        "- 恢复 ranking resolver 调用的 stage 虚函数（+312、+616、+632、+656、+784、+808、+1064），把 ranking level 计数从候选静态求和推进到可计算规则。",
        "- 将 sub_140C68830 中对象偏移 +7/+8 对应到具体 Schema/XML 字段。",
        "- 追踪 sub_1408DDCC0 所检查的 +50 16-bit sentinel，验证它是否就是 backup_teams 的运行时槽位。",
        "",
        "完整伪代码：reports/ida_rule_decompilation.json。数据统计：reports/REQUIRED_TEAMS_AUDIT.md。",
    ]
    OUT.write_text("\n".join(out)+"\n",encoding="utf-8")
    print("WROTE",OUT,OUT.stat().st_size)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
