# 任务：COMP (`server/25`, `client/25`) & TEAM (`server/24`) & `table_extra_24` & `comps.dbc` 剩余码全量字段语义彻底解析

## 目标
把 FM27 (`2700_fm`, DB version 4000) 中 **COMP (`server/25`, `client/25`)**、**TEAM (`server/24`)**、**`table_extra_24`** 以及 **`comps.dbc`** 所有剩余未解析/held/内部偏移字段的精确业务语义、内存偏移、数据类型、枚举/值域、C++ 读写路径与中英文名称全部解析出来：
1. `server/25` 剩余 113 个 held 列 + `client/25` 剩余 33 个 held 列。
2. `server/24` 剩余 45 个 held 列 + TEAM 的 **10 个前缀内部偏移**（`0x140f9d460` 读取，含版本门 `>= 0xE93` / `< 0xE94`）。
3. 未具名 4CC：`Ccre`、`ccrt`、`Clmf`、`Cuf1`、`TCln`、`Tlps`、`Tolp`、`Tlpn`、`Tlpo` 等涉及 COMP/TEAM 的全部无名/缺名 4CC。
4. `table_extra_24` 的完整逐字段语义。
5. `comps.dbc` 中 W6-05 剩余的 **8 个完全未知码**（`cann`, `idms`, `16967d20`, `stan`, `CHst`, `YDpH`, `ifmh`, `vrvr`）和 **8 个 partial 码** 彻底闭合。

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- 可以用 Frida (`py -V:3.12 -B`, 已装 `frida 16.5.9`) 启动独立隔离的 `editor.exe`（参考 `scripts/w3_02_runtime.py`、`scripts/w3_02_frida_probe.py`，`editor.exe` 基址 `0x140000000`，ASLR=0），Hook COMP/TEAM 读取器与 handler、dump 内存对象、观测真实字段值、追踪 `comps.dbc` 规则解析器！
- 也可以配合 `idalib`（IDA 9.4，从 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到你自己的输出目录再打开）、`editor_atlas.sqlite`、`v2701_plugin_atlas.sqlite`、`v2701_rtti_vtables.sqlite`、Capstone、Unicorn、FM24 对照联合破译！
- 注意：原始游戏/编辑器目录 `<game-root>\...` 保持只读；不要强杀用户自己打开的 `editor.exe`，只清理自己启动的进程。

## 原始材料与工具路径
- 仓库根目录：`<fm27-db>`（Python 一律 `py -V:3.12 -B`）
- 配置文件：`<fm27-db>\scripts\fm27_config.py`
- 编辑器二进制：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（ImageBase `0x140000000`）
- 13 个原始 `.dat`：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 现有字段词典与 W6 基线：
  - `<fm27-db>\reports\fm27_field_dictionary.json`
  - `<fm27-db>\reports\ext3_master_l3_schema_v2.json`
  - `<fm27-db>\scratch\w6_02_comp_team\out\`（含 `comp_team_l3_delta.json` 与 `REPORT.md`）
  - `<fm27-db>\scratch\w6_05_comps_full_codes\out\`
- 静态分析库与已反编译函数：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - 已反编译 Hex-Rays `.c`：`<fm27-db>\scratch\ext2_l3_semantics\out\ida\funcs\`、`<fm27-db>\scratch\ext3_deep_closure\out\ida\funcs\`
  - SQLite 图谱：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`、`<fm27-db>\scratch\w9_marathon\m5_full_rtti_vtable_atlas\out\v2701_rtti_vtables.sqlite`
- 动态调试参考脚本：`<fm27-db>\scripts\w3_02_runtime.py`、`<fm27-db>\scripts\w3_02_frida_probe.py`
- FM24 参考库：`<fm24-db>\`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w3_comp_team\out\`

最终必须在该目录产出：
1. `comp_team_full_semantics.json`（逐字段完整结构化语义：表、列/wire路径、对象偏移、类型、4CC、英文名、中文名、含义说明、证据等级 L1/L2/L3/L4、VA/动态实证细节，及 `comps.dbc` 16 码闭合结果）
2. `REPORT.md`（清晰汇总解析方法、动态调试发现、覆盖率提升前/后对照、关键突破与全部字段总表）
3. `DONE.md`（简短完工摘要与核心指标）
