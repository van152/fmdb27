# W5-19｜FM27 比赛评分（Match Rating 1.0–10.0）、隐藏属性稳定性（Consistency）与大赛发挥（Important Matches）引擎深度闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_19_fm27_match_rating_and_player_form_engine`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_19.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
彻底替代 Wave 1 `w1_09`（原 `luna` 仅做基础统计，未反汇编比赛引擎内评分累加器与隐藏属性扰动公式），直接对 `<fm-dynamic>\bin\game_plugin.dll`（ImageBase `0x180000000`）进行机器码级逆向：
1. **比赛评分（Match Rating）累加与归一化引擎**：
   - 定位赛中及赛后球员评分（`1.0–10.0` / 内部整数刻度 `0–100`）的基线分（如出场默认 `6.5` 或 `6.7`）、各项场上事件加减分表（进球、助攻、关键传球、射正、拦截、抢断、扑救、失误致丢球、乌龙、红黄牌、点球罚失/扑出）；
   - 定位出场时间不足（如替补出场 <15 分钟）不予评分的阈值及全场最佳（Player of the Match）评选tie-breaker。
2. **隐藏属性 `Consistency`（稳定性）与 `Important Matches`（大赛发挥）真实消费公式**：
   - 定位赛前/赛中读取球员 `Consistency` 与 `Important Matches`（确认在 `ACTUAL_PLAYER` 54 项属性块内的精确索引）的消费函数；
   - 提取精确的随机扰动分布（多少概率触发状态波动、影响哪些属性——是否只影响技术/精神而不影响身体、波动幅度的上下限公式，以及什么是“大赛”的赛事重要度/德比/淘汰赛门槛）。
3. **交付**：`reimpl_rating_consistency.py`、`verify_w5_19.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
