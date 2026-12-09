# FM27 文档总导航

> 导航盘点：2026-12-05。按本地文档、轨道目录与已落盘审计文件整理；本次没有复跑项目测试、运行游戏或重新验证技术结论。T25–T36 的统一审计截止于 2026-12-04 15:09；T37 是后续新增且未纳入该审计。

## 建议阅读顺序

1. 先看根目录 [README](../README.md)，了解文档层次。
2. 了解 T01–T21 数据格式、Unity 资产与早期静态研究时，读 [FM27 游戏总报告](FM27_GAME_MASTER_REPORT.md) 和 [轨道索引](../tracks/README.md)。
3. 了解 T25+ 游戏逻辑研究时，先读 [T25–T36 全量总报告](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md) 与 [统一回归审计 JSON](T25_T36_UNIFIED_REGRESSION_AUDIT.json)；T25–T29 阶段报告仍保留供查主题，T37 单独列在本页。
4. 对照对应 DONE.md 和验证产物查看报告记录；不要只凭摘要判断结论已经独立复核。
5. 阅读 [T21 PE 来源与版本核对](T21_PE_PROVENANCE.md) 时，把它当作样本身份与证据边界文档，不要把不同版本的结果混用。

## 项目级文档

| 文件 | 适用范围 |
|---|---|
| [FM27_GAME_MASTER_REPORT.md](FM27_GAME_MASTER_REPORT.md) | 汇总 T01–T21 的数据、文件格式、Unity/IL2CPP 资产和静态研究；旧一轮轨道入口见 tracks/README.md。 |
| [T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md](T25_T29_FM27_ORIGINAL_LOGIC_MASTER_REPORT.md) | T25–T29 的原始游戏逻辑阶段汇总；已由 T25–T36 完整报告扩展。 |
| [T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md) | 87 条 T25–T36 轨道的全量原始逻辑汇总。 |
| [T25_T36_UNIFIED_REGRESSION_AUDIT.json](T25_T36_UNIFIED_REGRESSION_AUDIT.json) | T25–T36 文件和验证状态机器可读快照；不包含 T37。 |
| [T21_PE_PROVENANCE.md](T21_PE_PROVENANCE.md) | 样本来源、版本差异与证据范围说明。 |
| [T38 授权书](../runtime/t38/AUTHORIZATION.md) | 2026-12-04 16:50 生效的当前动态分析授权；优先于早期只读限制。 |
| [T38 工具指南](../runtime/t38/README.md) | 动态分析工具入口、用法与限制。 |
| [HOUSEKEEPING.md](HOUSEKEEPING.md) | 仓库维护与中间产物盘点。 |
| [tracks/README.md](../tracks/README.md) | T01–T21 轨道清单；不包含后续 T25+ 轨道。 |
| [HANDOFF_T25_T26.md](../HANDOFF_T25_T26.md) | 历史阶段性交接文件；任务排程和 PID 已过期，当前状态见本导航与轨道报告。 |
| [runtime/NOTES_DATA.md](../runtime/NOTES_DATA.md) | 数据层的阶段性现场记录，按文档内时间戳理解。 |
| [runtime/NOTES_FM.md](../runtime/NOTES_FM.md) | 版本差异和现场结论记录。 |
| [runtime/NOTES_ORCH.md](../runtime/NOTES_ORCH.md) | 编排与运行期观察笔记。 |
| [prompts/](../prompts/) | 任务提示与范围说明；不能替代对应的报告或验证材料。 |

## T30–T36 阶段导航

- **T30**：逻辑审计和修复，入口为 [T30 报告](../tracks/t30_logic_audit_and_fix/out/REPORT.md)。
- **T31–T32**：IL2CPP/native 桥接、比赛引擎、球员与训练子系统。详见 [T25–T36 总报告](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md) 和对应轨道 `out/REPORT.md`。
- **T33**：实机时间线差分实验；报告记录了当时的桌面自动化环境阻断，不能据此推断后续已补跑。
- **T34–T36**：AI 建队、比赛/训练/转会深挖、重实现和长尾争议专项；逐条状态见[总报告](T25_T36_FM27_COMPLETE_ORIGINAL_LOGIC_MASTER_REPORT.md)及[审计 JSON](T25_T36_UNIFIED_REGRESSION_AUDIT.json)。

## T37 新增轨道

以下 14 个目录均存在 `out/REPORT.md`、`out/DONE.md` 和 `out/verify_result.json`。这里只确认文件存在，不重算 pass 数、不代表本次复跑；个别报告明确保留未闭环项。

