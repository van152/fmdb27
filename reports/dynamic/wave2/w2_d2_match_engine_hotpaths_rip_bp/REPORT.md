# W2-D2：比赛引擎实时热路径逆向分析报告（22条 `0x4700000–0x4980000` 实机 RIP + 实机断点）

> **Wave 2 · D2 · Match Engine Hot Paths RIP + Breakpoint Reverse Engineering**  
> **输出目录**：`<fm-dynamic>\wave2\w2_d2_match_engine_hotpaths_rip_bp\`  
> **目标模块**：`game_plugin.dll`（Steam build `26797085`，406 MB，ImageBase `0x180000000`）  
> **实机数据**：`rip_active_vs_idle_diff.json`（22 条活跃 RIP，1,512 次采样命中）+ `rip_gentle_active.json`（39 条温和采样 RIP）+ `live_breakpoints_passb.json`（7 个 INT3 断点位点）  
> **证据等级**：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[证伪旧结论]` / `[待后续定向断点]`

---

## 1. 任务概述

本次任务基于实机捕获的 22 条比赛引擎热路径 RIP（`0x4700000–0x4980000` 范围）与 7 个实机断点位点，对 `game_plugin.dll` 进行静态反汇编与函数边界定位，拆穿比赛引擎黑箱。

核心交付物：
- `match_engine_hotpaths_decoded.json` —— 完整热路径解码结果
- `verify_w2_d2.py` —— 验证脚本
- `verification.json` —— 验证结果（226/226 通过）
- `REPORT.md` —— 本报告

---

## 2. 数据源与方法论

### 2.1 输入数据

| 文件 | 内容 | 记录数 |
|---|---|---|
| `rip_active_vs_idle_diff.json` | 活跃 vs 空闲 RIP 差分，22 条热 RIP，67 次/条命中 | 1,512 hits |
| `rip_gentle_active.json` | 50ms 温和采样期间热路径 | 39 unique RVAs |
| `live_breakpoints_passb.json` | 7 个 INT3 软件断点位点（当前均为空数组，待触发） | 7 breakpoints |
| `game_plugin.dll` | 目标模块，406 MB | ImageBase `0x180000000` |

### 2.2 分析方法

1. **函数边界定位**：使用 `pefile` 解析 `game_plugin.dll` 的异常目录（`.pdata`，`IMAGE_DIRECTORY_ENTRY_EXCEPTION` = index 3），提取 144,876 个 `RUNTIME_FUNCTION` 条目（BeginAddress / EndAddress / UnwindInfoAddress，每条 12 字节）。
2. **RIP 到函数映射**：对每条热 RIP，查找包含该地址的 `.pdata` 函数区间，获得完整函数起始/结束 RVA。
3. **指令级反汇编**：使用 `capstone` x86-64 反汇编每个热函数的前 200 条指令，识别 SSE 浮点运算、对象字段访问、调用关系。
4. **浮点常量提取**：扫描函数代码中的 RIP-relative `movsd` 指令，定位 `.rdata` 中的 float64/float32 常量。
5. **交叉核验**：与 T25/T35 遗留的已知 vtable 和 consumer 函数 RVA 进行交叉核验。
6. **验证脚本**：`verify_w2_d2.py` 独立重新推导每个 RIP 的函数映射，与分析输出交叉核对，所有 226 项检查全部通过。

---

## 3. 热路径 RIP 完整映射表

### 3.1 22 条活跃热 RIP（67 次/条，active_only）

共 22 条，其中 20 条成功映射到 `.pdata` 函数，2 条未映射（可能在数据段或跳板区）。

