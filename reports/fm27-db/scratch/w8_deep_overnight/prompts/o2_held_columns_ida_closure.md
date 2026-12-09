# O2 — 6 张核心主表剩余 562 个 held 字段与 extra/summary 深度语义消解

## 目标
在 `w6_master_summary.md` 与 `w2_db2700_all_tables` 的基础上，对 FM27 数据库中剩余未具名（`held`）字段发起深度总攻：
1. 聚焦 `CLUB(3)`（91 held）、`NTC(9)`（192 held）、`NATION(10)`（54 held）、`STADIUM(21)`（7 held）、`TEAM(24)`（45 held）、`COMP(25)`（113 held）合计 562 个未具名列，系统结合：
   - 无壳 `editor.exe` 静态二进制分析（4CC/setter/getter/虚表/字符串引用）；
   - `editor.fmf` 中全部 106 个 XML 字段定义；
   - `w6_il2cpp_data_schema_bridge` 导出的 2,143 个官方枚举与 20,104 个类型；
   - 2700_fm 实库值域分布、基数、外键命中率与已知记录（如皇马、曼城、英超、英格兰等）交叉印证。
2. 同步深挖 `server_extra_db.dat`、`client_extra_db.dat` 与 `summary_db.dat` 中 5.2 MB opaque 区块的结构与语义。
3. 严守证据分级（只把有实证支撑的字段升级为具名，无证据的保持 held），输出升级后的字段字典 JSON、逐字段证据清单、自动化验证脚本与 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标游戏目录（只读）：`<game-root>\Football Manager 27 v27.0.1\`
- 已有 schema 与参考产出：
  - `<fm27-db>\reports\w6_master_summary.md`
  - `<fm27-db>\reports\fm27_field_dictionary.json`
  - `<fm27-db>\reports\ext2_master_l3_schema.json`
  - `<fm27-db>\reports\ext3_master_l3_schema_v2.json`
  - `<fm27-db>\scratch\w7_datalayer_full\w2_db2700_all_tables\out\fm27_db2700_all_tables_dictionary.json`
  - `<fm27-db>\scratch\w7_datalayer_full\w6_il2cpp_data_schema_bridge\out\il2cpp_enums_all.json`
  - `<fm27-db>\scripts\w6_01_club_stadium_closure.py` / `w6_02_comp_team_closure.py` / `w6_03_ntc_nation_closure.py`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<fm27-db>\scratch\w8_deep_overnight\o2_held_columns_ida_closure\out\`