- [一致性与重要比赛](../tracks/t37_consistency_important_matches/out/REPORT.md)
- [合同谈判修复](../tracks/t37_contract_negotiation_fix/out/REPORT.md)
- [跨日动态差分](../tracks/t37_cross_day_diff_dynamics/out/REPORT.md)
- [全重实现大样本回测](../tracks/t37_large_sample_backtest_all_reimpl/out/REPORT.md)
- [比赛对抗数学](../tracks/t37_match_duels_math/out/REPORT.md)
- [医疗 ROI 闭合](../tracks/t37_medical_roi_closure/out/REPORT.md)
- [OI / AI 反制战术](../tracks/t37_oi_ai_counter/out/REPORT.md)
- [PPM 互斥与消费点](../tracks/t37_ppm_mutex_consumers/out/REPORT.md)
- [战术角色注册表修复](../tracks/t37_role_registry_fix/out/REPORT.md)
- [星级公式](../tracks/t37_star_rating_formula/out/REPORT.md)
- [赛前讲话系数](../tracks/t37_teamtalk_coefficients/out/REPORT.md)
- [身价闭合](../tracks/t37_valuation_closure/out/REPORT.md)
- [VAR / 越位闭合](../tracks/t37_var_offside_closure/out/REPORT.md)
- [弱脚、位置重训与成长](../tracks/t37_weakfoot_retraining_growth/out/REPORT.md)

## T25–T29 按主题查找报告

下面的链接都指向对应轨道的 out/REPORT.md。分组仅为查阅方便，不代表我对报告内容做了新的技术判定。

### 工具、运行结构与研究底座

- [T25 编辑器处理器目录](../tracks/t25_all_editor_handlers/out/REPORT.md)
- [T25 运行对象与单例池](../tracks/t25_live_singletons_pools/out/REPORT.md)
- [T27 日历与每日事件循环](../tracks/t27_daily_tick_calendar_event_loop/out/REPORT.md)
- [T27 IL2CPP 星级界面桥接](../tracks/t27_il2cpp_star_rating_ui_bridge/out/REPORT.md)
- [T28 实时角色注册表](../tracks/t28_live_role_registry_539_dump/out/REPORT.md)
- [T29 公式参考库](../tracks/t29_fm27_formulas_reference_lib/out/REPORT.md)

### 球员能力、发展与个体状态

- [T25 CA/RCA](../tracks/t25_ca_rca_engine/out/REPORT.md)
- [T25 士气、伤病与新生代球员](../tracks/t25_morale_injury_newgen/out/REPORT.md)
- [T25 训练与成长](../tracks/t25_training_growth/out/REPORT.md)
- [T26 PA、星级与青训](../tracks/t26_pa_stars_youth_intake_rating/out/REPORT.md)
- [T26 承诺、动力与层级](../tracks/t26_promises_dynamics_hierarchy/out/REPORT.md)
- [T26 职员、教练与医疗逻辑](../tracks/t26_staff_coaching_medical_logic/out/REPORT.md)
- [T27 教练星级、伤病与士气](../tracks/t27_coach_star_injury_morale_decomp/out/REPORT.md)
- [T27 状态、疲劳与每日恢复](../tracks/t27_condition_jadedness_daily_recovery_decomp/out/REPORT.md)
- [T27 指导、疲劳与锐度](../tracks/t27_mentoring_fatigue_sharpness_logic/out/REPORT.md)
- [T27 球员特质、性格与稳定性](../tracks/t27_player_traits_personality_consistency/out/REPORT.md)
- [T27 成长、晚熟与衰退](../tracks/t27_progression_late_bloomer_decline/out/REPORT.md)
- [T27 训练与成长计算](../tracks/t27_training_0x1450290_growth_decomp/out/REPORT.md)
- [T28 新生代生成](../tracks/t28_newgen_generation_0x31546d0_decomp/out/REPORT.md)
- [T28 新生代模板与动态声望](../tracks/t28_newgen_template_560_and_dynamic_rep/out/REPORT.md)
- [T28 球员统计与 AI 目标池](../tracks/t28_player_stats_and_ai_targets_pools/out/REPORT.md)

### 比赛、战术与场上决策

