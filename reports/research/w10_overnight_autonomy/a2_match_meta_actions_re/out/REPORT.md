# A2 比赛引擎动作判定与属性消费：证据汇总报告

## 摘要

本报告汇总当前工作目录中已产出的 M5 RTTI/虚表提取、O4 指令与引用图查询、20 个候选函数反汇编及属性名称引用审计。源 DLL 和 SQLite 均以只读方式使用。已确认有比赛语义相关的 RTTI 类型、`MATCH_BALL::iterate_one_slice` 名称引用、`SHOT_ZONE_AREA_INFO` / `ADVANCED_SHOT_ZONE_AREA_INFO` / `XG_SHOT_DATA` 类型信息，以及一组属性名称引用位置。

必须限定结论：这些材料没有给出全部动作算法、xG 方程或球员属性 ID/对象偏移的完整映射。本文将“函数名/类型名/字符串引用”和“静态机器码行为”分开陈述；不能由名称或 UI 元数据直接推导实际游戏语义、属性读频率或权重。

## 1. 证据与复现输入

- 游戏 DLL：`game_plugin.dll`，文件大小 398,661,632 字节；O4/M5 元数据所记 SHA-256 为 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`，ImageBase `0x180000000`。
- M5：`scratch/w9_marathon/m5_full_rtti_vtable_atlas/out/v2701_rtti_vtables.sqlite`；其中记录 6,411 个 type descriptor、4,138 张虚表、7,432 个虚槽和 13,596 条构造函数候选。槽目标按 M5 的证据说明与 PE exception directory 中的 BeginAddress 精确对应。
- O4：`scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite`；记录 144,550 个 unwind function 范围及静态 refs/calls/字符串信息。函数范围是 unwind 描述范围，不能一概视作源码函数边界。
- 本任务产物：`a2_match_meta_actions.json`、`top20_disassembly.md`、`player_attribute_read_audit.json`、`player_attribute_read_audit.md`。
- 自检：`py -V:3.12 -B scripts/a2_match_meta_actions_re.py --selftest` 与 `py -V:3.12 -B scripts/a2_match_player_attribute_reads.py --selftest` 均通过；两脚本也提供 `--help`。候选 disassembly 使用 PE section RVA→raw-offset 映射和 Capstone x86-64 解码。

## 2. RTTI、动作相关类型与虚表

按 `MATCH_PLAYER / MATCH_BALL / MATCH_TEAM / MATCH_ACTION / SHOT / PASS / DRIBBLE / TACKLE / HEADER / GOALKEEPER` 字面条件检索 M5 主类型及基类名，发现 33 个相关名称、20 张关联虚表和 28 条构造函数记录。每类、虚表、槽和构造函数证据详见 `a2_match_meta_actions.json`。

类别计数（名称可同时匹配多个 token）：MATCH_PLAYER 10、MATCH_BALL 2、MATCH_TEAM 7、MATCH_ACTION 6、SHOT 3、PASS 3、DRIBBLE 0、TACKLE 2、HEADER 0、GOALKEEPER 2。零结果只表示 RTTI 名称没有匹配这些字面词，不代表实现不存在；动作可能由通用类、模板、无 RTTI 类型或数值状态机实现。

显著的 simatch / shared 类型包含 `MATCH_PLAYER@simatch`、`MATCH_PLAYER_RATINGS_MANAGER@simatch`、`MATCH_PLAYER_STATS@simatchshared`、`MATCH_TEAM_TRANSLATABLE@simatch`、`MATCH_TEAM_SELECTOR@simatch`、`SHOT_ZONE_AREA_INFO@simatchshared`、`ADVANCED_SHOT_ZONE_AREA_INFO@simatchshared`、`XG_SHOT_DATA@simatchshared`。另有 `MATCH_PLAYER_INPUT`、`MATCH_TEAM_KIT_SYSTEM` 等输入/系统相关类型。匹配结果也含若干 game_plugin UI handler 与数据库/news 类；不能因名称中出现 MATCH/SHOT 就当作比赛内核。

M5 显示 `MATCH_PLAYER` 有一条直接虚函数记录，RVA `0x02AB96B0`（十进制 44,799,664；详见 JSON 的 vtable 数据）。与其相邻的 stats 类型虚表函数、rating manager 和 UI handler 也在 M5 中；其槽名未解析，因此不能仅凭槽序号命名行为。各虚表及构造函数观察保留完整在 JSON，不将 ctor 候选误称为构造函数源码定义。

## 3. 比赛动作函数候选及反汇编

候选提取合并了相关 RTTI 虚槽函数、ctor 候选，以及含动作词的直接字符串引用。排序更偏重 RTTI 虚函数/构造函数，以降低比赛评论文本（例如叙述“passing”）对候选榜的污染。共得到 275 个唯一候选，前 20 个按该证据分值反汇编，见 `top20_disassembly.md`。

榜首包括 UI action server 虚函数、stats 类虚函数及其构造函数候选；其中 UI handler 和 stats 函数未必是比赛判定内核。分值衡量证据关联，不是算法重要性、执行频率或因果强度。前 20 的细节中明确标注了函数范围来自 O4，或缺少 O4 范围时以 96 字节为限的解码。若函数 extent 未知，截断反汇编不能被解释为完整函数。

## 4. xG 几何及切片函数证据

### 4.1 已定位对象

M5 存在 `SHOT_ZONE_AREA_INFO@simatchshared`、`ADVANCED_SHOT_ZONE_AREA_INFO@simatchshared` 和 `XG_SHOT_DATA@simatchshared` RTTI type descriptor。当前检查没有找到这些类型的 `virtual_function_links` 记录；这类数据结构可能是非多态对象，不能据此判断它们是否参与 xG。

O4 中 `simatch::MATCH_BALL::iterate_one_slice` 字符串位于 RVA `0x051A86CB`；refs 表把引用指令 RVA `0x04760C8C` 关联到起点 `0x047606D0`。但 O4 的 functions 表记录该起点范围大小为 1,185 字节（结束 RVA `0x04760B71`），引用指令地址落在记录范围之外，存在索引关联/边界不一致。该字符串关联只能作为待复核线索，不能单独证明函数每个 slice 的具体流程。

第一轮提示的 RVA `0x00014AC0` 对应 O4 unwind 范围 `[0x14AC0, 0x16967)`、大小 7,847 字节。当前可用索引未提供此函数可靠的语义符号；范围长度较大也提示可能是 unwind 范围/编译产物，而非可直接视作一个清晰的源函数。

### 4.2 可支持的计算流概括（保守）

现有证据仅能整理为待验证的高层链路：

```text
MATCH_BALL::iterate_one_slice（名称引用关联到 0x47606D0 范围）
    -> 可能参与单个球体时间片推进（由符号命名提示，尚未由完整反汇编闭合）
    -> 可能与位置/射门状态相关；xG 数据类型与 shot-zone 类型在同模块 RTTI 可见
    -> SHOT_ZONE_AREA_INFO / ADVANCED_SHOT_ZONE_AREA_INFO / XG_SHOT_DATA
