# T37-11：针对性指令（OI）消费与 AI 主帅反制逻辑

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 状态摘要

目标 DLL 为 Steam build 26797085（`game_plugin.dll`，SizeOfImage `0x1849A000`）。本轮使用 `scripts/t25_re_toolkit.py` 的 PE/RTTI/vtable/pdata 定点反汇编能力；DLL 可在本机目标路径读取。仅做静态只读分析。未使用调试器、断点、内存写入或全进程 dump；未覆盖存档。

**关键结论：本轮仍未闭环，不能给出 OI 比赛乘数或 AI 反制决策公式。** 已重复确认 RTTI/vtable 关联及候选函数性质，并对 PI 管理器解析函数与 TACTICS_MANAGER 大函数作定点反汇编；证据不支持把这些路径称为 OI 乘数消费者或赛前反制器。没有可用的 OI 原生输出样本库，故不伪造 5000 样本回测。`verify_result.json` 明确 `all_pass=false`。

## 前序已知项（不冒充本轮新发现）

前序 T36-02 的报告副本在当前工作树不可见；依据轨道提示提供的报告摘要保留其已知锚点：

- OI advice RTTI：`ADD_WEAK_FOOT`、`ADD_MARKING`、`ADD_PRESSING_TRIGGER`、`ADD_TACKLING_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION`。压迫建议 vtable `0x50F5128`，克隆候选 `0x3C1B990`；此前反汇编结论是 advice 对象复制/分配，不是 match consumer。
- `ASSISTANT_OPPOSITION_INSTRUCTIONS_FLAG_AS_TACTIC_CHANGE` vtable `0x52B5248`，虚函数 `0x46E4500`、`0x46E4420` 等属于分配/流序列化路径。
- `TACTICS_MANAGER`：`0x50369F8`（次级 vtable `0x5036A08`）；`0x2F5BBA0` 为大型函数，但其战术/XML-like 分派语义尚不能证明是 AI 赛前策略计算。
- PI manager 候选 `0x3793740`、`MATCH::play` 候选 `0x35E646`、`MATCH_MANAGER::load_tactics` 候选 `0x34FA25` 均未证明消费 OI 数值。

本次检查工作树现有 RTTI 与 DLL，独立确认 pressing advice RTTI 的 vtable `0x50F5128`、专用虚函数列表含 `0x3C1B990`；ASSISTANT OI event vtable `0x52B5248`，虚函数列表包含 `0x46E4500/0x46E4420`。压迫建议的函数列表本身只能辨明对象类型关系，不能证明 match effect。

## 本轮静态反汇编证据

### 1. `0x3793740`（PI manager 候选）

Toolkit 的 pdata 给出函数范围 `0x3793740..0x37950B4`，大小 `0x1974`。入口检查 `rdx+0x20` 状态值（`0/1/2`），在分支中读取全局字节 `[0x587BEC8]` 与指针 `[0x587C470]`，调用 `0xC1BC70`、`0x14980E0`、`0x5360`、`0x16EDB0` 等；偏移 `0x37938BA` 比较 `word [rbp+0x1220]` 与 `0x42`。后续是大量容器/字符串/状态处理。该比较的枚举身份、值对比赛事件的意义及任何 OI 浮点乘数均**未闭环**。仅凭 manager 类型及函数长度不能称为 OI consumer。

### 2. `0x2F5BBA0`（TACTICS_MANAGER 次级 vfunc）

pdata 范围 `0x2F5BBA0..0x2F5D73F`，大小 `0x1B9F`。入口比较 `dword [rdx+0x20]` 与多组 fourcc（示例 `0x63747368/0x63727465/0x63727469/0x63747365`），之后读取 TACTICS/manager 关联对象和容器，访问 `[rax+0x148]`、`[rdi+0x440]` 等字段。现有片段显示 fourcc 分派、对象查找与状态处理；未发现闭合的 OI enum→乘数→match event 消费链，也未还原阈值/浮点表。故其 AI 赛前选择语义仍未证明。

