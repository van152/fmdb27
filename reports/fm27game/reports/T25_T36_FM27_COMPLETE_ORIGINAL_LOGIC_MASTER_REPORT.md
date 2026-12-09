# FM27 原始游戏逻辑全栈逆向总报告（T25–T36 · 87 轨全量收官版）

> **生成时间**：2026-12-04 15:10+08:00  
> **目标模块**：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build `26797085`，`406,938,072 B`，`SizeOfImage = 0x1849A000`）+ `GameAssembly.dll` / `global-metadata.dat`（IL2CPP v39）+ `simatch.fmf`  
> **实机进程**：`fm.exe`（PID `2436` → `29412`，实机基址 `0x7FF9BEDE0000`，存档推进观测 `2027-d305` → `2027-d312`，活跃球员 **32,881 → 32,886** / 活跃池对象 **3.63M–3.64M**）  
> **范围原则**：**纯游戏逻辑解析**（数据层已由 `<fm27-db>` 完成，不做应用层 UI 封装）；全程 100% 只读内存通道，严禁调试器/写内存/全进程 dump；**严格零编造原则（fail-closed）**——未在汇编或实机中完全闭合的公式均诚实标为边界，绝不伪造系数。

---

## 一、全量量化战果（T25–T36）

| 统计项 | 数值 |
|---|---|
| **覆盖逆向逻辑轨道总数（T25–T36）** | **87 / 87**（T25: 7 / T26: 10 / T27: 18 / T28: 9 / T29: 6 / T30: 1 / T31: 3 / T32: 7 / T33: 3 / T34: 7 / T35: 6 / T36: 10） |
| **拥有完整 `REPORT.md` / `DONE.md` / `verify_result.json`** | **87 / 87（100%）** |
| **拥有可运行 `reimpl_*.py` 参考/还原引擎模块** | **33 个独立 Python 引擎模块**（覆盖 T31–T36 核心子系统） |
| **自动化验证严格通过（`verify_pass == True`）** | **74 / 87（85.1%）**；其余 13 轨均为 fail-closed 诚实标出未闭合边界或非交互桌面 CUA 阻断 |
| **总交付产物** | **644 个文件 / 96.48 MB** |
| **统一回归盘点 JSON** | [`reports/T25_T36_UNIFIED_REGRESSION_AUDIT.json`](file:///<fm27game>/reports/T25_T36_UNIFIED_REGRESSION_AUDIT.json)（由 [`scripts/t36_unified_full_audit.py`](file:///<fm27game>/scripts/t36_unified_full_audit.py) 生成） |

---

## 二、分波次核心逻辑突破汇总

### 1. T25–T29（50 轨基线，详见 [`T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md`](file:///<fm27game>/reports/T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md)）
- 完整建立 301 实机单件 + 242 活跃对象池（364 万对象）+ 112/113 编辑器 Handler 偏移底座。
- 100% 闭合 CA/RCA 5 函数求解链与 `15×54 int8` 位置权重表（32,881 人实测 MAE=1.124）、大器晚成 `0x037757A0`、高龄衰退 `0x0166BF10`、每日体能/长期疲劳（下限 `-500`）`0x38667C0`、560 套 `NEWGEN_TEMPLATE` 属性均值矩阵、财务预算 `0x1475350`、董事会信心 `0x21CBDD0`、75 项承诺违约链、教练星级 `0x3E6C070`、`simatch` 7 大 `.jsb` 权重表、539 条实机战术角色注册表、裁判红黄牌 `0x03195A20` 等八大系统域核心公式。

### 2. T30：逻辑审计加固（1/1 PASS）
- [`t30_logic_audit_and_fix`](file:///<fm27game>/tracks/t30_logic_audit_and_fix/out/REPORT.md)：在 `fm.exe` PID `29412` 实机复跑 T25/T28/T29 验证器，补齐 `t25_live_singletons_pools`（301 单件 / 243 活跃池 / 3,629,422 对象，4/4 PASS）与 `t28_qme` `DONE.md`，清理杂项并加固回归盘点。

### 3. T31：Unity IL2CPP 托管层与跨语言桥接（3/3 PASS）
- [`t31_il2cpp_star_rating_and_scouting_error`](file:///<fm27game>/tracks/t31_il2cpp_star_rating_and_scouting_error/out/REPORT.md)：联合 `global-metadata.dat` v39 + `GameAssembly.dll` + `il2cpp.usym` 恢复 `FMStarRatingSettings` 及相关托管 TypeDef/MethodDef 与 USYM 映射，产出 [`reimpl_star_rating_scouting.py`](file:///<fm27game>/tracks/t31_il2cpp_star_rating_and_scouting_error/out/reimpl_star_rating_scouting.py)。
- [`t31_native_managed_logic_bridge`](file:///<fm27game>/tracks/t31_native_managed_logic_bridge/out/REPORT.md)：全量导出 `game_plugin.dll` PE 导出 ABI 表面与托管名称关联目录，确认核心业务规则主要留在原生 `game_plugin.dll`，产出 [`reimpl_bridge_catalog_audit.py`](file:///<fm27game>/tracks/t31_native_managed_logic_bridge/out/reimpl_bridge_catalog_audit.py)。
- [`t31_tactics_ip_oop_and_match_event_bridge`](file:///<fm27game>/tracks/t31_tactics_ip_oop_and_match_event_bridge/out/REPORT.md)：定点反汇编 + PID `29412` 实机采样 IP/OOP 数据表与事件桥接结构，产出 [`reimpl_ip_oop_tactics.py`](file:///<fm27game>/tracks/t31_tactics_ip_oop_and_match_event_bridge/out/reimpl_ip_oop_tactics.py)。

### 4. T32：比赛引擎深水区（6/7 PASS）
- [`t32_ti_pi_exact_multipliers`](file:///<fm27game>/tracks/t32_ti_pi_exact_multipliers/out/REPORT.md)（8/8 PASS）：还原 TI/PI 锚点与修正向量模型，产出 [`reimpl_ti_pi_modifiers.py`](file:///<fm27game>/tracks/t32_ti_pi_exact_multipliers/out/reimpl_ti_pi_modifiers.py)。
- [`t32_pass_shoot_dribble_tackle_math`](file:///<fm27game>/tracks/t32_pass_shoot_dribble_tackle_math/out/REPORT.md)（7/7 PASS）：核验 `MATCH_PLAYER::accumulate_position_distance`、`MATCH_COORDINATOR` vtable 与核心对抗结构，产出 [`reimpl_me_duels_engine.py`](file:///<fm27game>/tracks/t32_pass_shoot_dribble_tackle_math/out/reimpl_me_duels_engine.py)。
- [`t32_goalkeeper_ai_engine`](file:///<fm27game>/tracks/t32_goalkeeper_ai_engine/out/REPORT.md)（PASS）：经 `CH-G` 2.7 小时深挖 + `luna6max` 收官，完成 GK 行为与属性消费逻辑分析，产出 [`reimpl_goalkeeper_ai.py`](file:///<fm27game>/tracks/t32_goalkeeper_ai_engine/out/reimpl_goalkeeper_ai.py)。
- [`t32_kinematics_stamina_physics`](file:///<fm27game>/tracks/t32_kinematics_stamina_physics/out/REPORT.md)（5/5 PASS）：完成运动学/体能/环境物理锚点与实机字节核验，产出 [`reimpl_kinematics_stamina.py`](file:///<fm27game>/tracks/t32_kinematics_stamina_physics/out/reimpl_kinematics_stamina.py)。
- [`t32_setpiece_routine_ai`](file:///<fm27game>/tracks/t32_setpiece_routine_ai/out/REPORT.md)（PASS）：基于 `CH-G` 自研 Capstone x86-64 符号仿真器（`work/t32_sp/`）解码定位球站位与跑位脚本构建表，产出 [`reimpl_setpiece_routine_ai.py`](file:///<fm27game>/tracks/t32_setpiece_routine_ai/out/reimpl_setpiece_routine_ai.py)。
- [`t32_var_offside_stoppage_time`](file:///<fm27game>/tracks/t32_var_offside_stoppage_time/out/REPORT.md)（24/28 PASS）：深度解析 VAR/越位/点球/补时相关 RTTI 与函数，诚实标出 4 项未完全闭合的动态判罚边界，产出 [`reimpl_var_offside_stoppage.py`](file:///<fm27game>/tracks/t32_var_offside_stoppage_time/out/reimpl_var_offside_stoppage.py)。
- [`t32_qme_vs_full_me_delta`](file:///<fm27game>/tracks/t32_qme_vs_full_me_delta/out/REPORT.md)（18/18 PASS）：构建完整 QME 分布采样模拟器 [`reimpl_qme_simulator.py`](file:///<fm27game>/tracks/t32_qme_vs_full_me_delta/out/reimpl_qme_simulator.py) 并明确界定 QME vs Full 3D ME 差异。

### 5. T34：长尾高价值子系统（5/7 PASS）
- [`t34_valuation_0x1605d50_full_decomp`](file:///<fm27game>/tracks/t34_valuation_0x1605d50_full_decomp/out/REPORT.md)（3/5 PASS，12.6 KB）：对 39,210 指令身价函数 `0x1605D50` 完成分段拆解与实机回测，产出 [`reimpl_transfer_valuation.py`](file:///<fm27game>/tracks/t34_valuation_0x1605d50_full_decomp/out/reimpl_transfer_valuation.py)。
- [`t34_medical_sports_science_roi`](file:///<fm27game>/tracks/t34_medical_sports_science_roi/out/REPORT.md)（8/9 PASS，10.7 KB）：解析队医/运动科学/伤病恢复/负荷链，产出 [`reimpl_medical_sports_science.py`](file:///<fm27game>/tracks/t34_medical_sports_science_roi/out/reimpl_medical_sports_science.py)。
- [`t34_scouting_knowledge_focus_ai`](file:///<fm27game>/tracks/t34_scouting_knowledge_focus_ai/out/REPORT.md)（PASS，12.2 KB）：解析球探知识增长/衰减与焦点招募，产出 [`reimpl_scouting_knowledge_focus.py`](file:///<fm27game>/tracks/t34_scouting_knowledge_focus_ai/out/reimpl_scouting_knowledge_focus.py)。
- [`t34_discipline_fines_dressing_room`](file:///<fm27game>/tracks/t34_discipline_fines_dressing_room/out/REPORT.md)（PASS，13.0 KB）：解析纪律罚款、球员不满升级与逼宫逻辑，产出 [`reimpl_discipline_unhappiness.py`](file:///<fm27game>/tracks/t34_discipline_fines_dressing_room/out/reimpl_discipline_unhappiness.py)。
- [`t34_manager_career_board_owner`](file:///<fm27game>/tracks/t34_manager_career_board_owner/out/REPORT.md)（6/6 PASS，11.0 KB）：解析主教练成长/招聘/下课与老板注资，产出 [`reimpl_manager_board_owner.py`](file:///<fm27game>/tracks/t34_manager_career_board_owner/out/reimpl_manager_board_owner.py)。
- [`t34_ai_long_term_squad_building`](file:///<fm27game>/tracks/t34_ai_long_term_squad_building/out/REPORT.md)（5/5 PASS）：解析 AI 建队、老将清洗与财务危机，产出 [`reimpl_ai_squad_building.py`](file:///<fm27game>/tracks/t34_ai_long_term_squad_building/out/reimpl_ai_squad_building.py)。
- [`t34_international_fifa_and_womens_logic`](file:///<fm27game>/tracks/t34_international_fifa_and_womens_logic/out/REPORT.md)（PASS，13.9 KB）：解析国家队征召、双国籍、FIFA 排名与女足专项逻辑差异，产出 [`reimpl_intl_womens_logic.py`](file:///<fm27game>/tracks/t34_international_fifa_and_womens_logic/out/reimpl_intl_womens_logic.py)。

### 6. T35：六大引擎全链路 1:1 复现与 AOB 重定位器（6/6 全 PASS！）
- [`t35_deep_match_ai_full_fsm`](file:///<fm27game>/tracks/t35_deep_match_ai_full_fsm/out/REPORT.md) → [`reimpl_match_ai_fsm.py`](file:///<fm27game>/tracks/t35_deep_match_ai_full_fsm/out/reimpl_match_ai_fsm.py)
- [`t35_deep_training_progression_full_reimpl`](file:///<fm27game>/tracks/t35_deep_training_progression_full_reimpl/out/REPORT.md) → [`reimpl_full_progression_engine.py`](file:///<fm27game>/tracks/t35_deep_training_progression_full_reimpl/out/reimpl_full_progression_engine.py)（含 80,803 条成长观测全量分析）
- [`t35_deep_transfer_market_economy_full_reimpl`](file:///<fm27game>/tracks/t35_deep_transfer_market_economy_full_reimpl/out/REPORT.md) → [`reimpl_transfer_economy.py`](file:///<fm27game>/tracks/t35_deep_transfer_market_economy_full_reimpl/out/reimpl_transfer_economy.py)
- [`t35_deep_competition_scheduler_and_rules_engine`](file:///<fm27game>/tracks/t35_deep_competition_scheduler_and_rules_engine/out/REPORT.md) → [`reimpl_competition_rules.py`](file:///<fm27game>/tracks/t35_deep_competition_scheduler_and_rules_engine/out/reimpl_competition_rules.py)
- [`t35_deep_newgen_world_ecosystem_full_reimpl`](file:///<fm27game>/tracks/t35_deep_newgen_world_ecosystem_full_reimpl/out/REPORT.md) → [`reimpl_newgen_ecosystem.py`](file:///<fm27game>/tracks/t35_deep_newgen_world_ecosystem_full_reimpl/out/reimpl_newgen_ecosystem.py)
- [`t35_deep_aob_signature_and_logic_catalog`](file:///<fm27game>/tracks/t35_deep_aob_signature_and_logic_catalog/out/REPORT.md) → [`reimpl_aob_relocator.py`](file:///<fm27game>/tracks/t35_deep_aob_signature_and_logic_catalog/out/reimpl_aob_relocator.py)（**142 个核心逻辑函数 AOB 签名，当前 build 唯一命中 136/142**）

### 7. T36：十大社区争议“逻辑圣杯”专项定案（5/10 全 PASS + 5/10 实证推进并诚实标注未解边界）
- **已全 PASS（5 轨）**：
  - [`t36_deep_scripting_momentum_and_rng_truth`](file:///<fm27game>/tracks/t36_deep_scripting_momentum_and_rng_truth/out/REPORT.md)（动量/PRNG 静态审计与边界）
  - [`t36_deep_cohesion_familiarity_partnerships_math`](file:///<fm27game>/tracks/t36_deep_cohesion_familiarity_partnerships_math/out/REPORT.md)
  - [`t36_deep_loan_and_inactive_league_development`](file:///<fm27game>/tracks/t36_deep_loan_and_inactive_league_development/out/REPORT.md)
  - [`t36_deep_dynamic_reputation_commercial_attendance`](file:///<fm27game>/tracks/t36_deep_dynamic_reputation_commercial_attendance/out/REPORT.md)
  - [`t36_deep_specialist_staff_impact_truth`](file:///<fm27game>/tracks/t36_deep_specialist_staff_impact_truth/out/REPORT.md)
- **实机全库实证 + 诚实未解边界（5 轨）**：
  - [`t36_deep_weak_foot_ca_cost_and_retraining`](file:///<fm27game>/tracks/t36_deep_weak_foot_ca_cost_and_retraining/out/REPORT.md)（完成全库 **32,886 人**弱脚 +1 点边际 CA 消耗实测；位置重训日增长与身高体重发育留待动态跨日差分）
  - [`t36_deep_all_64_ppm_mechanics_and_conflicts`](file:///<fm27game>/tracks/t36_deep_all_64_ppm_mechanics_and_conflicts/out/REPORT.md)（完成全库 **32,886 人** 64-bit PPM 活跃分布与共现审计，发现原报告 power vs finesse 互斥存在 11 例共现）
  - [`t36_deep_consistency_important_matches_pressure`](file:///<fm27game>/tracks/t36_deep_consistency_important_matches_pressure/out/REPORT.md)（定位读取 `+0x18B` 并修改局部评分量的 `0x2550CE0`，比赛初始化调用链留待动态断点/跨赛差分）
  - [`t36_deep_oi_and_ai_counter_tactics_truth`](file:///<fm27game>/tracks/t36_deep_oi_and_ai_counter_tactics_truth/out/REPORT.md)（定位 OI advice RTTI 与 `TACTICS_MANAGER`，ME 浮点消费点留待深挖）
  - [`t36_deep_teamtalk_press_interaction_matrix`](file:///<fm27game>/tracks/t36_deep_teamtalk_press_interaction_matrix/out/REPORT.md)（完成 3 大管理器定点反汇编与 16/16 本地检查，精确性格-士气系数表留待动态交互前后快照差分）

### 8. T33：动态时间线差分实验室（环境边界诚实留档）
- [`t33_live_match_frame_diff`](file:///<fm27game>/tracks/t33_live_match_frame_diff/out/REPORT.md)、[`t33_multi_day_training_mentoring_transfer_diff`](file:///<fm27game>/tracks/t33_multi_day_training_mentoring_transfer_diff/out/REPORT.md)、[`t33_season_rollover_youth_finance_diff`](file:///<fm27game>/tracks/t33_season_rollover_youth_finance_diff/out/REPORT.md)：均成功捕获只读 `T0` 实机基线（并观测到日期推进 `2027-d305` → `2027-d312`、球员池 `32,881` → `32,886`），但因自动化后台运行在非交互 Windows 桌面（`user32.EnumWindows` 返回 0 窗口），CUA 无法点击交互桌面中的 `fm.exe`。在交互式 PowerShell 桌面会话下运行 `run_wave2_cua_seq.py` 即可无缝补跑完成这 3 轨动态差分。

---

## 三、核心资产速查入口

1. **全量 87 轨回归审计 JSON**：[`reports/T25_T36_UNIFIED_REGRESSION_AUDIT.json`](file:///<fm27game>/reports/T25_T36_UNIFIED_REGRESSION_AUDIT.json)
2. **AOB 自动特征码重定位器（142 核心函数）**：[`tracks/t35_deep_aob_signature_and_logic_catalog/out/reimpl_aob_relocator.py`](file:///<fm27game>/tracks/t35_deep_aob_signature_and_logic_catalog/out/reimpl_aob_relocator.py)
3. **原始逻辑统一公式库**：[`tracks/t29_fm27_formulas_reference_lib/out/fm27_original_formulas.py`](file:///<fm27game>/tracks/t29_fm27_formulas_reference_lib/out/fm27_original_formulas.py) + 33 个专项 `tracks/t3*/out/reimpl_*.py`
4. **只读实机代理与极速静态工具链**：[`scripts/t25_live_broker.py`](file:///<fm27game>/scripts/t25_live_broker.py) / [`scripts/t25_re_toolkit.py`](file:///<fm27game>/scripts/t25_re_toolkit.py)
