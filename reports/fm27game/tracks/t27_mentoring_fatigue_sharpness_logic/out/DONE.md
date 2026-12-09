# T27-13 DONE — FM27 Mentoring / Jadedness / Condition / Sharpness 原始逻辑逆向

## 状态
**全部 5 个交付物已落盘，实机只读验证通过。**

## 交付文件（`tracks/t27_mentoring_fatigue_sharpness_logic/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 全量逆向报告：单件/RTTI/字段偏移/每日更新/传帮带/训练强度/验证结果/证据边界 |
| `mentoring_fatigue_catalog.json` | ✅ | 结构化目录：偏移、单件、RTTI 类、训练会话、强度系数、公式假说、限制项 |
| `verify_mentoring_fatigue_live.py` | ✅ | 只读实机验证脚本（t25_live_broker，PID 2436） |
| `verify_result.json` | ✅ | 实机验证结果，`all_checks_passed = true` |
| `DONE.md` | ✅ | 本文 |

## 实机核验结论（PID 2436，fm.exe，game_plugin.dll 基址 0x7FF9BBE50000）

- 存档日期 `2027-d305`；球员 32,881 / 俱乐部 19,064 / 职员 20,719（与 prompt 基线一致）。
- `TRAINING_MANAGER` 全局槽 `0x586BEE8` -> 实机指针 `0xAFD2F6B600`；双 vptr `0x4E8C678` / `0x4E8C688` 与静态反汇编（ctor `0x016C2EC0`）完全一致。
- **字段偏移在全部 32,881 名球员上逐名只读确认**：
  - `match_sharpness` = `0x258` (u16)，值域 2700–10000，0–10000 内部标度。
  - `jadedness` = `0x25A` (i16)，值域 −500–510，**下限 −500 确认**（32,881/32,881 ≥ −500）。
  - `condition` = `0x25C` (u16)，值域 1400–10000，0–10000 内部标度。
  - 此外 `natural_fitness 0x191`、`stamina 0x184`、`determination 0x192`、`morale 0x26C`、`CA 0x264`、`PA 0x266`、人格块 `0x2F8` 均确认。
- `all_checks_passed = true`；远超要求的 1,500+ 球员（实际 32,881）。

## 传帮带（Mentoring）
- RTTI 全表 **无独立 MENTORING/TUTOR 单件类**；传帮带承载单件为 `TRAINING_MANAGER` / 球队训练单元（阴性发现已诚实记录，未编造）。
- 可见类：`MENTORING_GROUP_UI_HANDLER(_SERVER)`、`MENTORING_ROUNDUP_NEWS`、`TEAM_SET_RECOMMENDED_MENTORING_GROUPS_ACTION`、`TEAM_TRAINING_MENTORING_UNIT_CHANGE_ADVICE_SUGGESTION`、`PLAYER_IS_IN_TRAINING_MENTORING_UNIT_RULE`。
- 传帮带收敛速率与 PPM 传承概率表：**未完成分支级反汇编，报告中标注为重建假说，不伪造常量**。

## 体能 / 锐度 / 长期疲劳每日更新
- 实机分布已确认（condition 高位集中、sharpness 2700–10000、jadedness 卡 −500 下限）。
- 精确每日恢复系数与强度四级（No Pitch/Half/Normal/Double）乘数表：**分支级反汇编待完成，标注为重建假说**。
- 涉及输入偏移均已实机确认：`natural_fitness 0x191`、`stamina 0x184`、`determination 0x192`、`professionalism 0x2F8+4`、`club_intensity 0x1F3`、`training_load 0x1FE`。

## 安全红线
未附加调试器、未下断点、未挂起线程、未写入 fm.exe 内存、未全进程 dump；全部实机访问通过 `t25_live_broker` 只读单通道。

## 建议后续
对 `0x016DB2A0`（accumulate_player_training）、`0x016CDA10`（TRAINING_MANAGER::handle_event）及 `db::PLAYER` 每日更新函数做完整分支级反汇编，将报告 §4.3/§5/§6 的重建假说替换为带指令引用的已证实公式。
