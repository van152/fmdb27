# Track T29-06: FM27 已还原原始逻辑公式参考库（Python 可执行引擎）与 .jsb 完整参数表导出

你是 FM27 资深逆向与引擎架构工程师。在过去数小时的 T25–T29 多波次逆向中，本仓库已经通过真实反汇编与实机 PID 2436 验证，完整还原了一大批 FM27 原始游戏逻辑公式与权重表！

本任务目标：**整合本仓库已实证的原始公式与 `.jsb` 权重表，产出一个干净、零猜测、可独立执行的 Python 参考引擎库 `fm27_original_formulas.py` + 完整 `.jsb` 权重导出 JSON，并在实机 `fm.exe`（PID 2436）上端到端验证每一个模块的精度与一致性！**

## 需要整合的已实证原始逻辑模块（直接读取对应目录的已有产出，严禁编造！）
1. **CA / RCA 引擎（15×54 权重表 + 101 次阻尼不动点求解器 `0x017590D0`）**：
   - 来源：`tracks\t25_ca_rca_engine\out\weights_extracted.json` 与 `verify_rca_live.py`
2. **俱乐部预算分配（`0x1475350`）、赞助分季（`0x143CAA0`）与董事会信心权重（`0x21CBDD0`）**：
   - 来源：`tracks\t26_club_finances_ffp_board\out\finance_board_catalog.json` 与 `REPORT.md`
3. **合同基础周薪上限（`0x24136A0`）与续约加薪（`0x2413CA0`: `×1.1f`）+ 身价滞后裁剪（`0x1407F20`）**：
   - 来源：`tracks\t26_contract_agent_negotiation\out\DONE.md`、`tracks\t27_transfer_value_0x1605d50_decomp\out\transfer_formula_catalog.json`
4. **更衣室氛围/不满公式（`0x154BF92`）、社交圈配对阈值（`avg>=150`）与 75 项承诺理由枚举（`0x4186590`）**：
   - 来源：`tracks\t26_promises_dynamics_hierarchy\out\dynamics_promises_catalog.json`
5. **战术熟练度增减（`TEAM_BLEND_MANAGER 0x3772130`）与大器晚成触发器（`0x037757A0`）**：
   - 来源：`tracks\t26_match_physics_jsb_setpieces\out\tactics_setpieces_catalog.json`、`tracks\t27_progression_late_bloomer_decline\out\progression_catalog.json`
6. **比赛引擎 `.jsb` 参数表（`player_ratings_data`、`momentum_weightings_data`、`weights.jsb` 4×40 TSF 首发权重矩阵）**：
   - 来源：`tracks\t28_simatch_jsb_tables_full_extract\out\jsb_match_tables_catalog.json`、`tracks\t26_tsf_team_picker_weights_subs\out\tsf_weights_subs_catalog.json`
7. **随机人 560 模板与 15 位置分布**：
   - 来源：`tracks\t28_newgen_template_560_and_dynamic_rep\out\newgen_template_catalog.json`

## 必须产出的文件（全部写入 `<fm27game>\tracks\t29_fm27_formulas_reference_lib\out\`）
1. `fm27_original_formulas.py`：干净、模块化、带完整 docstring 与 RVA 溯源注释的 Python 3.12 公式参考库（每个函数注明对应 `game_plugin.dll` RVA！）
2. `unified_formulas_catalog.json`：汇总全部已实证公式、RVA、常量与 `.jsb` 核心权重表的统一机读总表
3. `verify_formulas_lib_live.py`：端到端只读实机测试脚本（在 PID 2436 上调用 `fm27_original_formulas.py` 各模块做真实数据核验）
4. `verify_result.json`：端到端验证结果（确保 100% PASS）
5. `REPORT.md` 与 `DONE.md`：使用指南与验证摘要

## 安全红线
仅只读访问 PID 2436（通过 `t25_live_broker.py`），严禁写内存/调试器/全 `.text` 反汇编，所有常量必须严格溯源到前序已验证目录。请自主推进直到全部交付物落盘且验证 100% 通过！
