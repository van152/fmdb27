# 任务：人物全层 (`people_db.dat` + `basic_people_db.dat` + `pl_hist`/`non_pl_hist` + 人物/教练属性与 FM27 新增字段) 全部字段语义彻底解析

## 目标
把 FM27 (`2700_fm`, DB version 4000) 人物数据层所有尚未语义闭合的字段全部解析清楚：
1. **`basic_people_db.dat`**（701,095 行，84B/34B/22B 固定结构）：目前 `basic_people_schema.json` 中标记为 `unknown` 的全部字节/字段的精确语义、枚举值与中英文名。
2. **`people_db.dat`**（701,095 行，445 MB payload，type 1–5 变长结构）：超越 69B 球员属性块，完整解析 `PERSON` / `PLAYER` / `NON_PLAYER` / `OFFICIAL` / `RETIRED_PERSON` 全部变长子段（合同、租借、偏好、关系、伤病、国籍/语言、青训/转会、女足及 FM27 新增 `player_74` / `person_22` / `nonplayer_18` 全部字段的精确 wire 位置、对象内存偏移与语义）。
3. **`pl_hist_dt.dat` (44B stride) & `non_pl_hist_dt.dat` (24B stride)**（含 `*_id.dat` / `*_index.dat`）：逐字节确认每一列的精确业务语义（联赛、出场、进球、评分、转会费、租借标记、FM27 新增位等）。
4. **人物属性闭合**：非球员 38 项内部属性中缺失 SET 的第 38 项、34 项教练公开属性、以及 `CA`/`PA`/`RCA`/声望等核心字段在内存对象与 wire 中的精确偏移和对应关系。

**大力鼓励动态调试，任何方法都可以用，不怕失败**：
- 可以用 Frida (`py -V:3.12 -B`, 已装 `frida 16.5.9`) 启动独立隔离的 `editor.exe`（参考 `scripts/w3_02_runtime.py`、`scripts/w3_02_frida_probe.py`，`editor.exe` 基址 `0x140000000`，ASLR=0），Hook 人物加载器（如 `0x140D50E25` 族）、`PERSON`/`PLAYER`/`NON_PLAYER`/`OFFICIAL` 对象构造与 `slot[2]` getter/setter，直接对比知名球星（如 Haaland/Mbappe/Messi/Yamal 及女足球员、名帅、裁判）的运行时对象内存与 wire 字节！
- 也可以配合 `idalib`（IDA 9.4，从 `scratch/ext2_l3_semantics/fm27_editor_work.i64` 复制到你自己的输出目录再打开）、Unicorn 仿真、`editor_atlas.sqlite`、`v2701_plugin_atlas.sqlite`、`fm27_warehouse.sqlite`、`fm27_live_diff.py`、FM24 对照联合破译！
- 注意：原始游戏/编辑器目录 `<game-root>\...` 保持只读；不要强杀用户自己打开的 `editor.exe`，只清理自己启动的进程。

## 原始材料与工具路径
- 仓库根目录：`<fm27-db>`（Python 一律 `py -V:3.12 -B`）
- 配置文件：`<fm27-db>\scripts\fm27_config.py`
- 编辑器二进制：`<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`（ImageBase `0x140000000`）
- 13 个原始 `.dat`：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 现有人物层解析器与报告：
  - `<fm27-db>\reports\ext1_people_l3_schema.json`、`<fm27-db>\reports\ext1_people_report.md`
  - `<fm27-db>\scripts\ext1_people_pure_py.py`、`<fm27-db>\scripts\ext1_basic_people.py`、`<fm27-db>\scripts\ext1_people_attributes_l3.py`、`<fm27-db>\scripts\w1_04_history_db.py`
  - `<fm27-db>\scratch\w7_datalayer_full\w1_people_full\out\`
- 静态分析库与数仓：
  - IDA `.i64` 只读源：`<fm27-db>\scratch\ext2_l3_semantics\fm27_editor_work.i64`（使用 `idalib` 前复制到自己目录）
  - SQLite 图谱与数仓：`<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o4_plugin_v2701_rva_atlas\out\v2701_plugin_atlas.sqlite`、`<fm27-db>\scratch\w8_deep_overnight\o1_full_sqlite_warehouse\out\fm27_warehouse.sqlite`
- 动态调试参考脚本：`<fm27-db>\scripts\w3_02_runtime.py`、`<fm27-db>\scripts\w3_02_frida_probe.py`、`<fm27-db>\scratch\w11_live_diff_kit\d1_live_mem_diff_engine\out\fm27_live_diff.py`
- FM24 参考库：`<fm24-db>\`

## 独立输出目录
所有代码、临时副本、JSON 成果和报告全部写入：
`<fm27-db>\scratch\w12_full_field_semantics\w5_people_hist_lang\out\`

最终必须在该目录产出：
1. `people_full_semantics.json`（`basic_people_db` 全字节 + `people_db` type 1–5 全部固定与变长字段 + `pl_hist`/`non_pl_hist` 全字节 + 属性闭合完整结构化词典，含中英文名、偏移、类型、证据等级与 VA/动态实证）
2. `REPORT.md`（清晰汇总解析方法、动态调试发现、知名球星/教练/裁判实测对照、全字段总表）
3. `DONE.md`（简短完工摘要与核心指标）
