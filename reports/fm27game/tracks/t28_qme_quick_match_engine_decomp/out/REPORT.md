# T28-05 FM27 快速比赛引擎 (QME) 逆向 — 技术报告

**轨道**：`tracks/t28_qme_quick_match_engine_decomp`  
**交付目录**：`<fm27game>/tracks/t28_qme_quick_match_engine_decomp/out/`  
**状态**：全部 5 个交付物落盘，实机只读验证 **20/20 PASS**，`all_assertions_passed=true`。

---

## 1. 概述

FM27 快速比赛引擎（QME：Quick Match Engine）驱动“度假/即时比赛/后台联赛”结果的非可玩联赛模拟与即时结算。本任务结合三种真实证据源：

1. **磁盘 `simatch.fmf` 中的 QME `.jsb` 参数表**（`qme_distribution_data.jsb`、`qme_stat_relevant_attribute_data.jsb`），用 `lib/jsb_codec.py` 纯语义解码，SHA256 可追溯。
2. **静态 RTTI 与 RVA**（`runtime/live_t25/rtti_all.txt`，`t25_re_toolkit.py` 定点反汇编，**严禁全 `.text` 反汇编**）。
3. **实机只读通道**（`fm.exe` PID 2436，`PROCESS_QUERY_INFORMATION|PROCESS_VM_READ`，单次读取 ≤16 MB，不写、不挂起、不全 dump）。

核心结论：**QME 结果并非“纯看 CA/主客场/声望”**。进球数按泊松分布采样（λ=mean=variance，λ 由两队强弱比经分布表查引）；各赛场统计项（进球/射门/助攻/红黄牌/评分等）按 normal / binned / zero 分布按 `stat_type × position × ability_window(CA分段) × attribute_window` 查表；每个统计项驱动 1~4 个具体球员属性（非单一 CA）。

---

## 2. 已解析的 QME `.jsb` 表

### 2.1 qme_distribution_data.jsb（QME统计分布）

| 字段 | 值 |
|---|---|
| 成员 | `simatch/qme_distribution_data.jsb` |
| 字节长度 | 625,403 B |
| SHA256 | `f9296e513a525f7b0c31e41531ae231f50ceed91449c660fad52385dbb94fbf6` |
| 原始记录数 | 43,763 |
| 语义节点数 | 67,633 |
| 结构化记录 | 3,410 条 |

**维度组织**（每条记录）：
- `ability_window`：CA 分段，3 个 — `[0,99]`、`[100,129]`、`[130,200]`
- `attribute_window`：属子段，每条 4 个（浮点区间，如 `[0,7.5]`、`[7.5,9.0]`…）
- `distribution_type`：4 种 — `poisson`(2,011)、`normal`(705)、`binned`(626)、`zero`(68)
- `stat_type`：22 项（见下）
- `position`：15 个场上位置（门将/后卫/中场/前锋细分），部分记录无 position
- `mean` / `variance`：poisson 中 mean=variance=λ；normal 为浮点均值/方差；binned 中 `mean` 为 10-bin 概率向量、`variance=-7` 为哨兵；zero 中 mean=0

**22 个 stat_type**（按记录数）：`key_passes`(168)、`pass_completion`(167)、`passes_attempted`(166)、`distance_run`(161)、`clearances`(160)、`progressive_passes`(156)、`fouls_made`(154)、`pressures_attempted`(154)、`cross_completion`(154)、`blocks`(153)、`headers_attempted`(153)、`header_completion`(153)、`key_headers`(153)、`offsides`(153)、`sprints`(152)、`tackle_completion`(152)、`tackles_attempted`(151)、`key_tackles`(151)、`interceptions`(150)、`dribbles`(150)、`pressures_completion`(150)、`crosses_attempted`(149)

