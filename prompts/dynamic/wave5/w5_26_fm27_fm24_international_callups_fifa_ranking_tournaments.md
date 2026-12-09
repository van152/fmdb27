# W5-26｜FM27 + FM24 国际足联世界排名（FIFA Ranking）、双国籍归化、国家队选人与洲际大赛分档引擎跨代闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_26_fm27_fm24_international_callups_fifa_ranking_tournaments`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_26.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
在 `W4-09`（已破获国家队意愿不等式 `T - O ≥ H - 8×(250 - a)`）基础上，直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），彻底拆解国家队宏观引擎：
1. **FIFA 世界排名积分算法**：定位世界排名更新函数，核实是否采用 FIFA Elo 公式 `P = P_before + I * (W - W_e)`（含各赛事权重 `I`：友谊赛/国联/预选赛/大赛正赛、淘汰赛负场不扣分、点球大战 `0.75/0.5` 等）并比对 FM24 vs FM27 常数差异。
2. **双国籍与归化选择逻辑**：定位双国籍球员接受/拒绝某一国家队征召及永久锁定国际足联会籍（正式比赛出场 / U21 年龄门槛）的精确分支条件。
3. **国家队 23/26 人大名单与首发选人评分**：提取 AI 国家队主帅如何综合球员 CA、声望、状态/近期评分、位置缺口、年龄（U21 vs 成年队分流）与伤病状态完成大名单筛选。
4. **交付**：`reimpl_intl_fifa.py`、`verify_w5_26.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
