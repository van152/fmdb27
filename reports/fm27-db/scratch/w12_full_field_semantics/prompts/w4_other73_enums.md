# 任务：其余 73 张编号表未具名字段 + 全部 38 个未具名 4CC + 10 个运行时硬枚举全量语义解析

## 目标
在 `reports/fm27_field_dictionary.json` 中，79 张编号表里有 56 张存在未具名/无 XML 定义的字段槽（除六大表 CLUB/STADIUM/NTC/NATION/COMP/TEAM 外，还有 `server/29, 33, 45, 48, 50, 51, 64, 46, 31, 32, 35, client/35, 0, 8, 36, 47, 59, 60` 等大量表存在未具名 4CC 或整表 0 具名）。本任务把这些**全部 73 张其余编号表的未解析字段 + 全部 38 个未具名 4CC + 15 个硬枚举中剩余 10 个运行时枚举**彻底解析闭合：
1. 逐表扫清所有剩余 73 张编号表中的 `no_xml_definition` / `xml_code_no_name` / 未具名列（尤其是整表未具名的 `server/31, 35, client/35, 36, 46, 50, 51, 59, 64` 等，以及 `server/29, 32, 33, 45, 47, 48, 60`）。
2. 完整破译全部 38 个未具名 4CC（重点如 `dsha`, `sbin`, `DELE`, `PcrE`, `plyr`, `FTal`, `otht`, `stdb`, `fsgt`, `etin`, `Lctd`, `Iocw`, `Pfbb`, `PFwp`, `cnra`, `Ctrl`, `Cpll`, `Csrp`, `Ceta`, `Cety` 等）：明确每个 4CC 在每张表里的确切语义、数据类型、引用关系与中文名。
3. 彻底提取 15 个硬枚举中剩余 **10 个 `registered_runtime_loaded` 枚举**（`Posi`, `crrp`, `mdbj`, `mdjc`, `mdjz`, `mdnj`, `mj+c`, `nprl`, `ovrl`, `subs`）的完整枚举项（整数值 ↔ 英文名 ↔ 中文名）！

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- 可以直接用 Frida (`py -V:3.12 -B`, 已装 `frida 16.5.9`) 启动独立隔离的 `editor.exe`（参考 `scripts/w3_02_runtime.py`、`scripts/w3_02_frida_probe.py`，`editor.exe` 基址 `0x140000000`，ASLR=0），在进程启动/加载完毕后直接 Hook 枚举注册表、4CC 字符串注册表（如 `0x140795a90`/`0x140818470`）、各表 reader 与 property handler，把运行时真值枚举和字段名直接抓出来！
- 也可以配合 `idalib`（IDA 9.4，从 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到你自己的输出目录再打开）、`editor_atlas.sqlite`、`v2701_plugin_atlas.sqlite`、`v2701_rtti_vtables.sqlite`、实库值域与 FK 反推、FM24 对照联合破译！
- 注意：原始游戏/编辑器目录 `<game-root>\...` 保持只读；不要强杀用户自己打开的 `editor.exe`，只清理自己启动的进程。

## 原始材料与工具路径
- 仓库根目录：`<fm27-db>`（Python 一律 `py -V:3.12 -B`）
- 配置文件：`<fm27-db>\scripts\fm27_config.py`
- 编辑器二进制：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（ImageBase `0x140000000`）
- 13 个原始 `.dat`：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 现有字段词典与硬枚举报告：
  - `<fm27-db>\reports\fm27_field_dictionary.json`
  - `<fm27-db>\reports\ext3_hard_enums_l3.json`
  - `<fm27-db>\reports\ext2_master_l3_schema.json`
  - `<fm27-db>\scratch\w7_datalayer_full\w2_db2700_all_tables\out\fm27_db2700_all_tables_dictionary.json`
- 静态分析库与已反编译函数：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - 已反编译 Hex-Rays `.c`：`<fm27-db>\scratch\ext2_l3_semantics\out\ida\funcs\`、`<fm27-db>\scratch\ext3_deep_closure\out\ida\funcs\`
  - SQLite 图谱：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`、`<fm27-db>\scratch\w9_marathon\m5_full_rtti_vtable_atlas\out\v2701_rtti_vtables.sqlite`
- 动态调试参考脚本：`<fm27-db>\scripts\w3_02_runtime.py`、`<fm27-db>\scripts\w3_02_frida_probe.py`
- FM24 参考库：`<fm24-db>\`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w4_other73_enums\out\`

最终必须在该目录产出：
1. `other73_and_enums_full_semantics.json`（73 张表全部未具名字段语义 + 38 个未具名 4CC 完整解释 + 15 个硬枚举完整键值表，带证据等级与 VA/动态抓包证据）
2. `REPORT.md`（清晰汇总解析方法、动态调试发现、逐表与逐枚举覆盖率报告）
3. `DONE.md`（简短完工摘要与核心指标）
