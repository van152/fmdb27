# W5-32｜FM27 + FM24 AI 首发 11 人选人评分、轮换（`Nrot`）、出场时间承诺与赛程密集休息引擎跨代闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_32_fm27_fm24_ai_squad_selection_rotation_and_playing_time`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_32.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），彻底拆解 AI 主帅每场比赛前如何排兵布阵：
1. **AI 首发 11 人与替补席选人打分公式**：
   - 定位选人评分函数，提取球员当前能力（CA/位置熟练度 `pos15`）、体能（Condition）、比赛锐度（Sharpness）、近期评分（Form）、士气（Morale）、年龄/潜力（培养小妖倾向）、身价/声望与红黄牌停赛风险的精确权重。
2. **赛程密集轮换（`Nrot`）与梯队提拔逻辑**：
   - 结合 `W3-A2` 实测的 3,000 名职员 `Nrot`（Squad Rotation 1–20，中位 11），定位主帅 `Nrot` 与赛程间隔天数、赛事重要度（联赛/欧冠 vs 国内低级别杯赛）如何决定轮换人数与替补/U21 提拔门槛。
3. **出场时间层级（Agreed Playing Time：Star Player → Breakthrough Prospect）与不满触发阈值**：
   - 定位各出场时间等级对应的期望首发/出场比例（如 Star Player ≥80%? Regular Starter ≥50%?）、统计窗口（最近 N 场/N 天）以及触发球员抱怨/要求转会的违约红线；并对比 FM24 vs FM27 常数差异。
4. **交付**：`reimpl_ai_selection_rotation.py`、`verify_w5_32.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证；单次输出勿超 200 KB。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁触碰 `.arch`；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
