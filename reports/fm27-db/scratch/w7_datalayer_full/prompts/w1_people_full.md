# W1 — FM27 v27.0.1 人物数据库全量解析与合流（people_db / basic_people_db / history / lang）

## 目标
在主开发仓库 `<fm27-db>` 中，针对 `<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`，打通并完成人物数据层的全量无损解析、校验与结构化产出：
1. 复用并适配 `<fm27-db>` 既有的 `people_db.dat` / `basic_people_db.dat` / `lang_db.dat` / `history_db.dat` / `pl_hist_db.dat` / `non_pl_hist_db.dat` 解析器与 L3 schema，在 `v27.0.1` 实际数据上跑通全部 701,095 条人物记录。
2. 完整解出并验证：
   - 5 种 `person_type`（球员、非球员、球员兼职、裁判、退役名）的精确记录边界与全字段；
   - 54 项球员核心属性（`PDxx` + 15 位置）与 38 项非球员属性、CA/PA、声望、合同/俱乐部/国籍/生日、姓名（`uid ↔ name ↔ ordinal` 100% 精确对齐）；
   - 球员与非球员履历表关联。
3. 产出可直接供下游查询/分析使用的结构化数据（SQLite 或 CSV/JSON 索引 + 完整字段 schema + 抽样球星/教练验真卡片 + 独立可复跑脚本与总报告 `REPORT.md`）。

## 原始材料与已有工具路径
- 主开发仓库：`<fm27-db>`
- 目标游戏目录（只读）：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\`
- 已有深度 DB 工具与 schema（优先复用）：
  - `<fm27-db>\reports\ext1_people_report.md`
  - `<fm27-db>\reports\ext1_people_l3_schema.json`
  - `<fm27-db>\scripts\ext1_people_pure_py.py`
  - `<fm27-db>\scripts\ext1_basic_people.py`
  - `<fm27-db>\scripts\ext1_people_attributes_l3.py`
  - `<fm27-db>\scripts\w1_04_history_db.py`
  - `<fm27-db>\scripts\w1_05_lang_db.py`
  - `<fm27-db>\scripts\w3_11_player_scout.py`
  - `<fm27-db>\scripts\w3_12_people_roundtrip.py`
- 已迁入的 `fm27game` 成果与库：
  - `<fm27-db>\fm27game_import\lib\db2700_reader.py`
  - `<fm27-db>\fm27game_import\runtime\db\basic_people.csv`
- Python 环境：`py -V:3.12 -B`

## 独立输出目录
- 所有代码、中间文件、导出数据与最终报告 `REPORT.md` 均写入：
  `<fm27-db>\scratch\w7_datalayer_full\w1_people_full\out\`
