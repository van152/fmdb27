# T37-04：VAR／越位／补时判定闭环报告

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 状态与结论

**未闭环；`all_pass=false`。** 本轮以 T32-06 已有结论为基线，并对 DLL 定点复查了 `0x47C5350` 补时状态分发器、`0x945C0` added-time worker、`0x381AF24` 序列化片段、`0x1B70CF0` daylight 规则读取器、`0x12FB6C0` VAR 规则匹配器。进一步确认若干分支与状态门控，但尚不足以把 VAR/越位/点球裁决公式闭合，也没有活跃比赛供实机回测。没有把合成公式测试冒充实机样本。

目标为 FM27 Steam build 26797085，DLL image base `0x180000000`、SizeOfImage `0x1849A000`。分析遵循只读静态工具，不附加调试器、不写进程内存、不暂停线程、不做全进程 dump。前序证据参见 `tracks/t32_var_offside_stoppage_time/out/REPORT.md`、catalog 和 verify 结果，以及 `tracks/t29_referee_foul_card_var_engine/out/REPORT.md`。

## T32 的 4 个失败项：根因复核

T32 `verify_result.json` 中 24/28 的四项失败并非静态指纹/工具失败，而是四个机制证据链未闭合：

| 检查 | 根因与本轮结论 |
|---|---|
| `var_core_decision_formula` | `0x12FB6C0` 是 VAR 规则配置匹配/选择器：读取 `var_rules` 等条件并返回匹配分类值，不是裁判审查裁决。未找到 incident→VAR 请求→审查→维持/推翻的调用链、置信度阈值或概率公式。失败保留。 |
| `offside_geometry_and_tolerance` | `0x1B70CF0` 只读 sixml `daylight_offside_rule`（tag `0x44614F72`）；`0x381D9B1` 只用 `context+0xAD0` 的 bit `0x400` 产生 law id 1/2。没有球/防守者坐标比较、越位线容差、视觉误差模型或规则数值效应证据。失败保留。 |
| `penalty_decision_probability` | `0x381C408` 只序列化 `byte [match+0x163]` 统计；T29 的 `OFFICIAL::decide_card`（`0x3195A20`）是牌罚入口，不是点球造判入口。未闭合禁区犯规阈值、VAR 点球复核、主罚与门将概率。失败保留。 |
| `all_accumulator_increment_semantics` | `[match+0x154EC]` 的四处直接 inc（`0x535F3`、`0x7EE13`、`0x42D3DD4`、`0x47C6F91`）仍未逐一映射事件。状态分发器确认有模式/门控并发现一条条件递增分支，但不能据此把增量归因为进球、犯规、换人、伤病或 VAR。完整补时计算未闭合。 |

## 新增反汇编证据（RVA 均为 DLL RVA）

### 1. 补时状态机入口：`0x47C5350..0x47C58BF`

来自定点反汇编 `python scripts/t25_re_toolkit.py disasm 0x47C5350 --max 250`：

- 入口先检查 `[match+0x15570] == 1`、`[+0x1556E] == 1`、`[+0x15575] != 0`；不满足则走退出路径。随后读 `+0x154EC`，重置 `+0x15576`，并更改 `+0x1556D`。
- `0x47C541D` 比较 accumulator 与局部基准；`0x47C541D..0x47C5423` 还比较常数 `0xBB7C`，超出后调用 `0x28D1260`。
- `0x47C54ED..0x47C550B` 通过相对跳转表分派 `byte [+0x1556C]` 的多种状态；第二个跳表在 `0x47C5585..0x47C55A0` 分派另一状态字节。状态分支会调用多个 worker，包含 `0x53380`、`0x7EB10`、`0x945C0`、`0x828A0`、`0x5C6D0` 及 `0x4BEA430/0x4BEB650/0x4BEA680`。
- `0x47C550D..0x47C5527`：取 `[+0x154EC]`，若 `[+0x152C4] <= accumulator` 则不递增；否则 `inc dword [+0x15464]`，`inc accumulator` 后回写 `[+0x154EC]`。这是条件状态推进，不足以证明它代表某个具体比赛事件或补时秒数。
- `0x47C5620` 从状态跳表调用 `0x945C0`；`0x47C5635` 调用 `0x7EB10`。此证据将 added-time worker 确认在状态处理链中，但 worker 内有大量比赛对象/玩家循环和下级函数，当前不能把它缩减成单一补时公式。

### 2. added-time worker：`0x945C0..0x96256`

