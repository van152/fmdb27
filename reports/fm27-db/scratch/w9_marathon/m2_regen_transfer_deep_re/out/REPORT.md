# M2 四轮静态逆向总报告：青训 Regen、转会、球探与 FFP

## 1. 执行摘要

本报告汇总前四轮对 FM27 `game_plugin.dll` 的离线 L3 静态分析，覆盖 Regen 入口、青训字段访问器、转会管理器与 value/wage filter、球探报告/knowledge 字段访问邻域、FFP 管理器及独立配置/通知锚点。综合总典保存在同目录 `m2_compendium.json`；它把函数逐指令反汇编、O4/O8 调用图、常量/表、数据引用窗口和证据受限的伪代码汇在同一结构中。

总典统计：**530 个唯一函数 RVA**，其中 **435 个带完整已取得的指令反汇编**，合计保留 **136,189 条指令记录**（包含来源不同但边界/内容不同的变体）；从已解码指令提取 **10,242 条直接 call 边**。另外保留 O4 的直接调用/调用者和无反汇编函数节点，避免把“已有调用图证据”误写成“函数已解码”。青训相对跳转表共 **5 张**；转会闭包 scalar FP 扫描发现 **5 个唯一地址**。这些统计不代表全 DLL 覆盖率。

**业务结论仍有限**：

- Regen 主入口含候选 CA/PA 类字段门控、局部数值缩放和诊断统计，但完整新人数量/PA/性格/位置算法未闭合。
- `youth_rating` 与 `youth_recruitment` 是字段码分派/访问器证据，不是“国家青训评分 → 新人 PA 概率”公式。
- Transfer vtables、报价/合同字段路径和 filter accessor 已定位；市场价值、工资需求、AI 报价接受效用/概率公式未恢复。
- Scout 报告对象和 `KNOWLEDGE_ARRAY` 记录处理路径可见，球探评估/知识度的计算输入与尺度仍 held。
- FFP 配置校验可证：年度 threshold increase 若没有 start year，不能进行 escalation；尚未定位俱乐部损益计算、阈值比较、制裁选择和扣分公式。

本轮只使用静态二进制/O4 SQLite/O8 解码成果。未启动或附加 `fm.exe`/`editor.exe`，没有 L4 动态证据，也没有向外部游戏/编辑器目录写入。

## 2. 样本、证据等级和总典结构

目标只读文件：`<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`。SHA-256：

`f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`

ImageBase `0x180000000`，PE 为 AMD64。O4 SQLite 图谱：`scratch/w8_deep_overnight/o4_plugin_v2701_rva_atlas/out/v2701_plugin_atlas.sqlite`；O8 解码/RTTI 资料：`scratch/w8_deep_overnight/o8_transfer_ai_finance_regen/out/disasm_closure.json`。O4 函数边界基于异常目录；它们不保证等于源码函数边界。O8 为指定根函数和 RTTI/vtable 入口提供严格的起止地址/指针匹配。

`m2_compendium.json` 主要字段：

- `functions[]`：按 RVA 归一的函数记录。保存来源、可能存在的范围变体、每份完整指令序列、引用、call site、caller、深度和 RTTI 类型标签。
- `direct_call_edges_from_decoded_instructions[]`：从 retained disassembly 的 `call` 指令直接提取 caller/site/target。O4 direct-call 图和报告中的虚调用/间接调用边界另存于 `call_graph_evidence[]`。
- `constant_tables`：五张 youth 相对跳转表、显式 scalar FP literal 表以及未定型 RIP 数据窗口。普通 RIP 窗口没有被自动升格为常量。
- `evidence_bounded_pseudocode[]`：依据指令和已有报告编写的受限伪代码/行为骨架，不是反编译器生成的源代码，也不等于完整业务算法。
- `source_artifacts[]` 与 `round_reports[]`：列出输入文件 hash；便于追溯并避免无意中混合其他 DLL/旧产物。

## 3. 第 1 轮：Regen 入口与新人字段路径

### 3.1 入口范围和直接调用闭包

O8 指定根函数逐指令解码：

| 函数 | RVA 范围 | 指令数 |
|---|---|---:|
| `REGENERATION_MANAGER::create_newgens_for_club` | `0x30B5920..0x30B6CFA` | 1,137 |
| `youth_rating` | `0x13AB7D0..0x13AF0BC` | 3,473 |
| `youth_recruitment` | `0x10CACD0..0x10D069D` | 5,436 |

