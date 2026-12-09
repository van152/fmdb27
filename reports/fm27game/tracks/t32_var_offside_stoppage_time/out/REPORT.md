# T32-06 技术报告：VAR、越位、点球与伤停补时

## 结论摘要

针对 FM27 Steam build **26797085** 的只读 DLL 分析，已建立比赛规则 sixml 字段、VAR 规则选择路径、`daylight_offside_rule` 读取点、比赛规则装配节点、MATCH_STATS 序列化映射和若干可复现数值公式。也追到了比赛上下文偏移 `+0x154EC` 的直接累加点及状态分发函数。

**不能据此宣称 VAR 判罚、越位容差或点球概率公式已还原。** `0x12FB6C0` 是配置规则匹配器，而不是已证明的 VAR 核心裁决函数。越位规则读取只证明读取一个布尔规则值；点球字段只证明统计输出。累加器的增量事件语义也未完全对应到具体事件。`verify_result.json` 如实保留这些失败/未闭合项，`all_pass` 为 `false`。

---

## 1. 环境、方法及证据边界

- 目标：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- image base：`0x180000000`；`SizeOfImage=0x1849A000`；DLL 长度 406,938,072 字节。
- 实机 PID：`29412`；module base `0x7ff9bede0000`。
- 静态分析使用项目 `scripts/t25_re_toolkit.py`，根据 PE 章节、`.pdata` 函数边界、Capstone 指令流和 xref 定位。RVA 是 DLL 内相对虚拟地址，不是运行时 VA。
- 实机分析经 `scripts/t25_live_broker.py` 的只读 `read-rva` / snapshot；不附加调试器、不写进程内存、不暂停线程。
- 重要约束：从当前存档抽取的对象池 used 数、数组数量和 manager 指针都是**该次状态快照**，不能当作游戏常量。

可复现索引及缓存：
- `runtime/live_t25/sixml_rule_fields.json`：1,364 个规则字段注册项。
- `runtime/live_t25/match_stats_fields.json`：54 个 MATCH_STATS 字段映射项。
- `runtime/live_t32/`：本段实机只读快照。
- 临时 `/tmp/full.bin` 是扫描缓存，不属于交付物。

## 2. sixml 规则注册与 tag

规则字段注册函数范围为 `0xBA0690..0xBAA5D9`。关键注册锚点如下：

| 字段 | tag（little-endian 解释） | 注册/读取 |
|---|---:|---|
| `var_rules` | `0x5652726C` | 注册 `0xBA5F7F`；匹配器 `0x12FB762` |
| `dont_use_db_var_rules` | `0x44425652` | 注册 `0xBA5F9C`；匹配器 `0x12FB7E2` |
| `var_specified_comp_or_above` | `0x56736341` | 注册 `0xBA8B90`；匹配器 `0x12FBA02` |
| `daylight_offside_rule` | `0x44614F72` | 注册 `0xBA4245`；读取 `0x1B70CF0`，另有调用方 `0x2055140`、`0x4214F60` |
| `extended_injury_time` | `0x55656974` | 注册 `0xBA4262`；比赛构建器 `0x452BBA0` |
| `competition` | `0x636F6D70` | 规则条件 tag |
| `tv_type` | `0x74767479` | 规则条件 tag |
| `sub_stage_name` | `0x7362736E` | 规则条件 tag |
| `date` | `0x64617465` | 规则条件 tag |
| `start_year` | `0x73747972` | 规则条件 tag |
| `type` | `0x74797065` | 规则条件 tag |
| `match_rules` / `subs_rules` / `number_rounds` | `0x6D74726C` / `0x73756272` / `0x6E726473` | 分发字段 |

原始 tag 在映射成 field name 前按 32-bit 整数比较；显示时的字符序需考虑 little-endian。

## 3. VAR 规则选择链（非核心裁决）

### 3.1 主匹配器 `0x12FB6C0..0x12FBF87`（大小 `0x8C7`）

函数从比赛配置/规则对象读取并遍历规则节点，检查全局谓词，支持 index、tv_type、competition、`var_specified_comp_or_above`、sub-stage、date、start-year 和 type 等条件。competition / 指定赛事层级分支会检查对象非空、`[ptr+0x60]`、byte `+0xF8`（上限 `0xE`）及相应类型/标志位，再进行赛事匹配或回退检查。

主匹配器返回 0 表示无匹配；特定 `type` 分支可返回 `0x64`，其它规则匹配类别可返回 5。返回码说明规则选择结果，不代表“VAR 介入”、裁判改判或置信度。

调用者包括 `0x2DCC70`、`0x12FC290`、`0x2055140`、`0x29CA3B0`、`0x2D841A0`、`0x4214F60`、`0x452BBA0`。回退匹配器 `0x12FC290..0x12FC5A6` 先调用主匹配器；非特定返回时会检查配置日期/版本范围及规则节点的多个虚函数谓词。辅助校验器 `0x12FBF90..0x12FC28E` 过滤规则节点。分发器 `0x3253EF0..0x32542C6` 将分类结果分流到规则字段，其中明确包含 `var_rules`。

