# 任务：CLUB (`server/3`, `client/3`) & STADIUM (`server/21`, `client/21`) & `table_extra_3` 全量剩余字段语义彻底解析

## 目标
把 FM27 (`2700_fm`, DB version 4000) 中 **CLUB (`server/3`, `client/3`)**、**STADIUM (`server/21`, `client/21`)** 以及 **`table_extra_3`** 所有剩余未解析/held/未具名字段的精确业务语义、内存偏移、数据类型、枚举/值域、C++ 读写路径与中英文名称全部解析出来：
1. `server/3` 剩余 91 个 held 列 + `client/3` 剩余 9 个 held 列（含子对象/切片字段、财政子对象等）。
2. `server/21` 剩余 7 个 held 列 + `client/21` 剩余 3 个 held 列。
3. 未具名 4CC：`TCrp`、`TCng`、`CccN`、`Cull`、`SplR`、`Snft` 等涉及 CLUB/STADIUM 的全部无名/缺名 4CC。
4. `table_extra_3`（server 与 client）的完整逐字段语义。

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- 可以直接用 Frida (`py -V:3.12 -B`, 已装 `frida 16.5.9`) 启动独立隔离的 `editor.exe`（参考 `scripts/w3_02_runtime.py` 和 `scripts/w3_02_frida_probe.py`，`editor.exe` 基址固定 `0x140000000`，ASLR=0），Hook 行读取器、对象工厂、`slot[2]` getter/setter、保存/编辑路径，或者篡改副本 `.dat` 重定向加载后读取内存对象与 UI 变化，做 L4 动态验证！
- 也可以配合 `idalib`（IDA 9.4，从 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制一份到你自己的输出目录再打开）、`editor_atlas.sqlite`、`v2701_plugin_atlas.sqlite`、`v2701_rtti_vtables.sqlite`、Capstone、Unicorn、FM24 对照、实库数据分布统计联合破译！
- 注意：原始游戏/编辑器目录 `<game-root>\...` 保持只读，不写回原盘；如果本机已有用户打开的 `editor.exe`（不要强杀别人进程），只清理你自己启动的子进程即可。

## 原始材料与工具路径
- 仓库根目录：`<fm27-db>`（Python 一律 `py -V:3.12 -B`）
- 配置文件：`<fm27-db>\scripts\fm27_config.py`
- 编辑器二进制：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（ImageBase `0x140000000`）
- 13 个原始 `.dat`：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 现有字段词典与 W6 基线：
  - `<fm27-db>\reports\fm27_field_dictionary.json`
  - `<fm27-db>\reports\ext3_master_l3_schema_v2.json`
  - `<fm27-db>\scratch\w6_01_club_stadium\out\`（含 `club_stadium_l3_delta.json` 与 `REPORT.md`）
  - `<fm27-db>\scratch\ext5_server_extra\out\`、`<fm27-db>\scratch\w3_08_server_extra3\`
- 静态分析库与已反编译函数：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - 已反编译 Hex-Rays `.c`：`<fm27-db>\scratch\ext2_l3_semantics\out\ida\funcs\`、`<fm27-db>\scratch\ext3_deep_closure\out\ida\funcs\`
  - SQLite 图谱：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`、`<fm27-db>\scratch\w9_marathon\m5_full_rtti_vtable_atlas\out\v2701_rtti_vtables.sqlite`
- 动态调试参考脚本：`<fm27-db>\scripts\w3_02_runtime.py`、`<fm27-db>\scripts\w3_02_frida_probe.py`、`<fm27-db>\scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py`
- FM24 参考库：`<fm24-db>\`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w1_club_stadium\out\`

最终必须在该目录产出：
1. `club_stadium_full_semantics.json`（逐字段完整结构化语义：表、列/wire路径、对象偏移、类型、4CC、英文名、中文名、含义说明、证据等级 L1/L2/L3/L4、VA/动态实证细节、剩余极少数确实无法确证项如实标注）
2. `REPORT.md`（清晰汇总解析方法、动态调试发现、覆盖率提升前/后对照、关键突破与全部字段总表）
3. `DONE.md`（简短完工摘要与核心指标）
