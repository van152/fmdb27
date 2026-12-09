# T03 — FM27 Unity IL2CPP 前端架构、UI 皮肤管线 & `game_plugin.dll` 桥接 API 全测绘

先阅读 `<fm27game>\AGENTS.md` 并严格遵守所有只读边界与隔离规则（特别注意：绝对不启动 `fm.exe`，绝对不尝试脱壳或动态调试 `game_plugin.dll`）。

## 任务目标（深度长任务）
你是 **Track 03** 负责人，独占写路径：`scripts/t03_verify.py`、`tracks/t03_il2cpp_unity_bridge/`。
FM27 是 SI 首次全面转向 Unity + IL2CPP 的版本。游戏目录里保留了完整的：
- `fm_Data/il2cpp_data/Metadata/global-metadata.dat`（~15 MB）
- `fm_Data/il2cpp_data/il2cpp.usym`（~84 MB）
- `GameAssembly.dll`
- `fm_Data/StreamingAssets/aa/` 下的 Addressables `catalog.*` 和 `settings.json`
- `fm_Data/ScriptingAssemblies.json` & `RuntimeInitializeOnLoads.json`

你的任务是**纯静态**编写 Python 解析器，把 FM27 的 Unity 前端架构和原生 C++ 模拟引擎之间的通信接口彻底测绘清楚：

## 具体工作项
1. **解析 `global-metadata.dat`（纯 Python 静态解析器）**：
   - 解析 IL2CPP metadata header（sanity `0xFAB11BAF`、version 号、各表 offset/size）。
   - 解析 `images`（所有程序集名）、`typeDefinitions`（全部命名空间 + 类名 + 成员数量）、`methods`（方法名）、`fields`（字段名）、`stringLiterals`（提取关键字符串常量）。
   - 统计 FM27 自研命名空间分布（如 `SI.*`, `FM.*`, `Match.*`, `UI.*`, `Skin.*`, `Tactics.*`, `Database.*` 等）。
2. **解析 `il2cpp.usym`（84 MB）与 `GameAssembly.dll` 导入/导出信息**：
   - 识别 `il2cpp.usym` 的文件格式（Unity USYM v2/v3 符号表），提取关键符号与源码路径线索（如果有）。
   - 重点挖掘 **Unity C# ↔ `game_plugin.dll` 的桥接层**（所有 P/Invoke / `DllImport` / `Extern` / NativeBridge 类与方法名、回调事件名、数据结构 DTO 命名）。
3. **测绘 FM27 Unity UI & 皮肤（Skinning / UI Toolkit）架构**：
   - 从 metadata 类定义 + `StreamingAssets/aa/settings.json` + `catalog.*` 中，梳理出 FM27 是如何组织 UI 界面、USS 样式表、UXML 布局、Theme/Skin 切换、Localization 绑定和 Addressables 热加载的。
   - 明确回答社区最关心的技术问题：**FM27 做自定义 UI 皮肤 / 自定义面板的精确技术路径是什么？哪些资产在 Addressables 里可替换，哪些逻辑在 IL2CPP 里？**

## 必须交付物
1. `<fm27game>\scripts\t03_verify.py`（支持 `--build` 和 `--selftest`，校验 metadata header、assembly/type/method 数量、bridge API 列表与 JSON 产物一致性，`RC=0`）。
2. `<fm27game>\tracks\t03_il2cpp_unity_bridge\out\metadata_summary.json`（版本、程序集清单、SI/FM 命名空间 Top 排行、核心类清单）。
3. `<fm27game>\tracks\t03_il2cpp_unity_bridge\out\game_plugin_bridge_api.json`（Unity ↔ `game_plugin.dll` 原生桥接类与方法目录）。
4. `<fm27game>\tracks\t03_il2cpp_unity_bridge\out\ui_skin_architecture.json`（UI Toolkit / Skin / Theme / Addressables 加载管线清单）。
5. `<fm27game>\tracks\t03_il2cpp_unity_bridge\out\REPORT.md`（简体中文深度架构报告，附核心类图/调用层级与 FM27 皮肤/插件开发可行性路线图）。
6. `<fm27game>\tracks\t03_il2cpp_unity_bridge\out\DONE.md`

完成后请运行 `py -V:3.12 -B scripts/t03_verify.py --selftest` 确认 `RC=0` 后再结束。