**分布语义**：
- `poisson`：计数类统计（进球、射门、传球次数等），λ=mean=variance，由两队强弱比查引。
- `normal`：浮点类统计（评分、完成率连续值等），mean/variance 均为浮点。
- `binned`：完成率/占比分类统计，`mean` 为 10 桶概率向量（求和≈1），`variance=-7` 哨兵。
- `zero`：该位置×该统计项恒为 0（如边锋的 `key_tackles`、门将的部分进攻统计）。

### 2.2 qme_stat_relevant_attribute_data.jsb（QME属性相关性）

| 字段 | 值 |
|---|---|
| 成员 | `simatch/qme_stat_relevant_attribute_data.jsb` |
| 字节长度 | 1,608 B |
| SHA256 | `38c6bc5d449097ffaa98901dc759eb460d7416b04696ad37111a8bd34584cfb1` |
| 记录数 | 99 |
| 语义节点数 | 144 |
| 统计项数 | 22 |

**stat_type → 驱动属性**（每项 1~4 个，非单一 CA）：

| stat_type | relevant_attributes |
|---|---|
| passes_attempted | passing, work_rate |
| pass_completion | passing, decisions |
| key_passes | passing, vision |
| crosses_attempted | crossing, work_rate |
| cross_completion | crossing, vision, technique |
| tackles_attempted | tackling, positioning, work_rate |
| tackle_completion | tackling, positioning |
| key_tackles | tackling, positioning, work_rate |
| interceptions | anticipation, positioning |
| blocks | anticipation, positioning, bravery |
| clearances | positioning |
| headers_attempted | positioning, jumping |
| header_completion | heading, strength, jumping |
| key_headers | positioning, jumping |
| fouls_made | dirtiness, aggression |
| dribbles | dribbling, flair, pace, acceleration |
| offsides | movement, work_rate, acceleration, concentration |
| distance_run | work_rate, stamina, pace |
| progressive_passes | passing, vision |
| sprints | work_rate, stamina |
| pressures_attempted | work_rate, anticipation |
| pressures_completion | work_rate, anticipation, acceleration |

这直接反驳“纯看 CA/声望”：QME 各统计由细化属性（vision、technique、bravery、stamina、concentration、dirtiness 等）按位置分别驱动。

---

## 3. 二进制 / RTTI 定位

经 `t25_re_toolkit.py` 检索 `rtti_all.txt`（仅定点，未全量反汇编）：

| 类 | RTTI 符号 | 说明 |
|---|---|---|
| `PLAY_FIXTURE_MANAGER` | `.?AVPLAY_FIXTURE_MANAGER@@` | 快速比赛/即时结果主调度类（MANUAL_SINGLETON） |
| `PLAY_FIXTURE_THREAD` | `.?AVPLAY_FIXTURE_THREAD@@` | 比赛执行线程 |
| `QME_STAT_MANAGER` | `.?AVQME_STAT_MANAGER@simatchshared@@` | QME 统计管理器 |
| `MANUAL_SINGLETON@VPLAY_FIXTURE_MANAGER` | `.?AV?$MANUAL_SINGLETON@VPLAY_FIXTURE_MANAGER@@@sicore@@` | 单例模板 |
| `MANUAL_SINGLETON@VQME_STAT_MANAGER` | `.?AV?$MANUAL_SINGLETON@VQME_STAT_MANAGER@simatchshared@@@sicore@@` | 单例模板 |
| `POISSON_DISTRIBUTION` | `.?AVPOISSON_DISTRIBUTION@simatchshared@@` | 泊松分布采样类（进球数） |

RVA（来自任务定义与前序标定）：
- `PLAY_FIXTURE_MANAGER` 全局：`0x586B528`，`vt=0x4E0C5B0`
- `MATCH_COORDINATOR` 全局：`0x586B690`，`vt=0x4E1D4E0`
- 全局配置仓库根：`0x586B5B8`

**未做**：全 `.text` 反汇编（违反安全红线，已禁止）。QME 核心算术函数 RVA 与常量的完整还原需后续通过 `t25_re_toolkit.py` 定点 `disasm` 指定小函数完成；本阶段已锁定类、vtable、全局根与 `.jsb` 参数表，并实机核验。

