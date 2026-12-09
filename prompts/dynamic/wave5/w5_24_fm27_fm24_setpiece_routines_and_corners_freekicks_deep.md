# W5-24｜FM27 + FM24 定位球战术（角球/任意球/界外球）、争顶公式与定位球教练引擎跨代深度闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_24_fm27_fm24_setpiece_routines_and_corners_freekicks_deep`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_24.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
在 `W3-A3` 与 `W4-05`（已确认定位球评分 `2×主+次+trunc(技/5)` 与界外球 `×4+200` / `-1000111`）基础上，直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），把定位球引擎拆透到机器码级：
1. **角球/间接任意球争顶与站位结算**：
   - 定位禁区内争顶（Aerial Duel）公式，提取 `Jumping Reach`、`Heading`、`Bravery`、`Strength`、`Anticipation`、`Positioning`、身高（`+0x22E`）与区域盯防 vs 人盯人（Zonal vs Man Marking）的精确权重；
   - 提取近门柱/远门柱/点球点/禁区外战术的球路落点误差与抢点优先公式。
2. **直接任意球射门公式（弧线/越人墙/距离衰减）**：
   - 定位直接任意球射门轨迹与进球/人墙封堵判定函数（`Free Kick Taking`、`Technique`、`Long Shots`、`Decisions`、人墙人数与门将站位）。
3. **定位球教练（Set Piece Coach）与赛前演练增益**：
   - 定位 FM24 新增的定位球教练属性与定位球熟练度对定位球威胁/防守的精确加成，并对比 FM24 vs FM27 常数差异。
4. **交付**：`reimpl_setpieces_deep.py`、`verify_w5_24.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