```

箭头中的后两步是类型共现形成的调查线索，不是已验证调用边。没有足够证据写出射门距离/角度、目标区几何、遮挡、概率曲线、logistic 参数或最终 xG 的公式；因此不伪造伪代码或数值系数。要闭合 xG 流，需进一步沿 `0x47606D0` 的直接 calls/callees、调用者、数据写入与上述 RTTI 构造/字段访问反汇编，并确认 `0x14AC0` 所指范围的代码逻辑。

## 5. 球员属性消费热点审计

审计查到 44 个连续显示标签（从 Acceleration 到 Work Rate），不是已确认的“完整 54 项属性语义表”。对每个精确标签统计 O4 对标签字符串本身的引用点。这个 metric 是字面字符串引用，不是数值字段 load；将这些引用与 24 个 A2/M5 相关候选函数交集后，八个重点属性的交集都是 0。

| 重点属性 | 标签字符串引用点 | 含该标签引用的函数数 | A2 候选函数交集 |
|---|---:|---:|---:|
| Pace | 3 | 3 | 0 |
| Acceleration | 4 | 4 | 0 |
| Jumping Reach | 3 | 3 | 0 |
| Finishing | 3 | 3 | 0 |
| Dribbling | 4 | 4 | 0 |
| Anticipation | 4 | 4 | 0 |
| Reflexes | 2 | 2 | 0 |
| Handling | 2 | 2 | 0 |

全部 44 项引用计数和引用 RVA 在 `player_attribute_read_audit.json`。直接引用标签的函数很可能包含属性展示、枚举映射或元数据处理；字符串引用频次排序不能作为比赛内核“最高频读取属性”排名。0 次标签引用不表示无数值读取，正向引用亦不证明 simulation 读取了该属性。因此目前没有足够证据报告 54 项的实际消费热点或 Meta 权重。

受限伪代码：

```text
for attribute_label in observed_exact_labels:
    sites = O4.references_to(attribute_label.address)
    record sites and containing function RVAs
    # 只统计字符串引用；不把 label ref 当成 player-stat numeric load
    # 未有 ID/offset 映射时不推断属性权重或动作判定公式
```

## 6. 不完整轮次与边界

会话中第 1 轮和第 3 轮的用户说明在句中截断；本目录没有相应独立完成物或闭合的完整反汇编证据。因而本报告整合了可复查的 RTTI/O4/M5 查询、现有第 2 轮产物、第 4 轮属性审计及第 1/3 轮中明确提到的 RVA/符号线索，但不宣称四轮中断任务均已完成。尤其 xG 几何计算、动作分支语义、54 项属性映射和实际属性消费频率仍属待验证项。

## 7. 复核入口

- RTTI / 虚表 / ctor / candidates：`a2_match_meta_actions.json`
- 前 20 反汇编：`top20_disassembly.md`
- 属性字符串引用审计：`player_attribute_read_audit.json` 与 `player_attribute_read_audit.md`
- 生成器：`scripts/a2_match_meta_actions_re.py`、`scripts/a2_match_player_attribute_reads.py`
- 对照源：O4、M5 SQLite 只读输入及只读 `game_plugin.dll`。
