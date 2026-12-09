# FM27 深度训练 / 球员成长与衰退复现

## 结论

本交付集中整理此前对 FM27 build `26797085` 的静态反汇编与 PID `29412` 只读观测，并提供局部 native 算术实现和可运行的多赛季情景模型。**它不是完整 1:1 progression engine。** Match XP/Training XP 年龄分段、全训练乘数链、属性 CA 预算重分配与完整 CA/PA cap 仍未被证据闭合。本报告明确区分已证实机器逻辑、观察性不变量与未解业务语义，不以猜测填空。

`verify_progression_live.py --pid 29412` 使用此前已取得的 PID 29412 只读验证快照和导出的 80,803 条观测记录，校验文件、摘要、哈希和此前实机检查结果；依用户要求停止继续扫描，**本脚本不重新 attach PID、不读取进程内存、不重复球员扫描**。`verify_result.json: all_pass=true` 只表示这些证据/交付检查通过；`native_exact_1_to_1=false` 是实际完成度。

## 目标模块与函数

目标模块：`game_plugin.dll`，Steam build `26797085`。此前 PID 29412 实机记录：module base `0x7ff9bede0000`，存档日期 `2027-d305`。定点 listing 和跳表副本在本目录，无需重新反汇编。

| RVA | 已分析结论 | 尚缺内容 |
|---|---|---|
| `0x01450290` | 训练成长主函数完整 listing；属性/记录类型 dispatch；存在局部 float32 候选混合、比例与插值块；调用分数累加 helper | Match/Training XP 的年龄权重、训练/比赛贡献分离、完整调用参数业务含义、教练与设施链 |
| `0x016DB2A0` | 训练累计函数完整 listing | 累计字段和单位映射、所有输入对最终成长的完整因果链 |
| `0x037757A0` | 大器晚成 gate 部分已还原 | 含虚调用对象字段在完整调用链中的含义以及状态更新全流程 |
| `0x0166BF10` | 年龄里程碑/衰退函数完整 listing；已定位年龄换算和多个年龄阈值 | 完整输出字段语义、曲线积分与主模拟时间步闭环 |
| `0x03775D70` | progression core 完整 listing；可见 RCA solver、position weight、训练累计、设施及年龄 callee | 完整 CA 预算、PA cap、属性重分配、随机取整与衰退 integration |
| `0x017590D0` | CA/RCA 求解器 listing | 完整模式、边界和调用上下文的 1:1 复现 |
| `0x017581E0` / `0x0176DD40` | 权重构造与 69 项加权平均 listing；两个 progression-core 加权平均调用点传 flags=0 | 源表/角色选择及非零过滤 flag 组合 |

## 已证实逻辑与边界

### 训练与比赛经验

此前定点调查定位训练函数、训练累计入口、训练记录分支表和若干局部浮点操作，但**没有闭合 Match XP 与 Training XP 的年龄分段权重或它们的换算比例**。因此：

- `SeasonInput.training_weight`、`match_weight`、设施/教练乘数、injury multiplier 都是调用者显式提供的情景参数，不是 native 默认值。
- 训练配置文件里的课程名称、session 类别权重不能直接等同于 CA 属性权重。
- 本实现不从实机静态 CA/PA 分布拟合一个假装精确的经验权重。

训练成长跳表以实机读取目标整理于 `progression_jump_tables.json`：

- `0x04E537B4`：48 项，描述符 ID `0x2f3..0x322`，33 个不同目标。
- `0x04E535B4`：128 项，record ID `0x10..0x8f`，14 个不同目标；证据只支持 record/type dispatch，不能叫作年龄表。
- `0x04E53874`：代码上界为索引 `0..8`，实机表为 9 项、7 个不同目标。旧工作文件曾只记录 3 项，本交付已更正。

### 大器晚成

`0x037757A0` 的已知候选 gate 包括：球员 `+0x1ee` bit `0x200` 标志、`+0x1d6 == 0x76c`、`(+0x1d4 & 0x1ff) == 1`、三个被检查值之和至少 36、`PA - 5 > CA`、29/31 门槛分支，以及 `+0x1ee` bit `0x40` 的参与条件。部分条件依赖对象/vtable 读值；`late_bloomer_candidate()` 暴露已知输入并只返回候选，不直接修改对象或声称实现完整状态机。

### 年龄、衰老与 raw 转换

