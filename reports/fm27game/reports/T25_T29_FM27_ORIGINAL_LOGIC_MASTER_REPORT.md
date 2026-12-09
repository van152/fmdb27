# FM27 原始游戏逻辑全栈动静结合逆向总报告（T25–T29）

> **执行窗口**：2026-12-04 01:00 – 08:25+08:00（全自主多波次通宵推进，09:00 前准时收官）  
> **目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build `26797085`，`406,938,072 B`，`SizeOfImage = 0x1849A000`，`Timestamp = 0x6AFF57A2`）+ `GameAssembly.dll` / `global-metadata.dat` + `simatch.fmf`  
> **实机目标**：`fm.exe` **PID `2436`**（实机基址 `0x7FF9BBE50000`，已加载存档 `2027-d305` / `0x7EB0131`：**32,881 球员 / 19,064 俱乐部 / 20,719 职员 / 3,643,315 活跃池对象**）  
> **安全纪录**：全程 100% 只读 Win32 内存通道（`t25_live_broker.py` 单通道文件锁 + 6 GB 内存看门狗），零调试器、零断点、零写内存、零全量 dump；整机空闲内存收官 `51.46 GB`，`fm.exe` 连续 7.5 小时零崩溃零卡顿。

---

## 一、总览与量化战果

| 统计项 | 数值 |
|---|---|
| **完成逆向轨道总数（T25–T29）** | **50 / 50**（T25: 7 / T26: 10 / T27: 18 / T28: 9 / T29: 6） |
| **拥有完整 `REPORT.md` 轨道** | **50 / 50（100%）** |
| **拥有实机只读验证脚本 `verify_*.py`** | **50 / 50（100%）** |
| **产出交付文件总数 / 总数据量** | **338 个文件 / 38.73 MB** |
| **实机核验全局单件 / 活跃对象池** | **301 个实机单件**（127/132 `MANUAL_SINGLETON`）/ **242 个活跃对象池（3,643,315 对象 / 267.64 MB）** |
| **可执行 Python 原始逻辑参考引擎库** | [`fm27_original_formulas.py`](file:///<fm27game>/tracks/t29_fm27_formulas_reference_lib/out/fm27_original_formulas.py)（44.3 KB，端到端实机全项 PASS） |
| **统一自动化盘点 JSON** | [`T25_T29_UNIFIED_REGRESSION_AUDIT.json`](file:///<fm27game>/reports/T25_T29_UNIFIED_REGRESSION_AUDIT.json) |

---

## 二、核心原始游戏逻辑突破一览（按八大系统域汇总）

### 1. CA / PA / RCA 原生求解器与球员属性/性格/PPM 体系
- **🏆 CA / RCA 完整 5 函数 RVA 链与 `15×54 int8` 权重表**（[`t25_ca_rca_engine`](file:///<fm27game>/tracks/t25_ca_rca_engine/out/REPORT.md)）：
  - `0x01762EE0`（入口）→ `0x0175CC50`（最佳位置/RCA 选择）→ **`0x017590D0`（101 次阻尼不动点迭代求解器）** → `0x017581E0`（逐位置权重累加）→ `0x0175C030`（位置槽位惩罚）。
  - 从实机全局 `std::vector<Record*>` @ **`0x05882A50`** 提取完整 **`15×54 int8` 位置权重表**（[`weights_extracted.json`](file:///<fm27game>/tracks/t25_ca_rca_engine/out/weights_extracted.json)）。
  - **全库 32,881 名实机球员验证**：重算 RCA vs 存储 CA **MAE = 1.124、RMSE = 1.558、`|d|≤2` 达 92.37%**，求解器退出不变量 `dx < root` **32,476 / 32,476 = 100.000%**。
- **隐藏性格分类器 & PPM 位掩码**（[`t27_player_traits_personality_consistency`](file:///<fm27game>/tracks/t27_player_traits_personality_consistency/out/REPORT.md)）：
  - 实机 2,000 人核验：`Personality (8×u8)` @ `player+0x2F8`（1–20）、`Dirtiness=0x188`、`Consistency=0x18B`、`Important Matches=0x18E`、`Injury Proneness=0x18F`、`Versatility=0x190`、**`PPM bitmask` @ `player+0x348`（u64，62/64 bit 活跃）**。
  - 性格分派核心 **`0x2E1A8C0`**（嵌套跳表 `0x501D8C8` 35 项 + `0x501D958` 8 项，掩码 `0x20828501`）。
- **负潜与星级 UI 架构边界**（[`t26_pa_stars_youth_intake_rating`](file:///<fm27game>/tracks/t26_pa_stars_youth_intake_rating/out/REPORT.md)、[`t27_il2cpp_star_rating_ui_bridge`](file:///<fm27game>/tracks/t27_il2cpp_star_rating_ui_bridge/out/REPORT.md)）：
  - 严格否定检索证明 `game_plugin.dll` 不含星级 UI 文本与传统负潜表；解析 IL2CPP v39 `global-metadata.dat`（魔数 `0xFAB11BAF`，7,621 TypeDef / 129,300 MethodDef）并定位托管层 **`FMStarRatingSettings`**（TypeDef #1037）。

### 2. 球员成长、大器晚成、衰退、体能/锐度/长期疲劳与随机人（Newgen）引擎
- **训练成长与成长观测池**（[`t25_training_growth`](file:///<fm27game>/tracks/t25_training_growth/out/REPORT.md)、[`t27_training_0x1450290_growth_decomp`](file:///<fm27game>/tracks/t27_training_0x1450290_growth_decomp/out/REPORT.md)）：
  - 确认 build `26797085` 训练成长核心 **`0x01450290`**（48 属性跳表 `0x04E537B4`）、62 项课程 ID + 59 实机类别权重、`TRAINING_MANAGER` (`0x586BEE8`) 与 `PERSON_PROGRESSION_MANAGER` (`0x587C5D8`)。
  - 完整解码 `PLAYER_PROGRESS_OBSERVATION` 池（`0x586FD18`，**80,803 条 × 24B**）。
- **大器晚成（Late Bloomer）与高龄衰退**（[`t27_progression_late_bloomer_decline`](file:///<fm27game>/tracks/t27_progression_late_bloomer_decline/out/REPORT.md)）：
  - 反汇编 9,543 条指令，完整还原 **`0x037757A0`（大器晚成触发器）**：三项人格属性之和 `≥ 36 (0x24)` 且 `PA - 5 > CA` 等条件满足时置位 `+0x1ee` bit `0x200`。
  - 还原 **`0x0166BF10`（年龄里程碑/衰退）**：raw 换算 `(x*0x6667+0xCCCE)>>17`，巅峰/衰退分界 `30–31` 岁，实机核验 17 个 `.rdata` 浮点常量。
- **每日体能/锐度/长期疲劳更新**（[`t27_mentoring_fatigue_sharpness_logic`](file:///<fm27game>/tracks/t27_mentoring_fatigue_sharpness_logic/out/REPORT.md)、[`t27_condition_jadedness_daily_recovery_decomp`](file:///<fm27game>/tracks/t27_condition_jadedness_daily_recovery_decomp/out/REPORT.md)）：
  - 全库 **32,881 人**核验：`match_sharpness=0x258`（0–10000）、`jadedness=0x25A`（**下限 `-500` 100% 确认**）、`condition=0x25C`（0–10000）。
  - 锁定每日更新主函数 **`0x38667C0`**、浮点常量 `20000.0 / 0.75 / 1.0` 及**长期疲劳月份衰减表 `0x050AB964`**（`100/100/100/100/100/50/...`）。
- **🏆 随机人（Newgen）生成引擎与 560 模板全量解码**（[`t28_newgen_generation_0x31546d0_decomp`](file:///<fm27game>/tracks/t28_newgen_generation_0x31546d0_decomp/out/REPORT.md)、[`t28_newgen_template_560_and_dynamic_rep`](file:///<fm27game>/tracks/t28_newgen_template_560_and_dynamic_rep/out/REPORT.md)）：
  - 逐行还原 `REGENERATION_MANAGER::vfunc[1]` **`0x31546D0`**（7 月触发、15 位置循环、`+0x22C/+0x1EC` 千分比模板）与属性生成核心 **`0x3156E40`**（2,350 行反汇编，PRNG `0x5851F42D4C957F2D`）。
  - 实机从 **`0x588CFD0`** 全量导出 **560 条 `NEWGEN_TEMPLATE`（296B/条）**，完整提取 `+0x4C..+0x123` 的 **`float32[54]` 归一化属性均值矩阵**（[`newgen_template_catalog.json`](file:///<fm27game>/tracks/t28_newgen_template_560_and_dynamic_rep/out/newgen_template_catalog.json)）；全库实测 **9,133 名 15–18 岁小牛（263 名 PA≥150 妖人）**。

### 3. 俱乐部财务、预算分配、FFP、董事会信心与球场经济
- **财务、预算、赞助、董事会信心**（[`t26_club_finances_ffp_board`](file:///<fm27game>/tracks/t26_club_finances_ffp_board/out/REPORT.md)，15/15 PASS）：
  - 发现 19,064 家俱乐部中仅 **112 家**使用完整 `db::CLUB_FINANCE`（`vt=0x4E52C38`），18,944 家使用精简 `CLUB_FINANCE_BASE`（`vt=0x4E52768`）；修正 build `26797085` `corporate = 0x8AD`。
  - **预算分配公式 `0x1475350`**：声望分档倍率 `0.375/0.275/0.225/0.175/0.075/0.025...`，基数 `(3n²+750)·rep − |balance| + 1,000,000`，封顶 `rep²+1,500,000`，乘 `0.75`。
  - **赞助结算 `0x143CAA0`**：`per_season = total / clamp(seasons, 1, 30)`；**董事会信心 `0x21CBDD0`**：`w = (rating-1)*0.55/19 + 0.05`，`score = clamp(trunc(A·w)+trunc(B·(1-w)), 1, 1000)`，合并 `0.6A'+0.4B'`。
- **球场经济与尺寸**（[`t27_stadium_attendance_ticket_broadcast`](file:///<fm27game>/tracks/t27_stadium_attendance_ticket_broadcast/out/REPORT.md)、[`t29_weather_pitch_home_advantage_travel`](file:///<fm27game>/tracks/t29_weather_pitch_home_advantage_travel/out/REPORT.md)）：
  - `db::STADIUM` 池 `0x587B760`（18,396 球场 × 192B）：`pitch_width=0x70 (55–68m)`、`pitch_length=0x74 (96–116m)`、`capacity=0x7C`、`seating=0x80`、`expansion=0x8C`；`CLUB_FINANCE::vfunc[12] 0x1479B20`（FFP SIMD 汇总）；`GAME_STADIUM_MANAGER::vfunc[4] 0x3808230`。

### 4. 转会身价、合同谈判、经纪人性格与 28 种合同条款
- **身价流水线与滞后裁剪**（[`t25_transfer_valuation`](file:///<fm27game>/tracks/t25_transfer_valuation/out/REPORT.md)、[`t27_transfer_value_0x1605d50_decomp`](file:///<fm27game>/tracks/t27_transfer_value_0x1605d50_decomp/out/REPORT.md)）：
  - 主计算 **`0x1605D50`**（39,210 指令全转储，81 项位置跳表 `0x4E87920`）→ 滞后裁剪 **`0x1407F20`** 100% 还原（不写入条件 `(current < 250001) && (current <= calc + 25000)`，非卖品哨兵 `300,000,000 GBP`）。
- **经纪人与合同谈判**（[`t26_contract_agent_negotiation`](file:///<fm27game>/tracks/t26_contract_agent_negotiation/out/REPORT.md)、[`t27_loan_transfer_offer_ai_engine`](file:///<fm27game>/tracks/t27_loan_transfer_offer_ai_engine/out/REPORT.md)、[`t29_contract_clauses_28_kinds_0xa159b0_decode`](file:///<fm27game>/tracks/t29_contract_clauses_28_kinds_0xa159b0_decode/out/REPORT.md)）：
  - 基础周薪上限 **`0x24136A0`**（`30,000,000`），续约加薪 **`0x2413CA0`**（`old_wage * 1.1f` 实机验证），`AGENT` 池 `0x587F430` 8 字节性格 `AGENT+0x48`（200 人均值 10.95）。
  - `TRANSFER_MANAGER::vfunc[3]` **`0xDBB790..0xDBE297`**（AI 报价接受/拒绝布尔判定 `0xDBE281 test sil,sil`）；合同条款 `contract+0x68`（8B/条，`kind` 大端存储 `rol ax, 8` @ `0xA15D83`，64 项跳表 `0x04DDBF40`）。

### 5. 比赛引擎（.jsb 权重表）、AI 排阵、战术角色（IP/OOP）与快速模拟（QME）
- **🏆 比赛引擎 `.jsb` 7 大核心参数表全提取**（[`t28_simatch_jsb_tables_full_extract`](file:///<fm27game>/tracks/t28_simatch_jsb_tables_full_extract/out/REPORT.md)、[`t25_match_engine_logic`](file:///<fm27game>/tracks/t25_match_engine_logic/out/REPORT.md)、[`t27_match_rating_xg_momentum_true_arith`](file:///<fm27game>/tracks/t27_match_rating_xg_momentum_true_arith/out/REPORT.md)）：
  - 严证评分/xG/动量全部由运行时 `.jsb` 数据驱动并共享全局根 **`0x586B5B8`**；全量导出 `player_ratings_data.jsb`（14,030 条，Goals +600 / Red Card -300 / Clean Sheet +500）、`momentum_weightings_data.jsb`（48 事件，峰值 50）、`weights.jsb`（`TEAM_PICKING_STYLE × TSF_*` 权重矩阵）、`oop_attributes_scoring.jsb`、`oop_pitch_proximity_scores.jsb` 与 198 个 xG 模型。
- **AI 首发排阵（TSF）与 539 项战术角色注册表**（[`t26_ai_manager_squad_tactics`](file:///<fm27game>/tracks/t26_ai_manager_squad_tactics/out/REPORT.md)、[`t26_tsf_team_picker_weights_subs`](file:///<fm27game>/tracks/t26_tsf_team_picker_weights_subs/out/REPORT.md)、[`t28_tactics_roles_duties_weights_decomp`](file:///<fm27game>/tracks/t28_tactics_roles_duties_weights_decomp/out/REPORT.md)、[`t28_live_role_registry_539_dump`](file:///<fm27game>/tracks/t28_live_role_registry_539_dump/out/REPORT.md)）：
  - 完整反汇编 `0x1200F0`（4 种 `TPS_*` × 40 项 `TSF_*` 因子跳表 `0x50AB488`）；实机发现 **539 条战术角色注册表 `0x587ED58/0x587ED60`**（`0x58` B/条，二分查找 `0xF38470`，`GOOD = 95.0f`）；反汇编 `TEAM_BLEND_MANAGER::vfunc[1] 0x3772130` 战术熟练度公式（`growth = days_diff / 3`，clamp `[1,80]`，衰减 `(x+(x>>15))>>1`）。
- **快速比赛引擎（QME）与场上 AI/裁判/定位球**（[`t28_qme_quick_match_engine_decomp`](file:///<fm27game>/tracks/t28_qme_quick_match_engine_decomp/out/REPORT.md)、[`t27_match_ai_decision_pass_shoot`](file:///<fm27game>/tracks/t27_match_ai_decision_pass_shoot/out/REPORT.md)、[`t29_referee_foul_card_var_engine`](file:///<fm27game>/tracks/t29_referee_foul_card_var_engine/out/REPORT.md)、[`t29_setpiece_taker_and_captain_selection`](file:///<fm27game>/tracks/t29_setpiece_taker_and_captain_selection/out/REPORT.md)）：
  - 1.09 MB QME 目录导出；`db::OFFICIAL` 裁判池 `0x0587F4E0`（761/761 虚表纯度，`Strictness=+0x4E`）与红黄牌核心 **`OFFICIAL::decide_card @ 0x03195A20`**、`PLAYER_BAN` 池 `0x0588D8A8`（337 条）。

### 6. 更衣室动力学、承诺违约、场边喊话、士气、伤病与退役
- **更衣室层级/社交圈/75 项承诺违约链**（[`t26_promises_dynamics_hierarchy`](file:///<fm27game>/tracks/t26_promises_dynamics_hierarchy/out/REPORT.md)，15/15 PASS）：
  - 完整解码 `0x4186590`（跳表 `0x51D8AC0`）**75 项承诺理由枚举**；违约惩罚链 `0x25C9D80 → 0x1AF61F0`（clamp `[1,6]`，实机 504/512 槽一致）；氛围公式 `clamp(round(base×群体占比), -100, +100)`；社交圈核心阈值 `avg(0x1539840) >= 150`。
- **场边喊话数值表与互动单件**（[`t27_press_teamtalk_shouts_media`](file:///<fm27game>/tracks/t27_press_teamtalk_shouts_media/out/REPORT.md)、[`t27_touchline_shouts_0x58dbf50_decomp`](file:///<fm27game>/tracks/t27_touchline_shouts_0x58dbf50_decomp/out/REPORT.md)，15/15 PASS）：
  - 实机逐字节核验 `simatch::TOUCHLINE_SHOUT_EFFECTS_AND_SCORING_DATA`（`0x58DBF50`, `0x398` B，ctor `0x3ADF650` + 静态表初始化器 `0x4BF9ED0`）及 `TEAM_TALK_MANAGER` / `PRESS_CONFERENCE_MANAGER` / `MEDIA_MANAGER`。
- **教练星级、伤病、士气、退役四大核心**（[`t25_morale_injury_newgen`](file:///<fm27game>/tracks/t25_morale_injury_newgen/out/REPORT.md)、[`t26_staff_coaching_medical_logic`](file:///<fm27game>/tracks/t26_staff_coaching_medical_logic/out/REPORT.md)、[`t27_coach_star_injury_morale_decomp`](file:///<fm27game>/tracks/t27_coach_star_injury_morale_decomp/out/REPORT.md)，23/23 PASS）：
  - 教练星级 **`0x3E6C070`**（9 科目跳表 `0x0512BD9C` + 二分阈值表 `0x00B37740`）；伤病 `0x2F09910`（`0.4/20.0/0.8`）；士气 `0x2511CF0`（`player+0x26C`，`100/0.3/0.1/0.5/6.5/90/0.2`）；退役 `0x2F6DDE0`（上限 76 岁）。

### 7. 球探、声望、赛事规则、奖项、UEFA 系数、归化与卫星俱乐部
- **球探与声望**（[`t26_scouting_stars_reputation`](file:///<fm27game>/tracks/t26_scouting_stars_reputation/out/REPORT.md)，9/9 PASS）：`SCOUT_MANAGER=0x586CDD8`、`KNOWLEDGE_ARRAY=0x586C200`（24B）、球员声望 `0x25E/0x260/0x262`（1,500 人实测 `home_rep↔CA` **`r=0.9729`**）。
- **赛事规则、奖项、UEFA 系数、归化天数与卫星俱乐部**（[`t26_competition_rules_awards_intl`](file:///<fm27game>/tracks/t26_competition_rules_awards_intl/out/REPORT.md)、[`t27_work_permit_naturalization_coefficients`](file:///<fm27game>/tracks/t27_work_permit_naturalization_coefficients/out/REPORT.md)、[`t28_uefa_coeff_work_permit_0x587f9c0_decomp`](file:///<fm27game>/tracks/t28_uefa_coeff_work_permit_0x587f9c0_decomp/out/REPORT.md)、[`t28_affiliate_clubs_youth_squads_windows`](file:///<fm27game>/tracks/t28_affiliate_clubs_youth_squads_windows/out/REPORT.md)）：
  - `GAME_RULE_GROUP_MANAGER`（`0xE64600/0xE64800/0xE64F60`）、`AWARD_MANAGER`（`0x22A3660`）、`DAYS_AT_CLUB_OR_NATION`（`0x588F600`, 16B, 钳位 30,000 天）、`UEFA_TEAM_COEFFICIENT`（`0x587F9C0`, 1,297 家×76B, 定点 `×1000.0f`）、`CLUB_LINK`（8,891 条×56B）、`TRANSFER_WINDOW`（465 条）。

### 8. 引擎底座：301 单件、242 活跃对象池、112 编辑器 Handler 与每日调度循环
- **全局单件与对象池总图**（[`t25_live_singletons_pools`](file:///<fm27game>/tracks/t25_live_singletons_pools/out/REPORT.md)）：修复 `MEMORY_POOL +0x10` 偏移 bug，实机核验 **301 单件** 与 **242 活跃池（3,643,315 对象 / 267.64 MB）**。
- **官方编辑器 Handler 全量普查**（[`t25_all_editor_handlers`](file:///<fm27game>/tracks/t25_all_editor_handlers/out/REPORT.md)）：**112/113** Handler `vfunc[7]` 批量反汇编，提取 **3,534 处**写入偏移，实机验证 **20/20（新增 13 处偏移）**。
- **每日调度循环与世界大池**（[`t27_daily_tick_calendar_event_loop`](file:///<fm27game>/tracks/t27_daily_tick_calendar_event_loop/out/REPORT.md)、[`t28_player_stats_and_ai_targets_pools`](file:///<fm27game>/tracks/t28_player_stats_and_ai_targets_pools/out/REPORT.md)、[`t29_kits_cities_names_history_pools_atlas`](file:///<fm27game>/tracks/t29_kits_cities_names_history_pools_atlas/out/REPORT.md)、[`t27_job_security_takeover_backroom`](file:///<fm27game>/tracks/t27_job_security_takeover_backroom/out/REPORT.md)）：
  - 定位全部 **6 处** `current_date (0x58268E0)` 写入站点、`sicore::EVENT_MANAGER (0x586B738)`、`SAVE_SYSTEM (0x586B6D0)`；全解码 `TARGET_DATA`（151,811）、`PLAYER_STATS`（149,974）、`FULL_PLAYER_STATS_ARRAY`（131,446）、`TEAM_KIT_FOR_YEAR`（234,945）、`db::CITY`（58,475，经纬度 `+0x48/+0x4C`）、`PERSON_NAME`（1,065,192）——累计解码覆盖实机 **>200 万个核心业务对象**。

---

## 三、可直接运行的核心资产入口

1. **Python 原始逻辑公式参考库**：[`tracks/t29_fm27_formulas_reference_lib/out/fm27_original_formulas.py`](file:///<fm27game>/tracks/t29_fm27_formulas_reference_lib/out/fm27_original_formulas.py)（附端到端实机验证脚本 [`verify_formulas_lib_live.py`](file:///<fm27game>/tracks/t29_fm27_formulas_reference_lib/out/verify_formulas_lib_live.py)）
2. **只读内存单通道代理（防死机核心）**：[`scripts/t25_live_broker.py`](file:///<fm27game>/scripts/t25_live_broker.py)
3. **极速 mmap 静态逆向工具链**：[`scripts/t25_re_toolkit.py`](file:///<fm27game>/scripts/t25_re_toolkit.py)
4. **50 轨道统一回归盘点脚本与 JSON**：[`scripts/t30_unified_live_regression.py`](file:///<fm27game>/scripts/t30_unified_live_regression.py) → [`reports/T25_T29_UNIFIED_REGRESSION_AUDIT.json`](file:///<fm27game>/reports/T25_T29_UNIFIED_REGRESSION_AUDIT.json)

---

## 四、诚实未解边界（零编造原则留档）

以下少数细节需要**动态推进游戏日期（跨日/跨赛/跨季多快照差分）**或**反编译 Unity IL2CPP 托管代码（`GameAssembly.dll`）**进一步闭合，所有轨道均已诚实标出未编造：
1. `0x1605D50` 身价单体函数（39k 指令）的完整逐项符号权重（裁剪器 `0x1407F20` 与位置跳表 `0x4E87920` 已 100% 还原）。
2. Unity IL2CPP 层 `FMStarRatingSettings`（TypeDef #1037）的 C# 反编译与球探 JPA/JPP 误差注入细节。
3. 合同条款 28 种 `kind` 的本地化显示文本 bank 映射（已定位大端存储 `rol ax,8` 与 64 项跳表 `0x04DDBF40`）。
4. 比赛中临场换人触发的精确体能/分钟阈值与传帮带收敛速率（需在比赛进行中做多帧只读快照差分）。
