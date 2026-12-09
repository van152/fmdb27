# W5-31｜FM27 + FM24 导师组（Mentoring）性格与 PPM 遗传公式、球员性格演化与更衣室层级动力学跨代闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_31_fm27_fm24_mentoring_dynamics_personality_evolution`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_31.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
直接反汇编 `bin\game_plugin.dll`（FM27）与 `bin\fm24\fm.exe`（FM24，严禁触碰 `.arch`），打穿 FM 玩家最关心的养成黑箱——**导师组（Mentoring）与性格/动力学系统**：
1. **导师组影响权重（Significant / Average / Light Influence）计算公式**：
   - 定位导师组评估函数，拆解更衣室层级（Team Leader / Highly Influential / Influential / Other）、年龄差、一线队共同训练、性格差异对导师影响力的精确权重；
   - 提取决心（Determination）及 8 项隐藏性格属性（Professionalism、Ambition、Loyalty、Pressure、Sportsmanship、Temperament、Controversy、Adaptability）的月/周偏移公式与触发概率。
2. **导师组 PPM（习惯动作）遗传概率与冲突门控**：
   - 结合 `W5-07` 已确认的 `+0x348` 64 位 PPM 掩码与 41 对冲突规则，定位导师向徒弟传递 PPM 的判定函数、成功概率与位置/属性门控。
3. **更衣室层级（Squad Hierarchy）与主帅支持度（Managerial Support）**：
   - 定位球员晋升为 Team Leader / Highly Influential 的条件（在队年限、出场数、声望、Leadership、Teamwork），以及 FM24 vs FM27 在导师组/动力学公式上的代际差异。
4. **交付**：`reimpl_mentoring_dynamics.py`、`verify_w5_31.py`、`verification.json`（含 `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`）与 `REPORT.md`。

## 通用工程规范
- 必须使用 **`py -3.14`** 运行全部脚本与验证；单次输出勿超 200 KB。
- 权威真值表：`<fm-dynamic>\docs\TRUTH_TABLE.md`。
- 严禁触碰 `.arch`；每条结论标 `[L3-静态反汇编确认]` / `[L4-真机动态实锤]` / `[待进一步动态验证]`。
- 确保 `REPORT.md` 与 `verification.json` 均非空落盘后再结束。