- [T25 比赛引擎逻辑](../tracks/t25_match_engine_logic/out/REPORT.md)
- [T26 AI 主教练、阵容与战术](../tracks/t26_ai_manager_squad_tactics/out/REPORT.md)
- [T26 比赛物理、JSB 与定位球](../tracks/t26_match_physics_jsb_setpieces/out/REPORT.md)
- [T26 球队选择与替补权重](../tracks/t26_tsf_team_picker_weights_subs/out/REPORT.md)
- [T27 传球与射门的比赛 AI 决策](../tracks/t27_match_ai_decision_pass_shoot/out/REPORT.md)
- [T27 比赛评分、xG 与动量算术](../tracks/t27_match_rating_xg_momentum_true_arith/out/REPORT.md)
- [T27 比赛评分、xG 与动量拆解](../tracks/t27_match_ratings_xg_momentum_decomp/out/REPORT.md)
- [T27 媒体、赛前讲话与场边指令](../tracks/t27_press_teamtalk_shouts_media/out/REPORT.md)
- [T27 场边指令逻辑](../tracks/t27_touchline_shouts_0x58dbf50_decomp/out/REPORT.md)
- [T28 快速模拟引擎 QME](../tracks/t28_qme_quick_match_engine_decomp/out/REPORT.md)
- [T28 Simatch JSB 表](../tracks/t28_simatch_jsb_tables_full_extract/out/REPORT.md)
- [T28 战术角色、职责与权重](../tracks/t28_tactics_roles_duties_weights_decomp/out/REPORT.md)
- [T29 定位球主罚人与队长选择](../tracks/t29_setpiece_taker_and_captain_selection/out/REPORT.md)

### 俱乐部运营、竞争规则与人员流动

- [T25 转会估值](../tracks/t25_transfer_valuation/out/REPORT.md)
- [T26 俱乐部财务、FFP 与董事会](../tracks/t26_club_finances_ffp_board/out/REPORT.md)
- [T26 赛事规则、奖项与国际赛事](../tracks/t26_competition_rules_awards_intl/out/REPORT.md)
- [T26 合同、经纪人与谈判](../tracks/t26_contract_agent_negotiation/out/REPORT.md)
- [T26 球探、星级与声望](../tracks/t26_scouting_stars_reputation/out/REPORT.md)
- [T27 职位安全、收购与管理层](../tracks/t27_job_security_takeover_backroom/out/REPORT.md)
- [T27 租借与转会报价 AI](../tracks/t27_loan_transfer_offer_ai_engine/out/REPORT.md)
- [T27 转会估值](../tracks/t27_transfer_value_0x1605d50_decomp/out/REPORT.md)
- [T27 工作许可与归化系数](../tracks/t27_work_permit_naturalization_coefficients/out/REPORT.md)
- [T28 卫星俱乐部、青训与窗口](../tracks/t28_affiliate_clubs_youth_squads_windows/out/REPORT.md)
- [T28 UEFA 系数与工作许可](../tracks/t28_uefa_coeff_work_permit_0x587f9c0_decomp/out/REPORT.md)
- [T29 合同条款分类](../tracks/t29_contract_clauses_28_kinds_0xa159b0_decode/out/REPORT.md)

### 赛场环境、场馆与世界数据

- [T27 球场、上座率、票务与转播](../tracks/t27_stadium_attendance_ticket_broadcast/out/REPORT.md)
- [T29 球衣、城市、名称与历史数据](../tracks/t29_kits_cities_names_history_pools_atlas/out/REPORT.md)
- [T29 裁判、犯规与红黄牌变量](../tracks/t29_referee_foul_card_var_engine/out/REPORT.md)
- [T29 天气、草皮、主场优势与旅行](../tracks/t29_weather_pitch_home_advantage_travel/out/REPORT.md)

## 状态盘点与解释

- T25–T36 的 87 轨汇总数字以[统一审计 JSON](T25_T36_UNIFIED_REGRESSION_AUDIT.json)与其总报告为准：审计记录 87/87 有报告、DONE 和 verify 结果，74 项 `verify_pass=true`、13 项 `false`。审计生成于 2026-12-04 15:09，本次没有复跑。
- T37 是之后新增的 14 条轨道；本次目录检查确认每条有 REPORT、DONE 和 verify_result，但没有统一汇总审计，不能把 T25–T36 的 74/87 数字延伸到 T37。
- T01–T21 的[轨道索引](../tracks/README.md)登记了 27 条带 DONE 记录的轨道/子轨道；状态沿用其历史文档，没有在本次重新运行。
- [T38 授权书](../runtime/t38/AUTHORIZATION.md)生效于 2026-12-04 16:50，晚于 T25–T36 总报告的审计生成时间；历史报告记录的只读采集方式仍然有效，但当前动态操作授权以 T38 为准。
- 报告、DONE、验证 JSON 和日志各有不同用途。文件存在不等于本次已检查内容或重新运行；静态/离线验证也不等于全部游戏行为已闭合。

## 其它文档族

- **runtime/**：阶段性现场笔记，结论具有时间和版本边界；当前授权入口见 runtime/t38/AUTHORIZATION.md。
- **prompts/**：任务范围与计划提示，不是结果。
- **logs/**：自动化输出和运行记录；先看对应报告，再查日志。
- **work/**：工作产物与中间文件。不要把中间文件当作稳定的项目入口。
- **scripts/**、**lib/**：支撑工具和代码；本次整理只更新导航文档，没有运行这些工具或修改分析代码。
