# O1 — FM27 v27.0.1 全量 SQLite 数仓与球探/查询 SDK 工程化

## 目标
把已经闭合的 `people_db.dat`（701,095 人）+ `basic_people_db.dat` + `lang_db.dat` + `pl_hist` / `non_pl_hist` + 全部 79 张编号表（俱乐部/球队/球场/赛事/国家/城市等）真正打通合流，建成一个**开箱即用的 FM27 v27.0.1 全量 SQLite 数据库**与配套 Python 查询 SDK/CLI：
1. 全量展平合并 701,095 人的 `uid ↔ ordinal ↔ full_name/first_name/second_name/common_name`（含多语言姓名映射）、`CA / PA / world_rep / current_rep / home_rep`、国籍、俱乐部、生日、54 项球员核心属性（`PDxx`）、15 项位置熟练度、以及非球员核心属性，写入规范的 SQLite 宽表并建全索引。
2. 同步导入俱乐部、赛事、国家、球场、球队主表及 `pl_hist`/`non_pl_hist` 履历表，建立清晰外键关联与常用视图（如 Top 球员、妖人/高潜力 U21、各位置最佳、免签/合同到期、教练排行）。
3. 产出自动化构建脚本、Python 查询 SDK + CLI（支持按姓名/UID/位置/CA/PA/属性条件检索）、完整数据质量验收测试（抽查 Haaland、Mbappé、Bellingham、Yamal、Rodri、女足球星与名帅核验无误）及使用文档 `REPORT.md`。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标游戏目录（只读）：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 已有解析器与 W7 产出：
  - `<fm27-db>\scratch\w7_datalayer_full\w1_people_full\out\`
  - `<fm27-db>\scratch\w7_datalayer_full\w2_db2700_all_tables\out\`
  - `<fm27-db>\scripts\ext1_people_pure_py.py`
  - `<fm27-db>\scripts\ext1_basic_people.py`
  - `<fm27-db>\scripts\ext1_people_attributes_l3.py`
  - `<fm27-db>\scripts\w1_04_history_db.py`
  - `<fm27-db>\scripts\w1_05_lang_db.py`
  - `<fm27-db>\scripts\w2_03_warehouse.py`
  - `<fm27-db>\scripts\w3_11_player_scout.py`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- `<fm27-db>\scratch\w8_deep_overnight\o1_full_sqlite_warehouse\out\`
