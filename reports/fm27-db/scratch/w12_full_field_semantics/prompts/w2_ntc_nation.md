# 任务：NATIONAL_TEAM_CONTAINER (`server/9`, `client/9`) & NATION (`server/10`, `client/10`) & `table_extra_9` 全量剩余字段语义彻底解析

## 目标
把 FM27 (`2700_fm`, DB version 4000) 中 **NATIONAL_TEAM_CONTAINER (`server/9`, `client/9`)**、**NATION (`server/10`, `client/10`)** 以及 **`table_extra_9`** 所有剩余未解析/held/内部持久化字段的精确业务语义、内存偏移、数据类型、枚举/值域、C++ 读写路径与中英文名称全部解析出来：
1. `server/9` 剩余 192 个 held 列 + `client/9` 剩余 3 个 held 列。
2. `server/10` 剩余 54 个 held 列 + `client/10` 剩余 12 个 held 列。
3. NTC 全部 **21 个 FM27 新增区内部偏移**（`>= 0x7b6`，如 `0x820..0x838`, `0x87b`, `0x880..0x881`, `0x887..0x888` 等在 `0x140ad46f0` 读取但编辑器无 4CC 的字段）——不仅看 `editor.exe`，更要查 `game_plugin.dll` 和动态运行时的消费点，弄清它们在游戏里到底干什么用！
4. 未具名 4CC：`Ne11`、`Neu1`、`TCng`、`TCsn` 等，以及 `table_extra_9`（server 与 client）的完整逐字段语义。

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- 可以用 Frida (`py -V:3.12 -B`, 已装 `frida 16.5.9`) 启动独立隔离的 `editor.exe`（参考 `scripts/w3_02_runtime.py`、`scripts/w3_02_frida_probe.py`，`editor.exe` 基址 `0x140000000`，ASLR=0），Hook `0x140ad46f0` / `0x140adcea0` / `0x140ac2960` 及子对象读写器、dump 运行时 NTC/NATION 对象内存并与实库对照、改值重加载验证！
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
  - `<fm27-db>\scratch\w6_03_ntc_nation\out\`（含 `ntc_nation_l3_delta.json` 与 `REPORT.md`）
  - `<fm27-db>\scratch\w3_07_simple_vars_extra9\`
- 静态分析库与已反编译函数：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - 已反编译 Hex-Rays `.c`：`<fm27-db>\scratch\ext2_l3_semantics\out\ida\funcs\`、`<fm27-db>\scratch\ext3_deep_closure\out\ida\funcs\`
  - SQLite 图谱：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`、`<fm27-db>\scratch\w9_marathon\m5_full_rtti_vtable_atlas\out\v2701_rtti_vtables.sqlite`
- 动态调试参考脚本：`<fm27-db>\scripts\w3_02_runtime.py`、`<fm27-db>\scripts\w3_02_frida_probe.py`
- FM24 参考库：`<fm24-db>\`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w2_ntc_nation\out\`

最终必须在该目录产出：
1. `ntc_nation_full_semantics.json`（逐字段完整结构化语义：表、列/wire路径、对象偏移、类型、4CC、英文名、中文名、含义说明、证据等级 L1/L2/L3/L4、VA/动态实证细节）
2. `REPORT.md`（清晰汇总解析方法、动态调试发现、覆盖率提升前/后对照、关键突破与全部字段总表）
3. `DONE.md`（简短完工摘要与核心指标）