`create_newgens_for_club` 有 7 个不同的直接 call 目标：`0x30B6D00`、`0x183890`、`0x183970`、`0x4940DA0`、`0xA25930`、`0x9DC660`、`0x9DA250`。O4 exact function start 仅命中 `0x30B6D00`、`0x4940DA0`、`0xA25930`，故只有这三处能使用 O4 函数范围展开；其余保留为“调用目标存在、函数边界未精确匹配”。`0x30B6D00..0x30B7F4D` 邻接 helper/lambda 的 1,071 条指令完整收录。

### 3.2 可观察数据流骨架（受限伪代码）

```text
for each pointer in array_at(rsi + 0x20):
    obj = virtual_call(pointer, vtable + 0x680)
    if obj == null: continue
    read obj+0x264 (16-bit), obj+0x266 (16-bit), obj+0x275 (8-bit)
    test obj+0x1EE bit 0x40, obj+0x1D6 == 0x76C,
         and (obj+0x1D4 & 0x1FF) == 1 for a special path
    special path: use virtual methods at +0x130/+0x348;
                  combine values into 31/32 gate;
                  compute quarter-scaled value and clamp [0,200]
    update aggregates / emit generated-player diagnostics
```

这些偏移和整数门限是指令层观察。`+0x264/+0x266` 与 CA/PA 的对应是用途候选，尚无 Schema 独立闭合；`+0x275` 的枚举语义也未知。日志/诊断路径含 `0x870` 栈对象、字段标识 `0x11FE`/`0x11FF` 及 `REGENERATION_MANAGER...`、players generated、CA/PA 统计标签，不能据日志反推随机生成公式。

### 3.3 浮点数值

RVA `0x4D8E68C` 的 little-endian `0x3F866666` 是 float32 约 `1.05`。指令 `0x30B5988` 的 `movss` 读取该值，后续 `mulss` 用于 `+0x264` 候选值转换/缩放分支，再转回整数。它只在这个局部候选值分支得到数据流支持，**不是已证 PA 分布权重、国家 youth rating 系数或货币估值因子**。

**held**：新人生成数量、PA 分布、性格/位置写入的完整实现，间接虚调用目标，以及从设施/青训主管/国家评分到新人属性的因果链。

## 4. 第 2 轮：青训字段访问器与 switch 表

### 4.1 调用图和字段访问

`youth_rating`：116 个 call sites、55 个不同直接目标、53 个 exact 函数展开；直接 callers 位于 `0x11B9C70`、`0x11B9CC0`、`0xB2C6B40`（后者三处调用）。`youth_recruitment`：221 个 call sites、69 个直接目标、62 个 exact 函数展开；O4 没有 direct-call caller 命中，间接/虚调用仍未解。

两根函数都按 4 字节字段码走稀疏 switch/accessor 路径。`youth_rating` 的数据流包含虚调用取值、对象槽位写入（可观察 `+0x883`、`+0x886`、`+0x868` 等）；引用字符串 `youth_rating` (`0x4DF03D8`) 与 `reputation` (`0x4C4A21E`)。`youth_recruitment` 按字段码分支并引用 `youth_recruitment` (`0x4DDE267`)、`youth_coaching` (`0x4DDE247`)、`youth_facilities` (`0x4DDE256`)、`club_morale` (`0x4DDE279`)、`training` (`0x4DDE285`)。字符串表示字段/元数据锚点，不足以证明评分公式或新人属性因果。

### 4.2 相对跳转表常量

所有表都按 `target = table_rva + sign_extend(entry_i32)` 复算；完整每个 entry 的 RVA 在 JSON：

| 函数 | 表 RVA | 索引范围 | 项数 | 常见默认目标 |
|---|---:|---:|---:|---|
| `youth_rating` | `0x4DF064C` | `0..17` | 18 | `0x13AC0B9` |
| `youth_rating` | `0x4DF06DC` | `0..17` | 18 | `0x13AC0B9` |
| `youth_rating` | `0x4DF0694` | `0..17` | 18 | `0x13AC0B9` |
| `youth_recruitment` | `0x4DDFAB4` | `0..15` | 16 | `0x10CFC0E` |
| `youth_recruitment` | `0x4DDFAF4` | `0..23` | 24 | `0x10CADA4` |

这些是字段码分派表，**不是** PA/属性概率权重表。根函数没有被确认的 RIP-relative scalar FP literal pool；RIP 窗口内 f32 重解释不代表数值被浮点指令读取。

**held**：字段码 ↔ FM27 Schema 字段映射、setter/getter 虚调用语义和新人对象写入点的数据流闭合。

## 5. 第 3 轮：转会管理器与 value/wage filter

### 5.1 vtable 与 call graph 锚点

严格 O8 COL/TypeDescriptor、槽地址精确命中 O4 函数边界：

