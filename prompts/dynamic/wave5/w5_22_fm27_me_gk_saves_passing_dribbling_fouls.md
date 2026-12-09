# W5-22｜FM27 比赛引擎专项深挖：门将扑救判定、传球目标与误差锥、1v1 盘带/抢断与犯规吃牌机器码闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_22_fm27_me_gk_saves_passing_dribbling_fouls`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_22.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
承接 `W5-03`（已完成射门/xG 锚点与基础校验），把 `<fm-dynamic>\bin\game_plugin.dll`（ImageBase `0x180000000`）比赛引擎区 `0x4700000–0x49B0000` 中最核心的 3 块场上对抗逐指令拆透：
1. **门将扑救与出击结算（GK Save / Rush Out）**：
   - 定位门将扑救判定函数，提取 `Reflexes`、`Handling`、`One on Ones`、`Aerial Reach`、`Command of Area`、`Positioning`、`Agility` 及身高（`+0x22E`）对扑救覆盖半径、扑出/脱手/没收分支的精确公式或权重系数。
2. **传球目标评分与传球误差模型（Passing Decision & Error）**：
   - 定位传球（短传/直塞/长传/传中）候选目标打分与传球落点误差函数，提取 `Passing`、`Vision`、`Technique`、`Crossing`、`Decisions`、`Flair`、距离/角度/防守压迫的影响系数。
3. **1v1 盘带过人 vs 抢断拦截 & 犯规/黄红牌判定（Dribble / Tackle / Foul / Card）**：
   - 定位盘带（`Dribbling`/`Agility`/`Pace`/`Acceleration`/`Flair`）对抗抢断/盯人（`Tackling`/`Marking`/`Positioning`/`Anticipation`/`Strength`）的结算函数，以及犯规触发、裁判严厉度、黄牌/直红（DOGSO / 危险铲球）判定公式。
4. **交付**：`reimpl_gk_pass_duels.py`、`verify_w5_22.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