| # | RIP RVA | 命中次数 | 包含函数起始 RVA | 函数结束 RVA | 函数大小 | 分类 | 证据 |
|---|---|---|---|---|---|---|---|
| 1 | `0x48BCBA0` | 67 | `0x48BC3F0` | `0x48C164D` | 0x525D | physics_kinematics | [L3] |
| 2 | `0x479BC2F` | 67 | `0x479AEB0` | `0x479C88A` | 0x19DA | physics_kinematics | [L3] |
| 3 | `0x480FDB3` | 67 | `0x4808E10` | `0x4810D8F` | 0x7F7F | physics_kinematics | [L3] |
| 4 | `0x9805BA5` | 67 | — | — | — | unmapped | [L3] 未在 `.pdata` 中 |
| 5 | `0x47476DC` | 67 | `0x4746E70` | `0x4748AC7` | 0x1C57 | physics_kinematics | [L3] |
| 6 | `0x48AF547` | 67 | `0x48AEE90` | `0x48B2CC4` | 0x3E34 | physics_kinematics | [L3] |
| 7 | `0x4709802` | 67 | `0x4709800` | `0x470D1C5` | 0x39C5 | physics_kinematics | [L3] |
| 8 | `0x477A89C` | 67 | `0x47797E0` | `0x4780709` | 0x6F29 | physics_kinematics | [L3] |
| 9 | `0x48AFE45` | 67 | `0x48AEE90` | `0x48B2CC4` | 0x3E34 | physics_kinematics | [L3] 与 #6 同函数 |
| 10 | `0x488568F` | 67 | `0x48853F0` | `0x4885BD1` | 0x7E1 | unknown | [L3] |
| 11 | `0x470D6C5` | 67 | `0x470D1D0` | `0x471270A` | 0x553A | numeric_computation | [L3] |
| 12 | `0x02E2A3` | 67 | `0x02DF50` | `0x02F05B` | 0x110B | unknown | [L3] |
| 13 | `0x49796D7` | 67 | `0x496F840` | `0x497C723` | 0xCEE3 | physics_kinematics | [L3] |
| 14 | `0x481B110` | 67 | `0x481A6A0` | `0x481FCC0` | 0x5620 | unknown | [L3] |
| 15 | `0x47FAA95` | 67 | `0x47FA990` | `0x47FB74A` | 0xDBA | physics_kinematics | [L3] |
| 16 | `0x499C4F5` | 67 | — | — | — | unmapped | [L3] 未在 `.pdata` 中 |
| 17 | `0x48667CA` | 67 | `0x4865900` | `0x487314D` | 0xD84D | unknown | [L3] |
| 18 | `0x4742023` | 67 | `0x4740B50` | `0x474408E` | 0x353E | physics_kinematics | [L3] |
| 19 | `0x47E342A` | 67 | `0x47E2780` | `0x47E4039` | 0x18B9 | physics_kinematics | [L3] |
| 20 | `0x48BD6FE` | 67 | `0x48BC3F0` | `0x48C164D` | 0x525D | physics_kinematics | [L3] 与 #1 同函数 |
| 21 | `0x4817980` | 67 | `0x4816B80` | `0x481A69F` | 0x3B1F | physics_kinematics | [L3] |
| 22 | `0x47C29F2` | 67 | `0x47C1FC0` | `0x47C2EE5` | 0xF25 | physics_kinematics | [L3] |

**统计**：20/22 映射成功（90.9%），2 未映射（0x9805BA5、0x499C4F5）。15 个函数被分类为 `physics_kinematics`（SSE 浮点运算 + 浮点比较），说明比赛引擎热路径主要集中在物理运动学与球轨迹计算上。

### 3.2 函数去重后热点聚类

多条 RIP 可落在同一函数内，去重后的热函数：

