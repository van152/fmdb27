# 丁15：FM24 竞赛规则解释与引擎语义逆向

独立工作区：D:\tmp\fm24\reports\strongai_rules

主项目 D:\tmp\fm24 仅作为只读证据来源。本轮所有新增脚本、分析副本、伪代码和报告均放在本目录，没有修改主项目文件，也没有运行游戏或编辑器写入存档。

## 现在能做什么

rule_explainer.py 支持官方 basic nation XML、advanced competition XML、generator skeleton spec 和 patch spec。它会生成中文规则解释、原始字段路径、Schema 定义、静态检查、理论赛程计算，以及已恢复的引擎机器码证据。

它已经不只是字段词典：对 required_teams 范围、min-only 候选、use_min_or_max 端点规则、备用球队数、阶段场次范围和 ranking-level 参赛人数检查提供有证据等级的解释。

## 一键回归

在 PowerShell 运行：

& 'D:\tmp\fm24\reports\strongai_rules\regress.ps1'

该脚本会跑自动化测试、重建七份示例报告、扫描 56 国 basic comps + 5 份 advanced XML + 5 份 spec，并重建 required_teams 统计和机器码证据报告。

若需重新从 editor.exe 提取目标函数的 Hex-Rays 伪代码（需要本机 IDA Pro 9.4 / Hex-Rays 授权），运行：

& 'D:\tmp\fm24\reports\strongai_rules\ida_decompile.ps1'

它只加载工作区内的 editor_source.exe 副本，对四个目标函数及三个辅助函数附近做局部分析，不执行全程序自动分析；IDA 用户配置和 Python 包路径也限定在工作区。关闭数据库时不保存 IDB。

## 当前可复现结果

2026-11-15 本轮实测：27/27 测试通过；66/66 个有效样本完成解析，0 个解析异常；输出 5,717 条静态解释事实和 487 个杯赛轮次条目。静态检查 0 个确定性结构错误，71 条待复核提示。详见 reports/CORPUS_AUDIT.md。

56 国样本共 1,224 条 required_teams 记录：606 条 maximum_number_teams 原值为 -1，228 条显式区间，236 条固定人数，154 条缺少边界字段。35 条 use_min_or_max=true。834 条配置形状允许一定人数变化（显式范围或 min-only 候选），其中 79 条配置了正数 backup_teams；755 条没有正数 fallback。这里的“允许变化”是配置形状统计，不代表每条赛事实际发生过跨赛季人数变化。

## 已从 editor.exe 反编译确认的规则

完整报告：reports/ENGINE_RULES.md；完整 Hex-Rays 伪代码：reports/ida_rule_decompilation.json。

- LEAGUE-REQ-BACKUP（sub_1408DDCC0）：当联赛实际规模发生变化且 required-teams 的 fallback 槽位未设置时，编辑器会报错，提示设置 backup number of teams。Schema 把 backup_teams 定义为 Fallback Number Of Teams。运行时 +50 的 16-bit sentinel 与 XML 字段的精确结构偏移映射仍需最终确认。
- STAGE-DUP-INDEX（sub_140981550）：重复 index 不是无条件唯一性检查；引擎还调用既有阶段对象 vtable +640 的谓词，只有谓词返回 false 才报告重复。谓词的具体语义尚未恢复，所以解释器只标 review。
- REQ-STAGE-GAMES-RANGE（sub_140C68830）：引擎独立计算实际最少/最多联赛场次，并检查二者是否落在 expected range；实际最小值大于最大值也会报错。expected range 的 XML 字段映射尚未恢复。
- REQ-TEAMS-RANKING（sub_140934CF0）与 REQ-RANKING-STAGE-RESOLVE（sub_14093B0C0）：每条 ranking-level 配置必须解析到适用的 league stage；引擎根据 stage 计算预期人数、汇总后与 competition 的实际队伍列表数量比较。找不到合适 league stage 也会报错。具体虚函数过滤条件仍有待逆向。

## required_teams 的当前语义

Schema 显示：maximum 大于 minimum 时，人数可落在区间内任意值；只设置 minimum 时必须达到该下限；use_min_or_max=true 时只接受最小或最大端点。

basic XML 中大量 -1 暂按候选“未设置最大值”哨兵处理，不拿它做普通数值比较。该解释与 Schema 的 min-only 说明相符，但 raw -1 到运行时结构的精确映射尚未被机器码完全证明。

required_teams 与 league_comps 不再要求 min/max 逐字段相等，而是检查联赛人数范围是否超出国家级约束。原先大量由“范围不相等”造成的误报已消除；目前仅 7 个跨记录范围关系被保留为 review，不直接判为游戏无效。

## 文件索引

- rule_explainer.py：规则解释器。
- corpus_audit.py：66 个有效样本的批量回归。
- required_teams_audit.py：56 国、1,224 条 required_teams 统计。
- ida_extract_rules.py / ida_decompile.ps1：目标函数 Hex-Rays 反编译入口。
- engine_rules_report.py：机器码证据报告生成器。
- tests/test_rule_explainer.py：27 项自动化测试。
- regress.ps1：一键测试和回归。
- reports/CORPUS_AUDIT.md：逐样本回归结果。
- reports/REQUIRED_TEAMS_AUDIT.md：required_teams / fallback 统计。
- reports/ENGINE_RULES.md：已恢复引擎语义和反编译片段。
- reports/ida_rule_decompilation.json：五个核心函数及辅助函数的完整伪代码。
- reports/ida_va_strings.txt：错误字符串地址与原文。

## 仍未完成

当前还不是完整的游戏规则执行器。下一轮最有价值的是恢复 stage vtable +640、ranking resolver 的 stage 虚函数（+312、+616、+632、+656、+784、+808、+1064），以及 league-stage expected-range 字段的 XML 映射；最后再用官方编辑器加载和赛季模拟验证静态推断。不要把静态解释报告当作游戏运行结果或自动写档的正确性保证。
