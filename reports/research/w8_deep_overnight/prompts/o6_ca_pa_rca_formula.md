# O6 — FM27 v27.0.1 CA / PA / RCA 计算公式与位置属性权重矩阵逆向

## 目标
彻底还原 FM27 v27.0.1 的 **CA（Current Ability）/ PA / RCA（Recommended Current Ability）计算公式与 15 位置×54 属性权重矩阵**：
1. 结合**实库数据反演 + 静态代码逆向**双路印证：
   - **代码路**：在 `v27.0.1` `game_plugin.dll`（及无壳 `editor.exe` 同源逻辑）中定位位置属性权重表、RCA/CA 计算函数、双足（Left/Right Foot）权重与门将/外场球员分流公式、星级换算函数。
   - **数据路**：利用 `people_db.dat` + `basic_people_db.dat` 中 517,459 名真实球员的 54 项属性 + 15 位置 + 真实 `CA` 做大规模统计回归与残差校验，直接验证反汇编得到的权重矩阵与公式误差（目标把预测 RCA 与实库 CA 的拟合误差降到最低并解释异常点）。
2. 产出：
   - 精确的 15 位置 × 54 属性权重矩阵 JSON/CSV（附代码 RVA + 实库回归双重证据）；
   - 可直接运行的 Python `calc_rca(attrs, positions)` 计算器与全库验证脚本；
   - 完整技术报告 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<BYOG_PATH>`
- 目标文件（只读）：
  - `<BYOG_PATH> v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
  - `<BYOG_PATH> v27.0.1\shared\data\database\db\2700\2700_fm\`
  - `<BYOG_PATH> v27.0.1\shared\data\editor.fmf`
- 已有研究资产：
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<BYOG_PATH>`