| 类型/vtable | this 子对象偏移 | 槽入口 RVA（按序） |
|---|---:|---|
| `TRANSFER_MANAGER`, `0x4D90898` | 0 | `0xC27E00` |
| `TRANSFER_MANAGER`, `0x4D908A8` | 8 | `0xC27E30`, `0xC04D10` |
| `TRANSFER_MANAGER`, `0x4D908D8` | 24 | `0xC27E70`, `0xBFE620`, `0xBFE660`, `0xBFE6A0`, `0xC012C0`, `0xAED6F0`, `0xC27EB0`, `0xBE58A0`, `0xBE47C0` |
| `PERSON_VALUE_FILTER_RULE`, `0x51A24D8` | 0 | `0x4260010` |
| `PERSON_WAGE_FILTER_RULE`, `0x51A2CF8` | 0 | `0x4261ED0` |

合计 12 个 TRANSFER_MANAGER 虚函数槽。多项短 `0xC27Exx` 为 wrapper/thunk；虚调用不一定出现在 O4 direct callers 中。

`0xBFE6A0`（10,347 B、118 direct calls）引用 `PAST_TRANSFER`、`OBJECT_STORAGE_ENTRY<KEY_CLASS>`，支持转会记录/对象存储语境，不足以认定为报价效用函数。`0xAED6F0` 有 3 个 direct callers：`0xA8A160`、`0xAEC2A0`、`0xE2E380`；它是明确的上游枢纽候选，但其返回值没有被证明是 AI 接受报价的效用分。`0xBE58A0` / `0xBE47C0` 涉及 `CONTRACT_OFFER`、`LOAN_CONTRACT`、`FULL_CONTRACT` 字段处理。`0xB16F80..0xB1EA69` 引用 `transfer_fee_value` 和分期/出场/联赛/国际奖金、租借回租、future fee、buyback 等键，属于 offer/fee 条目处理的强锚点，仍不是独立估值公式。

两个过滤规则的槽函数基本同构：对对象 `+0x10` 调用 `0xC2B80`，若条件满足再调用无精确 O4 起点的 `0x4940EB0`。`0xC2B80` 有 2,563 个 direct callers，是高度通用 helper；不能把 accessor wrapper 说成 wage demand 或市场价值计算。`0xB0F540..0xB105E6` 引用 `selling_team_repuation`、`player_reputation`、`min_player_value`、`max_player_value`，有 3 个 direct callers；字段支持筛选上下文，但不是身价公式的闭合证据。

### 5.2 转会闭包 scalar FP 字面量

| RVA | 表示 | 现场/限定 |
|---|---|---|
| `0x4D8E68C` | float32 `1.05` | `0xB10165 mulss` 局部候选 CA/filter 分支；不解释为货币估值因子 |
| `0x4C01290` | float32 `52.0` | `0xBE4D50 movss`，在 `0xBE47C0`；合同数字路径中乘 52 后参与拆分/比较，周/年换算仍是语义假说 |
| `0x582AFDC` | float32 `0.0` | `.xpdata` writable/global，非只读常量池系数 |
| `0x4BFE680` | float32 NaN bit pattern `0xFFFFFFFF` | sentinel 候选，不作数值系数 |
| `0x4D905C0` | double bits `0xFF676981FFFFFFFF` | 极端/sentinel 候选，不作正常估值系数 |

相关 getter/filter 不支持完整还原球员估值、工资需求、报价成功概率或 AI 效用。`SHORTLIST_MANAGER_patch_player_value_revamp` (`0xEF4980`) 与 `Reconsider player value` (`0x1599C90`) 是上下文线索，未证明是数值估值算法本体。

## 6. 第 4 轮：SCOUT_MANAGER 与 FFP

### 6.1 Scout

strict vtable：`0x4F2E168` slot 0 → `0x2749040`；`0x4F2E178` slots 0/1 → `0x2749070` / `0x2740A20`；`0x4F2E1A8` slot 0 → `0x27490B0`。短方法主要调整 `this` 并调用 `0x27088C0`。主要入口 `0x2740A20..0x2741FC3`（5,539 B）按 `[rdi+0x20]` 的 `0..6` 值走 relative jump table，执行 tagged-record/对象方法分支，含间接虚调用；没有在这个 manager 闭包中确认 `KNOWLEDGE_ARRAY` 计算或 scout rating/概率常量。

深度 3 manager direct-call 闭包共 189 个函数节点，达到 `0x238D690`（深度 2）及 `0x2390A20`（深度 3），二者引用 `SCOUTED_PERSON`，支持球探报告对象处理邻域，不支持评分公式结论。独立 KNOWLEDGE_ARRAY xref 邻域包含 `0x28E2F0`、`0x28E3B0`、`0x28E470`（短字段访问/序列化 wrapper），以及 `0x10D4250`、`0x180D030`、`0x1811D30`、`0x1BCE3A0` 等更广人员/数据库路径。字符串 `KNOWLEDGE_ARRAY` 和通用序列化 helper 调用不等于 scout knowledge 百分比的定义。

