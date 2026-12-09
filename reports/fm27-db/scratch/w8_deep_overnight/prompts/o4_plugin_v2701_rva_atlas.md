# O4 — FM27 v27.0.1 `game_plugin.dll`（399 MB）静态函数图谱与跨版本锚点迁移基座

## 目标
早期 T21 分析针对的是旧构建（406,938,072 B），与当前 `<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`（399,216,640 B）约有一半 RVA 已漂移。本任务离线构建 `v27.0.1` 专属的完整静态逆向基座：
1. 全面剖析 `v27.0.1` `game_plugin.dll` 的 PE 节表、异常目录（`RUNTIME_FUNCTION` 函数边界全表）、导出表、导入表、RTTI/虚表（`??_7...` / `CompleteObjectLocator`）与 `.rdata`/字符串池。
2. 建立全量 `RVA → RIP-relative 字符串引用 / 虚表引用 / 调用图（caller/callee）` 索引，并自动按子系统聚类（Training、Attributes/CA/PA、Match Engine/xG/Ratings、Transfers/Finance、Regen/Scouting、Database/Save I/O、Tactics）。
3. 将 `fm27game_import/tracks/t21*` 中已验证的全部关键锚点（属性名称函数 `0x035E12C0`、训练课程函数 `0x016F25A0`、`TRAINING_MANAGER` 虚表、CA/PA 初始化等）用字节指纹/字符串指纹精确迁移并校验到 `v27.0.1` 的真实 RVA。
4. 产出可被其它逆向脚本高速查询的 `v2701_plugin_atlas.sqlite`（或 JSON/pickle 索引）、反汇编查询工具脚本与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标二进制（只读）：`<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
- 已有参考与工具：
  - `<fm27-db>\fm27game_import\runtime\NOTES_FM.md`
  - `<fm27-db>\fm27game_import\tracks\t21_plugin_blackbox\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t21b_attr_space\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t21c_training_growth\out\REPORT.md`
  - `<fm27-db>\fm27game_import\tracks\t21d_ca_pa\out\REPORT.md`
  - `<fm27-db>\fm27game_import\scripts\t21_plugin_internals.py`
  - `<fm27-db>\fm27game_import\lib\x64_static_probe.py`
- Python 环境：`py -V:3.12 -B`（可检查是否已装 `capstone` / `pefile` / `numpy`）

## 独立输出目录
- `<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\`
