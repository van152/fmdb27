# T37 — PPM 互斥表、学习/遗忘与比赛消费者

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 结论 / 状态：未闭环（`all_pass=false`）

本轨道复用了 T36 已取得的只读资料，未重新 attach 游戏进程，也未写内存、扫描/转储整个进程或覆盖存档。将全量历史快照 32,886 条玩家记录离线重新读取并计算 64 位边际计数、全体非对角位共现矩阵，以及静态 40 条 mask pair 在所有玩家上的原始相交命中数。结果确认旧“12/13 互斥”假设至少有 11 条共现反例；不能把“14/15 未共现”当作证明。比赛引擎消费者的对象类型/行为权重、全部互斥关系和学习/遗忘成功概率仍无闭环证据，故未宣称完成复刻。

## 证据范围与采样

- Build：FM27 Steam `26797085`；历史只读快照，游戏日期 `2027-d312`。
- 快照玩家数组：`32,886` 项；本轨道 verifier 对所有 32,886 项进行离线 u64 读取，非抽样。字段位置沿用 T36 经验证读取法：`players_sample.bin` 中 `bin_offset + 0x348 + shift`，little-endian `Q`。
- 统计结果可复现于 `verify_result.json`，包括 64 项 bit count、所有非零二元共现项，以及静态表每条 mask pair 的相交球员数。
- 误差指标 MAE / 最大误差 / 命中率：**N/A**。无行为标签、事件对应关系或可预测数值输出，不能伪造预测误差。本次是全体快照的描述统计，不是训练概率模型的回测。

## 可证实的静态结论（沿用 T36 精确 RVA）

- `game_plugin.dll` `.xtext` 中对立即数位移 `0x348` 的候选函数扫描：888 个 pdata 函数、1,529,365 条候选解码指令，1,160 个排除栈基址后的非栈 `disp=0x348` 命中。**它们不是 1,160 个已确认 PPM 消费点**：例如 `[reg+0x348]` 也可能是 vtable slot；尚缺对象类型和调用语义归因。
- PPM/训练 RTTI 中识别 `OWN_PLAYER_LEARN_PPM`、`OWN_PLAYER_UNLEARN_PPM`、`PLAYER_TRAINING_PREFERRED_MOVE_ACTION` 等类型。`OWN_PLAYER_LEARN_PPM` vfunc `0x03E2C270` 取动作 `+0x74` 的 ID，构造 one-hot 并检查 resolved object `+0xA0` mask；之后遍历 RVA `0x04F1BD50` 的 16-byte 记录，走至 `0x01660E00` 比较 `0xFC18`。静态调用链可见 `0x03E2C270 → 0x00B8FD20 → 0x04C35160`，末端另有 `0x01660E00`。返回码的上层业务语义、概率和玩家训练状态更新尚未闭合。
- unlearn gate `0x03E2C390` 同样按 `+0x74` 动作 ID 与 `+0xA0` mask 执行位测试，形成返回码 1/2；没有发现可证实年龄/人格/教练成功率公式。
- RVA `0x04F1BD50` 有 40 条原始 `(mask_a,mask_b)` 记录。`0x01659FA0` 等路径引用该表并有 PRNG 状态更新（乘数 `0x5851F42D4C957F2D`）和随机阈值，但缺 caller 证明它是训练 learn 成功率逻辑；40 条 pair 的语义也未证实为对称互斥表。

## 实测共现核验

历史全量快照的两个重点二元计数：

| 位 | 共现球员数 | 判断 |
|---|---:|---|
| 12 与 13 | 11 | 直接否定“全库互斥”主张；标签本身也只是前序报告待验证声明 |
| 14 与 15 | 0 | 此快照未证伪，不代表互斥已证明 |

其余完整共现表与每条原始静态 pair 的交集数量写入 `verify_result.json`。pair 命中只表示一个 mask 同时与记录的两个原始 qword 有交集，不赋予 mutex 语义。

## 本轨道交付 / 复现

- `reimpl_ppm_mutex_consumers.py`：保守 u64 读取、原始 pair predicate、共现矩阵计算；明确不将原始 predicate 命名为 mutex。
- `verify_ppm_mutex_consumers.py`：离线重算全量样本并写结果；依赖 T36 原始快照/静态证据，不连接游戏进程。
- `verify_result.json`：包含 `all_pass`、逐项 checks、population metrics 和未闭环状态。已通过快照范围/行数、64-bit 解码及 40 条表一致性检查；`consumer_and_probability_complete=false`，总体 `all_pass=false` 是有意且符合证据的结果。
- 运行：`python tracks/t37_ppm_mutex_consumers/out/verify_ppm_mutex_consumers.py`（返回码 1 表示存在未完成 check，而不是文件或样本读取错误）。

## 明确未解决

1. 无法从 1,160 个偏移候选中辨认所有真正的 `player+0x348` 读写点；无完整写入/训练器状态链和对象类型归类。
2. 未归属比赛传球、射门、盘带、跑位、防守、定位球、门将等决策中的 PPM 条件分支及权重变化，调用深度 3–5 的完整行为链未取得。
3. 40 条表未被证明等于完整 mutex matrix；未证明每条记录的方向、拒绝/允许语义及是否存在其他规则表。
4. 学习和遗忘的随机概率、年龄/人格/教练/训练影响公式未闭环；随机生成器分支阈值不冒充学习公式。
5. 快照来自前序只读采集，不是当前实时状态；除非有带语义标签的事件观察，位掩码共现只能用于反例筛查，不能单独证实游戏规则。