独立锚点闭包 295 个函数节点，不应误称为 SCOUT_MANAGER vtable 可达闭包。唯一浮点标量扫描地址 `0x4EB62F0` 位于 `0x238D690`，内容为 NaN sentinel，不作 scout 评分常数。

### 6.2 FFP

strict `FINANCIAL_FAIR_PLAY_MANAGER` vtable `0x502AF40` slot 0 → `0x360D580..0x360D6B5`（309 B）。指令呈现容器元素遍历、引用计数/析构与释放路径，符合清理/析构入口；不是 FFP 规则计算核心。

独立字符串锚点：

- `0x1365FF70`（625 B）引用 `FINANCIAL_FAIR_PLAY_MANAGER::save` 诊断信息；遍历 sanction 数组并检查/写出对象，支持 save/data-integrity 语境，不是处罚判定公式。
- `0x1901E20`（3,490 B）引用文本 `FFP rule sets a yearly threshold increase but no start year; escalation cannot apply without one`。能证明 yearly increase 规则缺起始年份时的**配置完整性校验**，不能推出俱乐部财务阈值数值。
- `0x26C51D0`（14,893 B）规则解析上下文引用 `FFP_STARTING_AMOUNT_TO_INCLUDE`、`FFP_CONTINENTAL_FINE`、`FFP_BOARD_TAKEOVER`、`FFP_EMBARGO` 等键；键名存在，不代表阈值或执行公式已取到。
- `0x2C69C20`（30,899 B）引用大量因违反 FFP 扣分的新闻文本，属于处罚叙事/通知邻域。

未闭合俱乐部损益窗口、阈值比较、制裁选取、扣分值及 FFP 计算常量。

## 7. 常量/语义总览与避免误读

1. **已证浮点 literal** 必须有具体 scalar FP 指令对 RIP-relative 数据的加载/运算现场。报告确认的业务相关数字为 `1.05f` 局部缩放；`52.0f` 只确认数值和合同数字路径现场，其单位解释仍待证。NaN、可写全局初始值或极端 double 均单独保留，不作系数。
2. **相对跳转表** 是控制流数据，表项解析已复算；不得当作随机分布表。全量 5 张 entry RVA 在 `constant_tables.youth_switch_tables`。
3. **raw RIP windows** 为字符串、全局、函数指针或代码/表区域，f32/f64 解码只是字节重解释；总典保存但显式标为“未定型数据窗口”。
4. **伪代码** 用“观察到/调用/比较/写槽”描述能由 L3 指令直接支持的操作。凡 CA/PA、年龄/位置、市场价值、球探知识百分比、FFP 规则含义均显式限定证据强度。
5. **调用图** 只覆盖所收集到的直接 `call` 和 O4 direct-call 数据。间接 call、虚调用分派、运行时函数指针表和跨对象因果关系仍可能漏边。

## 8. 完整工件与复现

同目录四轮资料均保留：

- `regen_disassembly.json`、`REPORT.md`（第 1 轮入口/原始逐指令）
- `youth_chain.json`、`youth_switch_tables.json`、`ROUND2_REPORT.md`
- `transfer_vtables.json`、`ROUND3_REPORT.md`
- `scout_ffp_callclosure.json`、`scout_ffp_anchors.json`、`ROUND4_REPORT.md`
- `m2_compendium.json`：本轮归一化总典；530 unique RVA、435 带反汇编、136,189 instruction records、10,242 decoded direct-call edges。
- `DONE.md`：轮次状态摘要。

新增可复跑工具：`scripts/m5_m2_compendium.py`。从项目根执行：

```powershell
py -V:3.12 -B scripts/m5_m2_compendium.py --build
py -V:3.12 -B scripts/m5_m2_compendium.py --selftest
```

`--build` 读取六份源 JSON，重建 `m2_compendium.json`；`--selftest` 核验样本 SHA-256、源 JSON 与报告存在性、总典基本结构，并逐条将 retained disassembly 字节与只读 PE RVA 文件字节比对（当前全部通过）。如需快速跳过逐字节 PE 比对：`--selftest --no-byte-check`。两项命令均提供 `--help`，可用 `--output-dir` 覆写输出目录。

所有脚本按项目约束使用 `py -V:3.12 -B` 与 `import fm27_config as cfg`。当前证据为 L3 静态反汇编/交叉引用；未进行 L4 动态验证。没有对未闭合分支猜测伪代码，也没有将已确认边界之外的字段/常量补写为确定语义。