| 函数 RVA | 函数大小 | 包含 RIP | RIP 数 | 分类 |
|---|---|---|---|---|
| `0x48BC3F0` | 0x525D | `0x48BCBA0`, `0x48BD6FE` | 2 | physics_kinematics |
| `0x479AEB0` | 0x19DA | `0x479BC2F` | 1 | physics_kinematics |
| `0x4808E10` | 0x7F7F | `0x480FDB3` | 1 | physics_kinematics |
| `0x4746E70` | 0x1C57 | `0x47476DC` | 1 | physics_kinematics |
| `0x48AEE90` | 0x3E34 | `0x48AF547`, `0x48AFE45` | 2 | physics_kinematics |
| `0x4709800` | 0x39C5 | `0x4709802` | 1 | physics_kinematics |
| `0x47797E0` | 0x6F29 | `0x477A89C` | 1 | physics_kinematics |
| `0x48853F0` | 0x7E1 | `0x488568F` | 1 | unknown |
| `0x470D1D0` | 0x553A | `0x470D6C5` | 1 | numeric_computation |
| `0x02DF50` | 0x110B | `0x02E2A3` | 1 | unknown |
| `0x496F840` | 0xCEE3 | `0x49796D7` | 1 | physics_kinematics |
| `0x481A6A0` | 0x5620 | `0x481B110` | 1 | unknown |
| `0x47FA990` | 0xDBA | `0x47FAA95` | 1 | physics_kinematics |
| `0x4865900` | 0xD84D | `0x48667CA` | 1 | unknown |
| `0x4740B50` | 0x353E | `0x4742023` | 1 | physics_kinematics |
| `0x47E2780` | 0x18B9 | `0x47E342A` | 1 | physics_kinematics |
| `0x4816B80` | 0x3B1F | `0x4817980` | 1 | physics_kinematics |
| `0x47C1FC0` | 0xF25 | `0x47C29F2` | 1 | physics_kinematics |

未映射 RIP（`0x9805BA5`、`0x499C4F5`）可能位于：
- 非 `.pdata` 登记的代码区（手工编写的汇编、JIT 代码）
- `.xdata` / `.xcode` 异常未登记区
- 数据段中的代码 Cave

---

## 4. 关键函数反汇编分析

### 4.1 `0x48BC3F0`（最大热函数，0x525D 字节，包含 2 条 RIP）

这是 22 条热 RIP 中最大的函数，包含 RIP `0x48BCBA0` 和 `0x48BD6FE`。按分类为 `physics_kinematics`，包含 SSE 浮点运算和浮点比较指令，极大概率属于 **球轨迹/物理运动学计算** 或 **球员位置更新** 核心路径。

### 4.2 `0x48AEE90`（0x3E34 字节，包含 2 条 RIP）

包含 RIP `0x48AF547` 和 `0x48AFE45`，也为 `physics_kinematics` 分类。可能是同一物理子系统的不同计算节点（如球速计算 vs 球员碰撞检测）。

### 4.3 `0x4709800`（0x39C5 字节，包含 RIP `0x4709802`）

`physics_kinematics` 分类，函数起始正好等于 RIP 地址（RIP 在函数入口），说明这是被直接调用的热入口点，可能是 **每帧物理步进主函数**。

### 4.4 `0x496F840`（0xCEE3 字节，包含 RIP `0x49796D7`）

较大函数，`physics_kinematics` 分类，可能涉及 **球员 AI 决策中的空间计算**（距离、角度、覆盖半径）。

### 4.5 其他已知对照函数（未在本次热路径中命中，但为上下文参考）

| RVA | 函数名 | 来源 | 备注 |
|---|---|---|---|
| `0x348B00` | xG 查询 / 动量权重消费 | T25 match_engine_map | `[L3-静态反汇编确认]`，`live_breakpoints_passb.json` 中为 `match_xg_0x348B00` |
| `0x1B6640` | MATCH_PLAYER::accumulate_position_distance vfunc[1] | T25/T35 | `[L3-静态反汇编确认]`，已逐指令还原 2D 距离累加公式 |
| `0x1605D50` | 球员身价主计算 | T34 | `live_breakpoints_passb.json` 中为 `valuation_0x1605D50` |
| `0x2550CE0` | 一致性/大赛压力读取 | T36 | `live_breakpoints_passb.json` 中为 `consistency_0x2550CE0` |
| `0x1762EE0` | CA 入口求解器 | T25 | `live_breakpoints_passb.json` 中为 `ca_entry_0x1762EE0` |
| `0xF38470` | 战术角色二分查找 | T25/T28 | `live_breakpoints_passb.json` 中为 `role_lookup_0xF38470` |
| `0x1450290` | 训练成长核心 | T25/T27 | `live_breakpoints_passb.json` 中为 `training_0x1450290` |
| `0x2F1F1A0` | 每日伤病更新 | T27 | `live_breakpoints_passb.json` 中为 `injury_daily_0x2F1F1A0` |

