# T02 — FM27 物理引擎、新版双阵型 `.tac`/`.stra`、比赛事件 & 199 个官方 xG 回归模型深度逆向

先阅读 `<fm27game>\AGENTS.md` 并严格遵守所有只读边界与隔离规则。

## 任务目标（深度长任务）
你是 **Track 02** 负责人，独占写路径：`scripts/t02_verify.py`、`tracks/t02_physics_tactics_xg/`。
注意：不要依赖或修改 Track 01 正在写的 `lib/jsb_codec.py`；你在自己目录内可以写独立的轻量 `.jsb` 读取器（用于解析 `expected_goals` 下的 199 个 `.jsb` 模型），保持 100% 独立无冲突。

你的任务是彻底拆解 `<steam-lib>\steamapps\common\Football Manager 27\shared\data\simatch.fmf` 中除核心权重表之外的四大重头戏：
1. **`simatch/physics/`（2 个文件）** & **`simatch/events/`（2 个文件）**：
   - 完整解包并解析 `physics` 下的 `.cfg` / `.bta`（或其他格式）以及 `events` 下的配置文件。
   - 如果是文本/XML/二进制参数表，提取全部参数名、默认值、分段结构、物理含义（球速、摩擦、空气阻力、弹跳、AI 决策阈值、裁判/犯规事件定义等），并评估 FM27 Match Engine Mod 的精确可调参数面。
   - 对非明文二进制文件（如 `.bta`），分析其文件头、魔数、结构区块、字符串/浮点数组，给出格式规范并尽可能实现无损解析与重建。
2. **`simatch/tactics/`（90 个 `.tac` + 11 个 `.stra` + 其余文件）**：
   - 彻底逆向 FM27 新版 `.tac`（战术文件）和 `.stra`（策略文件）的二进制格式！
   - 重点关注 FM27 全新的 **有球阵型（In-Possession）与无球阵型（Out-of-Possession）双阵型**、球员角色/职责、球队指令、定位球配置是如何在 `.tac` 中编码的。
   - 编写解析器批量解析全部 90 个官方内置 `.tac` 和 11 个 `.stra`，输出全量阵型与角色清单，并验证解析覆盖率（如果结构完全闭合，验证往返 `diff=0`）。
3. **`simatch/expected_goals/`（199 个官方 xG 模型 `.jsb`）**：
   - 解码全部 199 个 xG 模型文件！
   - 梳理目录树与版本号（如 `24_5_2_2` 等各版本模型的演进差异）、按射门类型分类（运动战、头球、任意球、点球、单刀、远射等）。
   - 汇总全部特征名（`normalised_distance`, `fraction_of_goal`, 角度、防守压迫、身体部位等）及系数权重分布，还原 **FM27 官方 xG 的真实数学公式（逻辑回归 / 线性组合 + sigmoid）**，并对比各射门类型的 Top 正向/负向影响特征！

## 必须交付物
1. `<fm27game>\scripts\t02_verify.py`（支持 `--build` 和 `--selftest`，断言全部 199 个 xG 模型、90 个 `.tac`、11 个 `.stra`、physics/events 全部成功解析，`RC=0`）。
2. `<fm27game>\tracks\t02_physics_tactics_xg\out\physics_events_spec.json`
3. `<fm27game>\tracks\t02_physics_tactics_xg\out\tac_format_spec.json`（含 `.tac`/`.stra` 格式规范与 90 套官方战术摘要）
4. `<fm27game>\tracks\t02_physics_tactics_xg\out\xg_models_summary.json`（199 个模型的版本矩阵、特征全集、系数统计）
5. `<fm27game>\tracks\t02_physics_tactics_xg\out\REPORT.md`（简体中文深度技术报告，重点讲清：物理引擎可调参数、新版双阵型 `.tac` 结构、官方 xG 公式与特征排名）。
6. `<fm27game>\tracks\t02_physics_tactics_xg\out\DONE.md`

完成后请运行 `py -V:3.12 -B scripts/t02_verify.py --selftest` 确认 `RC=0` 后再结束。