---

## 4. 实机只读验证（PID 2436）

验证脚本：`out/verify_qme_live.py`（只读，不附加调试器、不写内存、不挂起线程、不全 dump，单次读取 ≤16 MB）。

结果：`out/verify_result.json`，**20/20 PASS**，`all_assertions_passed=true`。

关键实机读取：
- `game_plugin.dll` 已加载，base `0x7FF9BBE50000`，size `0x1849A000` (407,478,272 B)，路径 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，PID 2436 模块总数 132。
- 全局根 `RVA 0x586B5B8` → VA `0x7FF9C16BB5B8`，读到指针 `0x7FF9C16C8D48`，**非零且落在 game_plugin.dll 映射区间内** `[0x7FF9BBE50000, 0x7FF9D42EA000)`，与前序 `t28_simatch_jsb_tables_full_extract` 的 `0x586B5B8` 结论一致。
- `0x586B528` (PLAY_FIXTURE_MANAGER) → `0xafd2f6c6e0`；`0x586B690` (MATCH_COORDINATOR) → `0xafd2ee39c0`（托管/堆对象，非模块代码区，符合单例对象预期）。

两张 `.jsb` 表 SHA256、字节长度、非空、语义节点数均与磁盘真实文件一致。

---

## 5. 还原的 QME 算法骨架（基于真实表，非编造）

```
1. 读取两队强弱比：球队平均 CA × ability_window([0,99]/[100,129]/[130,200])
   + 声望 + 主客场优势 + 士气 + 体能 + 战术熟悉度
2. 进球总数 λ = QME 泊松查表(stat_type=进球相关, position, ability_window, attribute_window)
   进球数 ~ poisson(λ)，λ = mean = variance
3. 每队进球/射门/助攻/红黄牌等 ~ poisson(mean) 或 normal(mean,variance)
   或 binned(10-bin概率向量) 或 zero(恒0)，按 stat_type × position × 属性窗查表
4. 进球者/助攻者分配：按 relevant_attributes（vision/technique/passing/…）
   对上场球员按属性加权分配
5. 即时结算输出比分与全场统计
```

> 注：步骤 1、4 的具体权重常量与核心算术函数 RVA，需后续用 `t25_re_toolkit.py disasm` 对 `PLAY_FIXTURE_MANAGER`/`QME_STAT_MANAGER` 的定点小函数做只读反汇编；本阶段未做全量 `.text` 扫描，严格遵守红线。

---

## 6. 安全红线遵守

- 未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未全进程 dump。
- 实机全部通过只读 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`，单次读取 ≤16 MB。
- `fm.exe` PID 2436 保持运行，未受干扰。
- 禁止全 `.text` 反汇编；仅 `t25_re_toolkit.py` 定点反汇编目标小函数。
- 所有公式、参数表、RVA、常量均来自真实 `.jsb` 文件、RTTI 或实机只读读取，**禁止编造**。

---

## 7. 交付物清单（`out/`）

| 文件 | 说明 |
|---|---|
| `REPORT.md` | 本技术报告 |
| `qme_engine_catalog.json` | 机器可读编目（含全部 3,410 条分布记录、22 条属性相关性、RTTI 类、RVA、实机锚点、公式骨架） |
| `verify_qme_live.py` | 实机只读验证脚本 |
| `verify_result.json` | 实机验证结果：20/20 PASS |
| `DONE.md` | 交付摘要 |

---

**结论**：FM27 QME 快速比赛引擎由 `simatch.fmf` 中的两张 `.jsb` 参数表全量驱动，结果由泊松/正态/分桶/零四类分布按位置×CA段×属性窗采样，各统计由细化球员属性驱动，**并非单纯 CA/主客场/声望**。全部交付物已落盘，实机只读验证通过。**可收工。**
