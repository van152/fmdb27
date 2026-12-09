# W2 — FM27 v27.0.1 2700_fm 全部 13 个 `.dat` 数据库全表语义闭合

## 目标
在主开发仓库 `<fm27-db>` 中，针对 `<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\` 的全部 13 个 `.dat` 数据库文件，完成全表级解析与语义收尾：
1. 对 `server_db.dat`、`client_db.dat`、`server_extra_db.dat`、`client_extra_db.dat`、`summary_db.dat`、`lang_db.dat` 等全部成员表在 `v27.0.1` 上执行全量解码、行数统计、外键引用图校验，确认与早期底库是否存在版本差分。
2. 重点推进 `CLUB(3)`、`NTC(9)`、`NATION(10)`、`STADIUM(21)`、`TEAM(24)`、`COMP(25)` 中剩余未具名（`held`）列以及 `server_extra` / `client_extra` / `summary_db` 的语义定名：结合 `fm27-db` 已有 L3 schema、值域分布、跨表外键特征、以及 `editor.fmf` XML 与 `il2cpp` 枚举，尽可能多地消解未知列。
3. 产出统一的 `v27.0.1` 数据库全表字典 JSON、解析脚本、外键图与完整总结报告 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标数据库目录（只读）：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 历史版本对照（只读）：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\`（2300–2700）
- 已有工具与 schema（优先复用）：
  - `<fm27-db>\reports\w6_master_summary.md`
  - `<fm27-db>\reports\ext2_master_l3_schema.json`
  - `<fm27-db>\reports\ext3_master_l3_schema_v2.json`
  - `<fm27-db>\reports\fm27_field_dictionary.json`
  - `<fm27-db>\reports\ext3_hard_enums_l3.json`
  - `<fm27-db>\scripts\`（全套 w1–w6 / ext1–ext5 脚本）
  - `<fm27-db>\fm27game_import\lib\db2700_reader.py`
  - `<fm27-db>\fm27game_import\lib\db_evolution.py`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- 所有代码、字典 JSON 与最终报告 `REPORT.md` 均写入：
  `<fm27-db>\scratch\w7_datalayer_full\w2_db2700_all_tables\out\`
