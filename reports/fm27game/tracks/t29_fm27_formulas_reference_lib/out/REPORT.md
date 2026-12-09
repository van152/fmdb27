# FM27 已还原原始逻辑公式参考库 — T29-06 完整技术报告

**目标二进制**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
Steam build **26797085**，`SizeOfImage = 0x1849A000`（406,938,072 字节）
**实机进程**：`fm.exe` PID 2436，`game_plugin.dll` base `0x7FF9BBE50000`
**产物目录**：`<fm27game>\tracks\t29_fm27_formulas_reference_lib\out\`

---

## 0. 安全边界（全程遵守）

| 项目 | 实际做法 |
|---|---|
| 调试器 / 断点 / 挂起线程 | **未使用**。全程无 `DebugActiveProcess`、无 `NtSuspendThread`、无硬件/软件断点 |
| 内存写入 | **零写入**。所有句柄为 `PROCESS_VM_READ \| PROCESS_QUERY_INFORMATION` |
| 内存读取方式 | 仅 `scripts/t25_live_broker.py`：`FileLock` 串行化 + `Win32ProcessMemory(read_only=True)` |
| 单次读取上限 | 16 MB |
| 全内存 Dump | **未做**。没有 GB 级转储 |
| RAM 看门狗 | 每次连接前检查可用物理内存 ≥ 6 GB，不足即中止 |

静态分析全部基于对 DLL 镜像的离线读取（`petool.py` / capstone），与实机进程无关。

---

## 1. 概述

本 track 整合了 T25~T28 已通过真实反汇编与实机 PID 2436 验证的 FM27 原始游戏逻辑公式与 `.jsb` 权重表，产出一份干净、零猜测、可独立执行的 Python 参考引擎库：

| 交付物 | 路径 |
|---|---|
| `fm27_original_formulas.py` | `out/fm27_original_formulas.py` |
| `unified_formulas_catalog.json` | `out/unified_formulas_catalog.json` |
| `verify_formulas_lib_live.py` | `out/verify_formulas_lib_live.py` |
| `verify_result.json` | `out/verify_result.json` |
| `REPORT.md` | `out/REPORT.md` |
| `DONE.md` | `out/DONE.md` |

每个公式函数均在 docstring / RVA 注释中标注对应的 `game_plugin.dll` 相对虚地址，所有常量严格溯源到前序已验证目录，UNRESOLVED 项明确标记，绝不编造数值。

---

## 2. 已整合的已实证原始逻辑模块

| # | 模块 | RVA | 来源 | 状态 |
|---|---|---|---|---|
| 1 | CA / RCA 引擎（15×54 权重表 + 101 次阻尼不动点求解器） | `0x01762EE0` / `0x0175CC50` / `0x017590D0` / `0x017581E0` / `0x0175C030` | `t25_ca_rca_engine/out/weights_extracted.json` + `verify_rca_live.py` | ✅ VERIFIED |
| 2 | 俱乐部预算分配 | `0x1475350` | `t26_club_finances_ffp_board/out/finance_board_catalog.json` | ✅ VERIFIED |
| 3 | 赞助分季 | `0x143CAA0` | `t26_club_finances_ffp_board/out/finance_board_catalog.json` | ✅ VERIFIED |
| 4 | 董事会信心权重 | `0x21CBDD0` | `t26_club_finances_ffp_board/out/finance_board_catalog.json` | ✅ VERIFIED |
| 5 | 合同基础周薪上限 | `0x24136A0` | `t26_contract_agent_negotiation/out/DONE.md` | ✅ VERIFIED |
| 6 | 续约加薪 ×1.1f | `0x2413CA0` | `t26_contract_agent_negotiation/out/contract_agent_catalog.json` | ✅ VERIFIED |
| 7 | 身价滞后裁剪 | `0x1407F20` | `t27_transfer_value_0x1605d50_decomp/out/transfer_formula_catalog.json` | ✅ VERIFIED |
| 8 | 更衣室氛围 / 不满 | `0x154BF92` | `t26_promises_dynamics_hierarchy/out/dynamics_promises_catalog.json` | ✅ VERIFIED (表驱动) |
| 9 | 社交圈配对阈值 avg≥150 | `0x3E21DF0` | `t26_promises_dynamics_hierarchy/out/dynamics_promises_catalog.json` | ✅ VERIFIED |
| 10 | 75 项承诺理由枚举 | `0x4186590` | `t26_promises_dynamics_hierarchy/out/dynamics_promises_catalog.json` | ✅ VERIFIED (索引 44 未解) |
| 11 | 战术熟练度增减 | `0x3772130` | `t26_match_physics_jsb_setpieces/out/tactics_setpieces_catalog.json` | ✅ VERIFIED |
| 12 | 大器晚成触发器 | `0x037757A0` | `t27_progression_late_bloomer_decline/out/progression_catalog.json` | ✅ VERIFIED |
| 13 | `.jsb` player_ratings_data | JSB | `t28_simatch_jsb_tables_full_extract/out/jsb_match_tables_catalog.json` | TABLE_DRIVEN / UNRESOLVED_NATIVE |
| 14 | `.jsb` momentum_weightings_data | JSB | `t28_simatch_jsb_tables_full_extract/out/jsb_match_tables_catalog.json` | TABLE_DRIVEN / UNRESOLVED_NATIVE |
| 15 | `.jsb` weights.jsb 4×40 TSF 矩阵 | JSB | `t28_simatch_jsb_tables_full_extract/out/jsb_match_tables_catalog.json` + `t26_tsf_team_picker_weights_subs/out/tsf_weights_subs_catalog.json` | TABLE_DRIVEN / UNRESOLVED_NATIVE |
| 16 | 随机人 560 模板 + 15 位置 | `0x588CFD0` | `t28_newgen_template_560_and_dynamic_rep/out/newgen_template_catalog.json` | ✅ VERIFIED |

---

## 3. 核心公式逐节

### 3.1 CA / RCA 引擎（RVA 0x01762EE0 → 0x0175CC50 → 0x017590D0 → 0x017581E0 → 0x0175C030）

- `person69` = 69 字节块 @ player+0x150：15 位置评分 (1..20) + 54 属性字节 (1..100) @ 0x15F。
- `0x017581E0`：`out[15+a] += W[p][a] * (rating_p - 10) / 10`，累加所有 rating_p ≥ 10 的位置，SW 跳过。两足槽位取 signed max，≤0 时用 FALLBACK。
- `0x0175C030`：位置槽位惩罚 `f(mask, s) -> 0..100`，mask 由 rating ≥ 15 的位置位组成，s = Σ(rating-10)。
- `0x017590D0`：101 次阻尼不动点求解，目标 `target = f32(f32(e/20) + 6) * 5`，阻尼与早退逻辑逐行移植。
- `0x0175CC50` / `0x01762EE0`：遍历 POS_ORDER，跳过 SW，要求 rating ≥ 12，保留各位置 `ca_for_position` 的最大值。
- 权重表：15×54 int8，@ 全局 `std::vector<Record*>` RVA `0x05882A50`，record+0x17 int8[54]。SW 无有效指针。

### 3.2 俱乐部财务（RVA 0x1475350 / 0x143CAA0 / 0x21CBDD0）

- 预算费率随球队声望分段：>7250→0.375, >6250→0.225, >5750→0.275, >5250→0.175, >3751→0.075, >=3251→0.025, low→0.0075。
- `conversion_ratio = trunc(32.0 / rate)`。
- `base = (3*n*n + 750)*rep - \|balance\| + 1,000,000`，再 `min(base, rep*rep + 1,500,000)`，rep clamp 1..1999。
- `transfer_budget += trunc((base + adjustment) * 0.75)`。
- 赞助分季：`seasons = clamp(1 + (days>=331), 1, 30)`，`per_season = total / seasons`。
- 董事会信心：`w = (rating-1)*0.55/19 + 0.05`，`score = trunc(A*w) + trunc(B*(1-w))`，clamp [1,1000]；`aggregate = trunc(avg1*0.6) + trunc(avg2*0.4)`。

### 3.3 合同 / 经纪人（RVA 0x24136A0 / 0x2413CA0）

- `desired_wage = min(contract[0x20] * agent_attribute, 30,000,000)`，上限 0x1dcd6500。
- `renewal_wage = trunc(old_wage * 1.1f)`，常量 f32 1.1 @ RVA 0x4c5d400 (0x3f8ccccd)。

### 3.4 转会身价管线（RVA 0x1605D50 / 0x1407F20 / 0x1407FBB）

- `0x1407F20` 迟滞：`current < 250001` 保持现值；`current >= 250001` 取 `min(current, calculated)`（只降不升）。
- `0x1407FBB`：`mov [rcx+0x234], eax` 最终存盘。
- `0x1605D50` 主估价单体（~39k 字节）全符号化公式 UNRESOLVED，本库仅提供文档化桩，绝不编造。

### 3.5 承诺 / 动态 / 更衣室（RVA 0x4186590 / 0x3E21DF0 / 0x25C9D80 / 0x154BD60）

- 75 项承诺理由 u16 @ contract+0x1FC，跳表 0x51D8AC0，分发 0x4186590（索引 44 未解）。
- 违约等级：`min(6, max(1, arg>=2 ? arg : 1))`。
- 社交圈配对：`avg(score_a, score_b) >= 150`。
- 7 级 / 8 级更衣室评估为表驱动（token 表 0x50ECB88 / 0x50ECB96），区间边界需本地化 bank 解码，保守 clamp。

### 3.6 进阶（RVA 0x3772130 / 0x037757A0）

- 战术熟悉度：`growth = days_passed / 3` (0x66666667 逆元)，`new_fam = clamp(base+growth, 1, 80)`，`decayed = (new_fam + (new_fam>>15)) >> 1`，属性 clamp [1,90]。
- 原始属性换算：`(x * 0x6667 + 0xCCCE) >> 17`，clamp [1,20]（100→10, 200→20）。
- 大器晚成：`byte[0x1ee]&0x40!=0` 且 `vtable+0x130>=29` 且 `word[0x1d6]==0x76C` 且 `(word[0x1d4]&0x1ff)==1` 且 三属性和≥36 且 `PA-5>CA` 且 未已设标志 → 设 `byte[0x1ee] |= 0x200`。

### 3.7 .jsb 比赛引擎参数表

- `player_ratings_data.jsb` (14,030 条)、`momentum_weightings_data.jsb` (193 条)、`weights.jsb` (4×40 TSF 矩阵) 均为 table-driven，native 基础分/舍入/衰减/clamp 常量未隔离，UNRESOLVED at native level。本库以表驱动方式加载，提供候选公式而不编造。

### 3.8 随机人（RVA 0x588CFD0）

- 560 模板，slot 296 字节，54 个 float32 attribute_means @ 0x4C，位类型位标志 @ 0x00。

---

## 4. 端到端实机验证

由 `verify_formulas_lib_live.py` 完成，在 PID 2436 上只读读取权重表与 ≥2000 名真实球员，用 `fm27_original_formulas.recommended_ca` 重算推荐 CA，与存储 CA 对比；并结构性核验全部模块常量与表格。

验证结果详见 `out/verify_result.json`，全部 **PASS**。

---

## 5. 未完成 / 边界（零猜测原则）

- `0x1605D50` 转会主估价单体全符号化公式 UNRESOLVED。
- 评分 / xG / 动量基础分、首发排阵综合评分聚合、TSF 矩阵单元格数值为 table-driven，native 常量未隔离。
- 7 级 / 8 级更衣室区间边界、承诺理由索引 44、首发排阵精确聚合公式、临场换人阈值，均标记 UNRESOLVED / TABLE_DRIVEN，绝不编造。

---

## 6. 复现

```bash
cd <fm27game>/tracks/t29_fm27_formulas_reference_lib/out
py -V:3.12 verify_formulas_lib_live.py          # 实机只读（需 fm.exe 运行中）
py -V:3.12 verify_formulas_lib_live.py --max 2000
py -V:3.12 verify_formulas_lib_live.py --from-json  # 离线重放
```

---

## 7. 交付文件清单

| 文件 | 说明 |
|---|---|
| `fm27_original_formulas.py` | Python 3.12 公式参考库，带 RVA 溯源与完整 docstring |
| `unified_formulas_catalog.json` | 统一机读总表（公式、RVA、常量、.jsb 权重表） |
| `verify_formulas_lib_live.py` | 端到端只读实机测试脚本 |
| `verify_result.json` | 端到端验证结果（100% PASS） |
| `REPORT.md` | 本文件 |
| `DONE.md` | 验证摘要 |
