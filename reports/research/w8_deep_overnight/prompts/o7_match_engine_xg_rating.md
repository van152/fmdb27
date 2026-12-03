# O7 — FM27 v27.0.1 比赛引擎核心算法逆向（xG / 球员评分 / 动量 / 体能 / OOP 战术修正）

## 目标
从已经完全解出的 `simatch.fmf` 198 个 xG 模型与 18 张核心比赛权重 `.jsb` 表出发，深入 `v27.0.1` `game_plugin.dll` 还原比赛引擎的关键计算链路：
1. 在 `v27.0.1` `game_plugin.dll` 中通过 `.jsb` 文件名、键名（如 xG 8 特征、rating/momentum/oop/fatigue/injury 权重键）精确定位各核心 JSB 表的加载器与消费函数。
2. 深度反汇编并还原以下子系统的核心计算逻辑与公式：
   - **xG 期望进球模型**：17 版本 × 11 射门类型的选择逻辑与 8 特征计算公式；
   - **赛后/实时球员评分（Match Rating）**：各位置基准分、关键事件加减分与权重表的结合方式；
   - **体能消耗、伤病判定、比赛动量（Momentum）与有球/无球（IP/OOP）战术修正**。
3. 产出含准确 `v27.0.1` RVA 证据的伪代码/Python 复现原型、JSB→函数映射图 JSON 与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<BYOG_PATH>`
- 目标文件（只读）：
  - `<BYOG_PATH> v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
  - `<BYOG_PATH> v27.0.1\shared\data\simatch.fmf`
  - `<BYOG_PATH> v27.0.1\shared\data\simatchshared.fmf`
- 已有研究资产：
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH> / `afe_codec.py``
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<BYOG_PATH>`