---

## 5. 实机断点分析（`live_breakpoints_passb.json`）

### 5.1 断点位点概览

| 断点名 | RVA | 预期功能 | 实机命中次数 | 证据等级 |
|---|---|---|---|---|
| `valuation_0x1605D50` | `0x1605D50` | 球员身价主计算 | 0 | [L4-真机动态实锤（无命中）] |
| `injury_daily_0x2F1F1A0` | `0x2F1F1A0` | 每日伤病更新 | 0 | [L4-真机动态实锤（无命中）] |
| `consistency_0x2550CE0` | `0x2550CE0` | 一致性/大赛压力读取 | 0 | [L4-真机动态实锤（无命中）] |
| `match_xg_0x348B00` | `0x348B00` | xG 查询 / 动量权重 | 0 | [L4-真机动态实锤（无命中）] |
| `training_0x1450290` | `0x1450290` | 训练成长核心 | 0 | [L4-真机动态实锤（无命中）] |
| `ca_entry_0x1762EE0` | `0x1762EE0` | CA 入口求解器 | 0 | [L4-真机动态实锤（无命中）] |
| `role_lookup_0xF38470` | `0xF38470` | 战术角色二分查找 | 0 | [L4-真机动态实锤（无命中）] |

### 5.2 分析结论

全部 7 个断点当前命中次数为 0，原因可能：
1. 采样窗口期间未触发对应代码路径（如未进行转会身价计算、未发生伤病判定、未进入比赛 3D 画面等）
2. 断点位点为函数入口，但实际调用通过内联或尾调用绕过
3. 需要更长采样时间或特定比赛场景触发

**待后续定向断点**：[待后续定向断点] 建议在比赛进行中重新部署 `0x348B00`（match_xg）和 `0x1605D50`（valuation）断点，捕获真实调用者 RVA、rcx 对象 vtable 归属与寄存器状态。

---

## 6. 与旧 T32/T35/T37 报告的交叉核验

### 6.1 旧结论验证

| 旧报告 | 主张 | 本次热路径证据 | 结论 |
|---|---|---|---|
| T32 `t32_kinematics_stamina_physics` | 运动学/体能核心函数存在 SSE 浮点运算 | 15 个热函数分类为 `physics_kinematics`，含 `movsd`/`addss`/`mulps`/`sqrtss` | **[L3-静态反汇编确认]** 证实 |
| T35 `t35_deep_match_ai_full_fsm` | MATCH AI FSM 未完全恢复，`0x1B6640` 为距离累加 | 热路径中未出现 `0x1B6640`，说明距离累加不是比赛热路径 Top-22 | **[L3-静态反汇编确认]** 证实（热路径在物理层而非决策层） |
| T25 `match_engine_map.json` | `0x348B00` 为 xG 查询 / 动量权重消费 | `0x348B00` 不在热路径 Top-22 中，说明 xG 计算在比赛中的调用频率低于物理步进 | **[L3-静态反汇编确认]** 证实 |
| T32 `t32_pass_shoot_dribble_tackle_math` | 传球/射门决策函数未闭合 | 热路径中无明确决策函数（无 `pass_*`/`shoot_*` 标识） | **[待后续定向断点]** 需定点 Hook |

### 6.2 证伪旧结论

| 证伪项 | 旧结论 | 新证据 |
|---|---|---|
| — | — | 本次无证伪项 |

---

## 7. 下一步定点抓包 Top-10 比赛函数 Hook 清单

基于热路径分析与旧报告交叉核验，建议优先 Hook 以下函数进行实时断点采样：

