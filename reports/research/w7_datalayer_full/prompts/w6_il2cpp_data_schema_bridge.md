# W6 — FM27 v27.0.1 IL2CPP 数据模型、全量枚举与 C#↔Native 数据层契约总图

## 目标
在主开发仓库 `<BYOG_PATH> 中，针对 `<BYOG_PATH> v27.0.1` 的 `global-metadata.dat`、`il2cpp.usym`、`GameAssembly.dll` 以及 `fm_Data\Plugins\x86_64\game_plugin.dll`，构建权威的《FM27 v27.0.1 数据层类型、枚举与桥接契约总典》：`
1. 在 `v27.0.1` 上全量解码 IL2CPP v39 的全部程序集、类型、字段、方法与全部枚举（~2,143 枚举 / ~19,340 成员），输出按领域分类的结构化 JSON 字典（Person/Attributes/Training/Tactics/Match/Club/Comp/Transfer/Finance/Save/UI）。
2. 系统梳理 C# ↔ `game_plugin.dll` 的完整数据层 ABI 契约：
   - 全部 282/284 个 `game_plugin.dll` 导出函数与 `GameAssembly.dll` 侧 P/Invoke / 编组结构体一一对齐；
   - 梳理属性反射系统（`GetPropertiesInternal` / 属性 ID / 数据对象句柄 / 事件 ID）的完整数据流；
   - 提取 `v27.0.1` `game_plugin.dll` 中与数据层直接相关的静态表/字符串锚点（属性 ID 54 项、训练课程 ID、存档/数据库/JSB 读取器入口），并清晰划定“数据层 vs 原生算法层”的精确边界。
3. 产出机器可读的枚举/结构体/ABI 契约 JSON、可复跑脚本与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<BYOG_PATH>`
- 目标目录（只读）：
  - `<BYOG_PATH> v27.0.1\fm_Data\il2cpp_data\Metadata\global-metadata.dat`
  - `<BYOG_PATH> v27.0.1\fm_Data\il2cpp_data\il2cpp.usym`
  - `<BYOG_PATH> v27.0.1\GameAssembly.dll`
  - `<BYOG_PATH> v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
- 已有解码库与报告（优先复用）：
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
  - `<BYOG_PATH>`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- 所有代码、总字典 JSON 与最终报告 `REPORT.md` 均写入：
  `<BYOG_PATH>`