`0x0166BF10` listing 已落盘。已移植的整数转换为 `(x * 0x6667 + 0xCCCE) >> 17`，clamp `[1,20]`；此转换涉及对象年龄标志分支，不应概括成所有年龄数据的全局解释。反汇编可见 18/20/15/10 等比较门槛、`1.15 / 0.75 / -20 / 4` 等常量以及 goalkeeper 巅峰年龄约 30–31 的相关路径；这些常量存在并被引用并不等于年龄曲线输出语义已完整还原。模型没有伪造逐岁衰退表。

### CA、PA cap 与位置权重

此前全库只读扫描中，32,874 个有效球员均满足 `CA <= PA` 且 `PA > 0`。这是存档不变量，不足以推导 cap 的完整分段。

- progression core 调用 `0x017590D0` 求解 CA/RCA，并调用 `0x017581E0` 构造位置权重、`0x0176DD40` 聚合 69 个 signed-byte 值与权重。完整重分配、硬/软 cap、溢出处理和随机取整尚未闭合。
- 本实现中的 `_personality_cap()` 只保留过往 catalog 中的部分情景档位，文档明确标为未验证；它不是确认的 native PA cap。
- `native_position_weight_transforms(x)` 移植到的局部 float32 primitive 为 `x<=1 -> (x,x)`、`x>1 -> ((x*x+x)/2, x*x)`；角色/位置源表和其后的预算分配未移植。
- `native_weighted_average_69(..., filter_flags=0)` 复现 native 无过滤路径。三个过滤谓词的 69-entry 表已导出，但非零 flag 路由仍 fail-closed。

### 可执行的局部算术

`reimpl_full_progression_engine.py` 包含：

- `quantize_fractional_accumulator`：`0x0148AD70` 整数/百分点累加；`+0x18` 是以 double 保存的整数百分点，如 `34.0`，不是 `0.34`。
- `native_training_candidate_blend`：训练函数中一处带 flags 的 float32 候选混合；flag/register 业务名未解。
- `native_workload_ratio` / `native_linear_growth_mix`：一处分支内 ratio clamp 与线性插值；不等同完整教练工作量链。
- `native_weighted_average_69`：69 个 signed-byte 值与 float32 权重的无过滤加权均值；核心两处调用均传 flags=0。
- `native_position_weight_transforms`：位置权重的局部配对变换。
- `simulate_season(s)`：明确标注 `scenario_estimate_not_native_exact` 的情景模型。XP、教练/设施/伤病乘数由调用方输入，CA cap 使用非 native 情景约束。

## PID 29412 已有只读证据

这些是此前实际运行取得的数据，本轮仅从已有文件和导出物整理，没有重新扫描：

- build `26797085`、PID `29412`、`fm.exe`、module base `0x7ff9bede0000`、存档日期 `2027-d305`。
- 球员槽扫描 32,881；有效记录 32,874；32,874/32,874 满足 `CA<=PA` 且 `PA>0`；32,631 条有月度 delta。
- `PLAYER_PROGRESS_OBSERVATION` pool `0x0586FD18`：80,803 条在用记录、24B 槽；此前已导出 80,803 条到 `player_progress_observations_80803.jsonl`。
- 观测池记录类型和原始字段映射没有完全命名，因此这批导出还不是可监督的训练/比赛 XP 标签。

## 验证

运行：

```text
python tracks/t35_deep_training_progression_full_reimpl/out/verify_progression_live.py --pid 29412
```

该脚本不触碰进程，只核验既有 PID snapshot、导出记录数、静态 listing SHA-256、实现源代码哈希、训练跳表/谓词表及交付文件。PASS 不表示 native engine 已恢复；完整程度见 `progression_engine_catalog.json` 的 `unresolved` 和 `status`。

## 文件

- `reimpl_full_progression_engine.py`：证据边界清晰的 reference/scenario 实现。
- `progression_engine_catalog.json`：函数、已确认逻辑、PID 摘要和未解项目。
- `verify_progression_live.py`、`verify_result.json`：对先前只读 PID 29412 证据的离线完整性验证。
- `live_pid_29412_snapshot.json`：已完成 live verifier 摘要，不是新采集。
- `progression_engine_evidence.json`、`progression_jump_tables.json`、`weight_filter_predicates.json`：listing 哈希、调用边、跳表/过滤谓词证据。
- `player_progress_observations_80803.jsonl`、`player_progress_observations_summary.json`：此前导出的观测池数据。
- `t35_*.txt`：关键完整反汇编 listing 副本。