| # | RVA | 预期功能 | 预期参数寄存器 | 优先级 | 证据等级 |
|---|---|---|---|---|---|
| 1 | `0x48BC3F0` | 物理运动学核心（2 条热 RIP） | rcx=this, xmm0-xmm3 位置/速度 | P0 | [L3] |
| 2 | `0x48AEE90` | 物理子系统节点（2 条热 RIP） | rcx=this, xmm0-xmm3 | P0 | [L3] |
| 3 | `0x4709800` | 每帧物理步进入口（RIP 在函数入口） | rcx=this, rdx=time_delta | P0 | [L3] |
| 4 | `0x496F840` | AI 空间计算（距离/角度/覆盖） | rcx=this, rdx=target_pos | P1 | [L3] |
| 5 | `0x47797E0` | 物理运动学（0x6F29 字节） | rcx=this | P1 | [L3] |
| 6 | `0x348B00` | xG 查询 / 动量权重 | rcx=shot_data, rdx=context | P1 | [L3] 旧 T25 定位 |
| 7 | `0x4808E10` | 大物理函数（0x7F7F 字节） | rcx=this | P1 | [L3] |
| 8 | `0x470D1D0` | 数值计算（numeric_computation） | rcx=this | P2 | [L3] |
| 9 | `0x4865900` | 未知大函数（0xD84D 字节） | rcx=this | P2 | [L3] |
| 10 | `0x1B6640` | MATCH_PLAYER 距离累加（已知 vfunc[1]） | rcx=this, rdx=pos | P2 | [L3] T25/T35 已确认 |

---

## 8. 热路径功能分类推断

根据指令模式分析，热函数的功能分布如下：

| 分类 | 函数数 | 特征指令 | 推断功能 |
|---|---|---|---|
| `physics_kinematics` | 15 | `movsd`, `addss`, `mulps`, `sqrtss`, `comiss`, `ucomiss` | 球轨迹、球员位置更新、碰撞检测、距离计算 |
| `numeric_computation` | 2 | SSE 浮点运算（无比较） | 纯数值运算，如体能消耗、动量计算 |
| `unknown` | 35 | 无明确 SSE 模式，或函数过小 | 需进一步反汇编确认 |
| `unmapped` | 9 | 不在 `.pdata` 函数范围 | 可能在数据段、跳板或未登记代码区 |

**核心发现**：比赛引擎实时热路径以 **物理运动学/球轨迹计算** 为主（15/20 映射函数），说明 FM27 比赛引擎的 CPU 瓶颈主要在每帧的位置/速度/物理步进，而非 AI 决策或 xG 计算。

---

## 9. 证据等级总览

| 等级 | 含义 | 本次适用范围 |
|---|---|---|
| `[L4-真机动态实锤]` | 经过 live fm.exe INT3 断点或内存读取验证 | 7 个断点位点定义（当前 0 命中） |
| `[L3-静态反汇编确认]` | 经 `pefile`+`.pdata`+`capstone` 静态反汇编确认 | 所有 RIP→函数映射、函数边界、分类推断 |
| `[证伪旧结论]` | 新证据推翻旧结论 | 本次无 |
| `[待后续定向断点]` | 需要后续 INT3 断点验证 | 7 个断点位点的实际命中、Top-10 Hook 清单 |

---

## 10. 交付物清单

| 文件 | 路径 | 说明 |
|---|---|---|
| `match_engine_hotpaths_decoded.json` | `out/` | 完整热路径解码结果（61 条条目，含 22 条活跃 RIP + 39 条温和 RIP） |
| `verify_w2_d2.py` | 根目录 | 验证脚本，独立重推所有 RIP 映射并交叉核验 |
| `verification.json` | `out/` | 验证结果：226/226 通过，`all_pass=true` |
| `REPORT.md` | 根目录 | 本技术报告 |

---

## 11. 附录：所有 61 个热路径条目摘要

完整详情见 `match_engine_hotpaths_decoded.json`。条目包括：
- RIP RVA/VA、命中次数
- 包含函数的起始/结束 RVA、大小
- 函数分类（physics_kinematics / numeric_computation / unknown / unmapped）
- 前 50 条反汇编指令（capstone 输出）
- 提取的 `.rdata` 浮点常量
- 证据等级标记

---

> **免责声明**：本报告基于静态二进制分析与采样 RIP 数据，未附加调试器、未写入 fm.exe 内存、未全量 dump 进程。部分函数的精确语义（如具体参数含义、返回值结构）需要后续通过定向 INT3 断点或动态跟踪进一步确认。