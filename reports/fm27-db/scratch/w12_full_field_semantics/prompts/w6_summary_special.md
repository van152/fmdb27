# 任务：`summary.dat` (32 bodies / 5.2 MB opaque) + `server_db`/`client_db` 全部 23 个特殊成员语义彻底破译

## 目标
把 FM27 (`2700_fm`, DB version 4000) 中目前仍为黑盒/opaque 的容器成员彻底破译出完整字段语义：
1. **`summary.dat`**（5.7 MB，32 个 bodies，含约 5.2 MB opaque payload）：
   - 此前静态分析在 `editor.exe` 中找不到 `"summary.dat"` 字符串导致 `reader VA` 一直 held，且 O2 报告存在 `5,204,977` vs `5,235,575` 两个 opaque 字节数口径未调和。
   - **用 Frida 动态 Hook `editor.exe` 的 `CreateFileW` / `ReadFile`**（W3-02 已证实 `editor.exe` 启动时必然打开并读取 `summary.dat`！），在 `ReadFile` 命中 `summary.dat` 句柄时直接抓 **native call stack (`Thread.backtrace`)**，一击命中 `summary.dat` 真正的 native reader VA！
   - 顺着抓到的 reader VA 反编译/动态跟踪，彻底破译全部 32 个 bodies 的 C++ 结构、每个字段的含义、数据类型与引用关系，并调和 opaque 字节数口径！
2. **`server_db.dat` 的 15 个特殊成员 + `client_db.dat` 的 8 个特殊成员**（除编号表外的所有成员，如 `simple_vars`、姓名表、`table_extra_*`、杂项元数据成员等）：
   - 同样结合 Frida 调用栈追踪 + 反编译 + 实库内容解析，把全部 23 个特殊成员的精确字段结构与语义闭合（与 `table_extra_3/9/24` 可交叉互证，重点攻克 `simple_vars` 及其他全部未命名特殊成员）。

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- `py -V:3.12 -B` 已装 `frida 16.5.9`，`editor.exe` 基址固定 `0x140000000`（ASLR=0），参考 `scripts/w3_02_runtime.py` 和 `scripts/w3_02_frida_probe.py` 启动隔离的 `editor.exe` 抓栈！
- 抓到 reader VA 后，立刻结合 `idalib`（IDA 9.4，从 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到你自己的输出目录再打开）、`editor_atlas.sqlite`、`v2701_plugin_atlas.sqlite`、Capstone、Unicorn、FM24 对照把每个字段彻底写清楚！
- 注意：原始游戏/编辑器目录 `<game-root>\...` 保持只读；不要强杀用户自己打开的 `editor.exe`，只清理自己启动的进程。

## 原始材料与工具路径
- 仓库根目录：`<fm27-db>`（Python 一律 `py -V:3.12 -B`）
- 配置文件：`<fm27-db>\scripts\fm27_config.py`
- 编辑器二进制：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（ImageBase `0x140000000`）
- 13 个原始 `.dat`：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 现有 `summary.dat` 与特殊成员分析：
  - `<fm27-db>\scratch\w2_05_summary_equiv\`、`<fm27-db>\scratch\w3_03_summary_named\`
  - `<fm27-db>\scratch\w1_02_special\`、`<fm27-db>\scratch\w3_07_simple_vars_extra9\`、`<fm27-db>\scratch\w3_05_extra_l3\`
  - `<fm27-db>\scratch\w7_datalayer_full\w2_db2700_all_tables\out\fm27_db2700_all_tables_dictionary.json`
- 静态分析库：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - SQLite 图谱：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`
- 动态调试参考脚本：`<fm27-db>\scripts\w3_02_runtime.py`、`<fm27-db>\scripts\w3_02_frida_probe.py`
- FM24 参考库：`<fm24-db>\`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w6_summary_special\out\`

最终必须在该目录产出：
1. `summary_and_special_semantics.json`（`summary.dat` 32 bodies 逐字段结构与语义 + `server_db`/`client_db` 23 个特殊成员逐字段语义 + 抓到的精确 native reader VA 与证据等级）
2. `REPORT.md`（清晰汇总 Frida 抓栈定位 reader 的全过程、32 bodies 破译结果、23 特殊成员解析结果、口径调和结论）
3. `DONE.md`（简短完工摘要与核心指标）