### 3.2 `daylight_offside_rule`

读取函数 `0x1B70CF0..0x1B70E08` 使用 tag `StyT`（`0x53745479`）构造规则向量，遍历条目查找 `daylight_offside_rule`（`0x44614F72`），命中时构造局部 16 字节值并调用 `0x153610`、`0xA4C030`；未命中走默认值函数。`0x2055140` 与 `0x4214F60` 也调用此读取器。

此路径证实规则布尔值存在且被读取；没有发现它如何转化为越位线距离、视觉容差或边裁出错概率。

### 3.3 动画与事件字符串

静态字符串包括 `referee_var_check`（`0x4CB3399`）、`referee_var_stand`（`0x4CB33AB`）、`referee_check_watch`（`0x4CB327A`）、`referee_signal_penalty_kick`（`0x4CB337D`）以及 near/middle/far linesman offside 动画名（`0x4CB31E5`、`0x4CB31FB`、`0x4CB3213`）。相关字符串位于指针表，部分槽位为 `0x4CB3580`、`0x4CB3588`、`0x4CB3510`、`0x4CB3578`。

这些资产名称不是决策证据。全局事件 id 范围 1134–1150、1177–1180、1192、1201–1206、1208–1218 也未闭合到 VAR 决策函数。未找到“事件→请求 VAR→审查→接受/推翻判决”的完整调用链。

## 4. 比赛规则装配

`GAME_MATCH_BUILDER` vtable `0x5095AA0` 的 vfunc[4] 是 `0x452BBA0..0x452C65F`。此构建器写比赛对象多个字段，调用 `0x12FB6C0` 和 `0x12FC290` 做规则选择；检查 `extended_injury_time` tag `0x55656974`，规则命中时对 `[match+0xAC0]` 置 `0x40` 位。函数也根据多个全局对象设置 `[match+0xAC0..0xAC2]` 标志。

观察到的常数/字段写入还包括 `[match+0xA28]`、`[match+0xABB]`、`[match+0xA74]` 和 `[match+0xABC]`。`6.8`、`9.5`、`4.0`、`100.0` 等浮点值出现在 builder 计算中，但它们与 VAR/越位/点球判罚阈值没有已证明的语义联系，故不作判罚解释。

## 5. MATCH_STATS 字段及公式

核心序列化函数 `0x381AA70..0x381E474`，直接调用点 `0x38176DB`（来自 `0x38175A0`）。本段实际字段索引为 54 项。

### 5.1 `stoppage_time`

在 `0x381AF24` 附近从 `[match_ctx+0x154EC]` 取整数并转 float：

```text
stoppage_time = float(accumulator) * 0.25 / 60.0 - 90.0
if ([context+0x18] != 0) and ((byte [context+0x32] & 1) != 0):
    stoppage_time -= 30.0
```

常量 RVA：`0x4CA58E0` = f32 `0.25`，`0x4C5ED00` = f32 `60.0`，`0x4DFD150` = f32 `-90.0`，`0x4CBDC9C` = f32 `-30.0`。字段的来源与输出公式闭合；输入的每个计时事件从何而来并未完全闭合。

### 5.2 `out_of_play_time`

`0x381B3FA`：

```text
q = int([match_ctx+0x154EC]) - int([rbx+0x28]) + 3
out_of_play_time = arithmetic_shift_right(q, 2) / 60.0
```

常量 `0x4DFD148` 为 f64 `60.0`。该公式明确处理有符号整数移位后转换。

### 5.3 `possession_time`

`0x381C6F0` 使用主队 `[rdi+0x7C]` 与客队 `[rbp-0x20]+0x7C` 的秒数；总和不大于 0 时输出 0，否则用主队秒数除以总秒数乘 100。常量 `0x4C58A78` = f32 `100.0`，并经过 `0x52CED28` round helper 与 `±0.5` 修正路径。helper 的精确舍入规则未经独立验证；交付参考代码因此将其显式标为近似，而非逐位等价实现。

### 5.4 `offside_law_id` 和 `penalties_awarded`

- `0x381D9B1`：`((uint16)[r13+0xAD0] & 0x400) ? 2 : 1`。这是越位规则 law id 选择，不是几何判定。
- `0x381C408`：`penalties_awarded = zero_extend(byte [rdi+0x163])`。它是统计字段，不是造点公式。

MATCH_STATS 同时序列化 `match_duration`、`stoppage_time`、`age_time`、`out_of_play_time`、`extra_time`、`penalty_shootout`、双方进球/牌/伤病/换人/射门/犯规、控球等字段。字段存在不等同于因果逻辑已解。

## 6. `[match+0x154EC]` 累加器与 added-time 观察