定点反汇编显示该函数建构/清零多个临时数组，按两队对象数组处理球员（例如 `+0x15380/+0x15388`），后续调用 `0x484BB90`、`0x47F8E40`、`0x483F610`、`0x483F3A0`、`0x5B980`、`0x4812D0` 等。入口不是可直接读出的“换人/受伤/进球/犯规秒数加总”；它是一段对象驱动的复杂 worker。前序定位的 `0x94F69..0x94FE5` 只证明距离乘 `0.2`、accumulator/存储上界合成的局部片段，不代表完整递推。需要继续分析上述 callee 与玩家状态字段，且必须有动态事件样本才能定事件语义。

### 3. daylight 规则读取器：`0x1B70CF0..0x1B70E08`

反汇编在 `0x1B70D26` 传入 tag `0x53745479`，从规则向量中按 16-byte 条目扫描 tag `0x44614F72`（`0x1B70D50..0x1B70D5F`）。命中时取值并经虚函数复制；未命中走默认值辅助函数 `0x6F30`。输入布尔 `bl` 为真时才经 `0xA4C030` 与 `0x153610` 处理（`0x1B70DCA..0x1B70DE2`）。该证据只确认规则值寻址/默认与条件应用，不能解释它影响的几何距离或判决结果。

### 4. VAR rule matcher：`0x12FB6C0..0x12FBF87`

`0x12FB753..0x12FB77E` 扫描配置条目，寻找 `var_rules` tag `0x5652726C`；后续遍历规则节点（`0x12FB828` 起）并按 `index`、`tv_type`、`competition` 等 tag 读取字段，符合前序 catalog。入口还检查对象/全局谓词与默认规则容器。返回码属于规则匹配类别（已知 `0/5/0x64`），不是 VAR 介入结论。缺少匹配 incident 与审查决定的中间对象链。

### 5. 已有统计公式重核

`0x381AF24` 的指令序列直接是 `cvtsi2ss [r14+0x154EC]`、乘 `.25`、除 `60`、加 `-90`；若 `[r13+0x18]` 非空且其 `+0x32` bit 0 为 1，则再加 `-30`。因此序列化输出为：

```text
stoppage_time = float(accumulator) * 0.25 / 60 - 90
if context+0x18 != 0 and (byte(context+0x32) & 1): stoppage_time -= 30
```

该算式只转换 accumulator 得到统计字段，**不是**换人/伤病/进球/犯规的 added-time 生成公式。`0x381B3FA` 的 out-of-play 算术右移片段、控球率、law id 与处罚计数字段亦仅按已知 serializer 规则实现，未扩张解释。

## 交付代码与回测边界

- `reimpl_var_offside_stoppage.py`：只实现已知 serializer / law selector / counter 和局部距离片段；函数 docstring 标明证据 RVA 和边界，不虚构 VAR/越位/点球核心。
- `verify_var_offside.py`：6000 个确定性**合成输入**的公式一致性回归。MAE=0、最大绝对误差=0、命中率=100%仅描述合成公式单元测试，不是游戏输出准确率。
- 目标提示要求的 5000 个实机样本回测**未完成**：T32 留档快照没有定位 active match，且未包含 VAR/规则实时值或比赛事件流。此环境不存在可配对的 5000 个实机输入/输出观测。验证结果明确 `live_samples=0`，该检查失败；禁止把静态字节指纹或合成测试算作实机回测。

## 复现

```bash
python tracks/t37_var_offside_closure/out/verify_var_offside.py
python tracks/t37_var_offside_closure/out/reimpl_var_offside_stoppage.py
python scripts/t25_re_toolkit.py disasm 0x47C5350 --max 250
python scripts/t25_re_toolkit.py disasm 0x945C0 --max 250
python scripts/t25_re_toolkit.py disasm 0x1B70CF0 --max 130
python scripts/t25_re_toolkit.py disasm 0x12FB6C0 --max 180
```

## 后续闭环所需证据

1. 可只读观测到活跃比赛的实时上下文、两个球队/球员空间坐标、裁判/边裁与规则对象；不暂停、不写内存。
2. 原生比赛事件中至少覆盖换人、伤病、进球、犯规及 VAR 检查，并建立事件时间线与 accumulator/`+0x152C4` 差分。至少 5000 对样本或全部可用样本，并披露样本数量和 MAE/最大误差/命中率。
3. 从 `0x945C0` 追完关键 callee（至少三层）与跳表目标的语义，按调用者、字段读写和离线样本闭合递推；当前只有局部计算和状态门控，不得外推。
4. VAR/越位/点球须找到真实决策函数及其输入输出路径，反汇编每个阈值/常量并对样本验证；缺少决策调用链前仍应标记未闭环。
