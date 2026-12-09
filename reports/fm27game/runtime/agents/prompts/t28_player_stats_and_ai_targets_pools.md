# Track T28-01: FM27 球员赛季统计池（PLAYER_STATS / FULL_PLAYER_STATS_ARRAY）与 AI 引援目标池（TARGET_DATA）原始结构与算法逆向

你是 FM27 资深逆向工程师。前序 `t25_live_singletons_pools` 已发现三大体量最大的活跃业务对象池（合计 **433,231 个实机活跃对象**！）：
1. **`TARGET_DATA`** 池：`0x587EA90`（**151,811** 个实机对象 — AI 俱乐部引援/球探目标记录）
2. **`PLAYER_STATS`** 池：`0x58841E8`（**149,974** 个实机对象 — 球员赛季/赛事统计）
3. **`FULL_PLAYER_STATS_ARRAY`** 池：`0x588CD10`（**131,446** 个实机对象 — 完整扩展统计数组）

本任务目标：**结合静态反汇编（`game_plugin.dll` Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，完整解码这三大核心池的结构体布局、读写函数与业务逻辑：

## 核心任务清单
1. **`TARGET_DATA`（`0x587EA90`, 151,811 条）完整解码与 AI 引援目标评分逻辑**：
   - 通过 `xref-data 0x587ea90` 找到分配与读写 `TARGET_DATA` 的函数 RVA，解码完整槽结构（`slot_size`、俱乐部/球员指针或 ID、目标优先级/评分、位置需求、预算匹配标志）。
   - 反汇编至少 1–2 个 AI 目标打分/筛选函数，还原 AI 俱乐部评估引援目标的真实规则与常量。
2. **`PLAYER_STATS`（`0x58841E8`, 149,974 条）与 `FULL_PLAYER_STATS_ARRAY`（`0x588CD10`, 131,446 条）精确字段布局**：
   - 通过 `xref-data` 定位读写统计字段的函数，完整解码出场次数（首发/替补）、出场分钟、进球、助攻、黄牌/红牌、全场最佳（PoM）、累计评分与场均评分（Average Rating）、xG/关键传球/抢断等精确字段偏移。
   - 反汇编场均评分（Average Rating）或赛季状态（Form: 最近 5 场均值）的计算函数与最低出场门槛。
3. **实机只读验证脚本**：
   - 编写 `verify_stats_targets_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读抽样验证三大池各 500 条实机记录的 `slot_size`、`used_count` 与全部已解码字段的值域统计（如进球数、出场数、平均分分布），输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有字段偏移、RVA、公式、常量必须来自真实反汇编指令与实机只读验证，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_player_stats_and_ai_targets_pools\out\`）
1. `REPORT.md`
2. `stats_targets_catalog.json`
3. `verify_stats_targets_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
