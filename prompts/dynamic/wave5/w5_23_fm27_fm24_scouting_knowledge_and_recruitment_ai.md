# W5-23｜FM27 + FM24 球探派遣、知识度衰减、推荐评级（A+..E）与球探招募 AI 深度闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_23_fm27_fm24_scouting_knowledge_and_recruitment_ai`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_23.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
在 `W1-06`（星级 11–20 档码、PA 年龄折算、知识度 `21/71/100`、JPA `0.35f`、JPP 青年上限）与 `W4-06`（FM24/27 星级 7,344 次重放全一致）基础上，直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），把整个球探与招募引擎彻底闭环：
1. **球探知识度（Scouting Knowledge `0..100`）增长与衰减公式**：
   - 定位球探单次观赛/派遣报告增加多少知识度、球探 `Adaptability` / 国家熟悉度 / 球探包（Scouting Package）对知识度获取速率的乘数，以及长时间不关注后知识度的日/月衰减公式。
2. **球探推荐总评（Recommendation Score `0..100` / `A+..E` 评级）公式**：
   - 拆解球探报告总分如何综合球员 CA/PA 星级、年龄、身价/要价性价比、性格（Pros/Cons）、伤病倾向、大赛发挥、战术适配度与薪资要求，以及 `A+ / A / B / C / D / E` 精确分段门槛。
3. **FM24 vs FM27 球探/招募系统代际对比**：核对关键阈值、知识度衰减与推荐分权重在两代之间是否原样继承或调整。
4. **交付**：`reimpl_scouting_recruitment.py`、`verify_w5_23.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 单次输出勿超 200 KB；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
