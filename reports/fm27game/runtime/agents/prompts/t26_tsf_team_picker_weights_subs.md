# Track T26-08: FM27 首发排阵 40 因子权重表（TSF）与临场换人/体能轮换阈值精确解码

你是 FM27 资深逆向工程师。目标：**在前序 `t26_ai_manager_squad_tactics` 已锚定的关键入口基础上，结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存采样（PID 2436）**，彻底拆解 FM27 AI 首发排阵与临场换人的精确数学模型：

## 已有精确锚点（直接从这里深挖，省去重复搜索！）
- 参考报告：`<fm27game>\tracks\t26_ai_manager_squad_tactics\out\REPORT.md` 与 `ai_manager_catalog.json`
- **首发排阵评分入口**：`0x1200F0`（TSF，大小 `0x789`），读取 `WEIGHTS` 表（`0x588FF88` / `0x50AAD69`），遍历 40 项因子表 `0x50AB468`（`qword[40]`，`simatchshared::TSF_*`），相邻常量区 `0x50AB080`–`0x50AB468`。
- **已验证实机单件**：`MANAGER_MANAGER` `0x587C6E8`、`TACTICS_MANAGER` `0x586F940`、`TACTIC_SERVER` `0x587C588`、`PLAYER_INSTRUCTIONS_MANAGER` `0x587C560`、`TEAM_BLEND_MANAGER` `0x587C548`、`MATCHDAY_MANAGER` `0x586B518`、`MATCH_COORDINATOR` `0x586B690`。

## 核心任务清单
1. **完整反汇编 `0x1200F0` 及所有上下游调用者/被调者**：
   - 提取全部 40 个 `simatchshared::TSF_*` 因子名称、枚举索引（0..39）、以及在 `0x588FF88`（实机运行时内存！）中不同 `TEAM_PICKING_STYLE`（`TPS_*`）对应的真实权重矩阵！
   - 还原每个主要因子（CA、Condition 体能、Match Sharpness 锐度、Morale 士气、Form 状态、Position Ability 位置熟练度、Agreed Playing Time 承诺上场时间、Rest Promises 轮休承诺等）如何参与总分计算。
2. **比赛内 AI 临场换人与战术调整引擎**：
   - 搜索 `SUBSTITUTION`（`0x520FF71`）、`SUB_REASON`、`MAKE_SUBSTITUTION`、`TIRED`、`FATIGUE`、`TACTICAL_CHANGE`、`MENTALITY` 相关 RTTI/vtable/字符串 xref。
   - 反汇编至少 2–3 个真实 AI 换人/体能判定函数，还原真实分钟阈值、体能百分比阈值、黄牌/低分/落后追分触发常量。
3. **实机只读验证脚本**：
   - 编写 `verify_tsf_subs_live.py`，在实机 `fm.exe` (PID 2436) 中只读 dump `0x588FF88` 运行时 `TEAM_PICKING_STYLE` 权重矩阵 + `0x50AB468` 40 因子表，并用抽样球员检验评分单调性，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道。
2. 所有权重、公式、常量、RVA 必须有真实反汇编与实机内存交叉验证，未解项诚实写入未解边界。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_tsf_team_picker_weights_subs\out\`）
1. `REPORT.md`
2. `tsf_weights_subs_catalog.json`（含完整 40 因子 × 各 `TPS_*` 风格权重矩阵）
3. `verify_tsf_subs_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