### 6.1 已确认的写入/读取

- 4 个直接 `inc dword [rsi+0x154EC]`：`0x535F3`、`0x7EE13`、`0x42D3DD4`、`0x47C6F91`。
- 复制/初始化写入候选：`0x28D513D`、`0x47C5527`。后者上下文将旧值加一后存回，并紧邻 `inc [match+0x15464]`。
- `0x47C5350` 调用四个处理器（`0x53380`、`0x7EB10`、`0x42D3910`、`0x47C58C0`），依据 match 状态及 mode 枚举分派；尤其 `[match+0x1556A]`、`+0x1556B`、`+0x1556C`、`+0x15570` 等状态字节参与 gate。它建立了统一状态处理路径，但未足以把每个增量标成进球、犯规、VAR、换人或拖延。
- `[match+0x154C4] = [match+0x1553C] + [match+0x154EC]` 在 `0x28D1120`、`0x28D39B8`、`0x4C128B6` 可见；`0x28D51FC` 附近存在复制关系。
- 计时增量会在多个位置被消费。`0x945C0..0x96256` 包含统计/比赛附加时间计算；`0x94F69..0x94FE5` 中有坐标距离乘 `0.2`、与累加器合成、与存储上界比较、写 `[match+0x152C4]` 的计算片段。另一路由将时间分量上限夹到 `0x1E0` 后除以 `[match+0x14A50]`。这些只构成一段局部模型，不能等同完整伤停补时策略。

### 6.2 不能下的结论

尚未确定四个 inc 的事件种类、`+0x1553C` 初值及语义、builder 中 `extended_injury_time` 对实际累加的因果作用。不能把 `+0x154EC` 说成单纯“伤停事件计数”或单纯“秒数”；从统计公式看是内部刻度累加量的一部分。

## 7. 点球与越位：已知和未知

### 越位

已知：sixml `daylight_offside_rule` 注册和读取路径；MATCH_STATS law id bit-test；近/中/远边裁动画资产；`Noff` 字典字段 `Offside @ +0x890`。未闭合：match player 对象中该字段的实机偏移/访问链、越位线几何、视觉容差、日光规则数值改变、边裁误判率及属性影响。

### 点球

已知：`penalties_awarded` 为 match byte `+0x163`；观察到写该字段的分散操作，含 `inc byte` 站点 `0x5994F` 和 `0x39F99D7`，但写入语义未全部还原；属性字典中 `PDpn` 是 Technical `Penalty Taking` index 23，`Ppen` 为 xml_named 字段。未闭合：禁区犯规严重度门槛、点球判罚概率、主罚权重、门将扑救概率和压力心理公式。

## 8. 实机只读快照

`runtime/live_t32` 的快照为 PID `29412`，module base `0x7ff9bede0000`：

- players global `0x587B8B8`，计数 `32,886`；clubs global `0x587BA70`，计数 `19,064`；staff 计数 `20,722`。
- `OFFICIAL` pool RVA `0x587F4E0` used=130；`OFFICIAL_MATCH_STATS` `0x588F7C0` used=130；`PLAYER_BAN` 当前快照 RVA `0x588D8F8` used=0。pool used 随存档/状态变化，不是固定容量或固定活跃比赛数。
- 关键单例/全局指针读取曾包括 `0x586FB10` 指向 `0x82CF93F900` 与 `0x82D821E5B0`（后续验证实时读到的首指针会随运行态变化）；`0x5883120`、`0x587C390`、`0x587C470`、`0x587B7D0` 也非空。
- 未定位当前 active match 对象；未直接读到 live `var_rules`、`daylight_offside_rule` 或 `extended_injury_time` 的实际值；未捕获原生比赛事件流。

## 9. 验证结果与可复现方式

```bash
python tracks/t32_var_offside_stoppage_time/out/verify_var_offside_live.py
python tracks/t32_var_offside_stoppage_time/out/reimpl_var_offside_stoppage.py
```

验证脚本检查 PE image size、`.pdata` 函数边界、机器码指纹、公式常量、PID/module base 和一个 live global 的只读可读性。还将 VAR 核心判决、越位几何、点球概率、增量语义未闭合项作为失败检查写入 JSON，防止“静态锚点通过”被误报成“游戏机制全解”。

运行结果见 `verify_result.json`：静态和实时读取的一组检查通过，但未闭合的核心机制检查失败，故顶层 `all_pass=false`。返回码 1 是有意的 fail-closed 结果，并非验证器崩溃。重新运行会按当前进程状态更新 PID 对应的 live pointer 和检查明细。

`reimpl_var_offside_stoppage.py` 只实现公式片段，涵盖 accumulator→stoppage/out-of-play、控球比例、offside law selector、处罚计数器读取及部分 distance addition。不是 1:1 全引擎还原；控球 round helper 语义及完整 added-time 算法仍标明限制。