### 3. advice RTTI / vtable

本轮 `vtable` 输出：

- `.?AVADD_PRESSING_TRIGGER_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION@backroom_advice_tactical_topics@@` → TD `0x585DB90`、vtable `0x50F5128`；专用虚函数之一 `0x3C1B990`。
- `.?AVASSISTANT_OPPOSITION_INSTRUCTIONS_FLAG_AS_TACTIC_CHANGE@simatch@@` → TD `0x5869E90`、vtable `0x52B5248`；虚函数 `0x46E4500, 0x46E4420, 0x46E44B0, 0x46E43F0, 0x46E44E0`。

两类 RTTI 指向建议对象与战术变化事件，不是直接的比赛计算证据。

### 4. 已知入口锚点的误用排除

`0x4C28620` pdata 是仅 `0x32` 字节的包装：调整 `this` 指针、调用 `0x4C28270`，可选释放 `0x68` 字节对象并返回；不是可见的 AI 策略函数。

从 `0x34FA25` 或 `0x35E646` 作为反汇编起点时，工具先给出所在函数范围，指定 RVA 并不保证该位置是函数入口；应按 pdata 函数入口分析。`0x34FA25` 位于 `0x34ED80..0x34FBA9` 函数内部，`0x35E646` 位于 `0x35D890..0x35FDB8` 内。其指令片段不足以确认所需语义，本轮不把它们当作已定位算法入口。

## 目标逐项结论

| 目标 | 结论 | 缺口 |
|---|---|---|
| Marking / pressing trigger / tackling / weak foot OI 消费函数 | 未定位 | 从 OI 设置字段追至 match player/event 运算点；证明字段映射 |
| OI 乘数及犯规/牌/防线代价 | 未恢复 | 精确指令、常数、分支、叠加顺序与原生对照输出 |
| AI 赛前选阵/心态/战术调整 | 未定位 | 确定决策入口及其调用链，区分加载/序列化与真实选择 |
| AI 是否针对玩家阵型 counter，或依据声望/赔率等 | 无证据判定 | 需识别输入特征与输出动作；控制变量实验不能替代代码证明 |
| native backtest | 未执行 | 无原生输出/只读样本 corpus；无 MAE、最大误差、命中率 |

## 可执行还原与验证状态

`reimpl_oi_ai_counter.py` 仅提供 fail-closed API。公式未知时调用将抛 `FormulaNotRecovered`，避免把 ILLUSTRATIVE 或猜测公式伪装为 1:1 还原。验证脚本检查 fail-closed 行为，但这只是完整性检查，不等于反汇编或引擎公式通过。结果 `native_samples=0`，误差指标为 `null`，`all_pass=false`。

## 下一步闭环路线

1. 从 `PLAYER_INSTRUCTIONS_MANAGER` 对具体球员 PI 数据结构的读写字段追踪到 match 内球员对象/决策事件，再在每个字段写入/读取点确认实际 enum 和索引。
2. 对 `MATCH_PLAYER`、比赛事件/指令 lookup 的真实消费者逐一做 `xref-call`/`xref-data`，获取至少 3–5 层调用证据；识别浮点 load/mul/add、跳转表及 `.rdata` 数值表。
3. 针对 `TACTICS_MANAGER` 的配置加载函数与 manager AI 执行函数分离：解析被调用对象的 vtable/调用目标，并确认调用周期（赛前/比赛内）和 AI 所属队伍。
4. 建立只读样本对应关系（设置前后同一比赛/球员/事件输出），使用至少 5000 个原生可用样本或全部可用样本，逐轮检查离群点后再报告 MAE、最大误差和命中率。当前没有执行该步骤。

## 交付物

- `REPORT.md`
- `reimpl_oi_ai_counter.py`
- `verify_oi_ai_counter.py`
- `verify_result.json`
- `DONE.md`
