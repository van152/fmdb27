# W5-27｜FM27 + FM24 快速比赛引擎（QME）全流程：泊松进球、射手/助攻分配、赛果评分与红黄牌伤病跨代闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_27_fm27_fm24_qme_background_sim_and_league_table_engine`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_27.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
在一个 FM 存档中 95% 以上的后台联赛比赛并不走 24 Hz 3D 物理引擎，而是走 **Quick Match Engine（QME）**！在 `W3-A5` / `W4-05`（已确认 QME 共用 MT19937 + Poisson `λ=12.0` 分界）基础上，直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），彻底拆解 QME：
1. **球队攻防实力聚合与预期进球 `λ` 公式**：定位 QME 如何将双方首发 11 人 CA/属性、主场优势（Home Advantage 乘数）、战术/士气/体能汇总为双方预期进球率 `λ_home / λ_away`。
2. **进球数抽样（Poisson `λ=12.0` 分界）与进球者/助攻者分配**：还原从球队总进球数分配到具体前锋/中场/后卫球员的权重公式（Finishing / Position / Attacking Mentality / 点球主罚者）。
3. **QME 红黄牌、伤病与快速 Match Rating 合成**：定位 QME 不跑物理帧时如何生成球员 6.0–10.0 评分、红黄牌（Aggression / Dirtiness）与赛中伤病，并逐项对比 **FM24 vs FM27 QME** 是否原样继承或调整了主场优势/进球率系数。
4. **交付**：`reimpl_qme_engine.py`、`verify_w5_27.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
