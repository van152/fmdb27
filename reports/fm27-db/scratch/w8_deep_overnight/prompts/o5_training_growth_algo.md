# O5 — FM27 v27.0.1 训练课程权重与人物属性成长算法静态逆向

## 目标
攻克整个项目最核心的未解问题之一：**FM27 人物属性成长与训练权重机制**（纯离线静态逆向 `v27.0.1` `game_plugin.dll`）：
1. 从已确认的训练锚点切入（59/62 门训练课程 ID 字符串、`training_sessions.jsb` / `training_schedule_templates.jsb` / `constants` 加载路径、`TRAINING_MANAGER` 虚表、54 项属性 ID 表），定位 `v27.0.1` `game_plugin.dll` 中加载与消费训练课程的核心函数族。
2. 沿调用链与反汇编深入追踪：
   - **训练课程 → 属性的数值权重表**是否存在于 `.rdata` 静态浮点/整数数组或代码逻辑中；
   - 每周/每日训练执行时，如何计算属性增量、体能（condition）、疲劳（fatigue）、伤病风险、比赛锐度（sharpness）与士气（happiness）；
   - 年龄曲线、职业素养/雄心/决心（隐藏人格 8 项）、教练星级、设施等级、比赛出场时间对属性成长与 CA/PA 逼近的影响路径。
3. 尽可能将关键函数反汇编并还原为伪代码/Python 复现模型，注明每个常量与偏移的准确 `v27.0.1` RVA 证据，产出 `REPORT.md` 与结构化 JSON。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标二进制与数据（只读）：
  - `<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
  - `<game-root>\Football Manager 27 v27.0.1\data\game_simulation\training.fmf`
  - `<game-root>\Football Manager 27 v27.0.1\data\game_simulation\constants.fmf`
- 已有研究资产：
  - `<fm27-db>\fm27game_import\runtime\fmf_out\`（已解出的训练 JSON）
  - `<fm27-db>\fm27game_import\tracks\t21b_attr_space\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t21c_training_growth\out\REPORT.md`
  - `<fm27-db>\scratch\w7_datalayer_full\w6_il2cpp_data_schema_bridge\out\training_session_ids.json`
  - `<fm27-db>\scratch\w7_datalayer_full\w6_il2cpp_data_schema_bridge\out\plugin_attribute_ids.json`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<fm27-db>\scratch\w8_deep_overnight\o5_training_growth_algo\out\`
