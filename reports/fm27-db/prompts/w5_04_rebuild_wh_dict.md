# W5-04 — FM27 联赛专用具名数仓 + 一站式总词典合流重建（Wave 2 #1）

> 执行模型：`deepseek-v4.1-flash-free@CH-G`
> 目标工作区：`<fm27-db>`
> 严守 `AGENTS.md` 硬约束：外部目录严格只读（零写入 `<game-root>\`）、禁止启动 `editor.exe`/`fm.exe`、不碰 IDA、**不修改 `scratch/w2_03_warehouse/out/fm27_warehouse.sqlite` 原库**、不碰 Wave 1 或 `w5_05` 的目录、所有脚本 `import fm27_config as cfg`、使用 `py -V:3.12 -B`。
>
> **工程防卡死硬纪律**：
> 1. 摸底探索最多 **10 次**工具调用，禁止陷入反复摸底循环；
> 2. 为避免单次 `write` 触发输出上限，代码拆分为 **2～3 个简洁模块**，每次 `write` 严格控制在 **350 行以内**（主入口 `scripts/w5_04_rebuild_league_hub.py` + 辅助模块 `scripts/w5_04_*.py`）。

---

## 1. 任务目标

Wave 1 全部 4 条线已经验收通过（`--selftest rc=0`），产出分布在各自 `scratch/*/out/` 下：
1. **W5-01B**（`scratch/w5_01_league6_wire/out/league6_wire_schema.json` + `coverage_delta.json`）：6 大联赛主表（`server/3, 9, 10, 21, 24, 25` + 5 张 client 镜像）具名列从 90 跃升至 **252 / 877**，零跨类误挂；
2. **EXT-5**（`scripts/ext5_server_extra_l3.py` + `scratch/ext5_server_extra/out/ext5_closure_summary.json` + `club_founded_years_sample.json`）：`server/table_extra_3` 100,432 家俱乐部、`server/table_extra_9` 502 个男女足 NTC、`server/simple_vars` 全部 100% 字节闭合（`diff=0`），可提取全库 `Cyfn` 成立年、球衣数/颜色、UEFA 系数历史、贷款数、多态条款；
3. **W5-02**（`scratch/w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json` + `FM27_RULE_GROUP_DICTIONARY.md`）：80 规则 XML / 4,723 字段 / 67 枚举 / 1,340 `comps.dbc` / 169 新增规则字段；
4. **W5-03**（`scratch/w5_03_league_changes/out/league_db_changes_dictionary.json` + `hard_enums_deep_audit.json`）：9 实体 1,918 字段、3,692 条 4CC↔整数 property 索引、16,126 条官方 DBC 样本、367 条 `nation→NTC` 搬迁、15 硬枚举。

本任务将以上 4 份成果 + 只读 `scratch/w2_03_warehouse/out/fm27_warehouse.sqlite`（名称、外键、语言库 `lang_en`/`lang_zh_cn`）合流，产出**做联赛直接可查可调的统一 SQLite 联赛库 + 一站式总词典 + 覆盖率前后对比总账**。

---

## 2. 核心任务要求

1. **构建 `scratch/w5_04_rebuild/out/fm27_league_warehouse.sqlite`**（`PRAGMA integrity_check = ok`）：
   - 必须包含以下**全具名业务表**（告别 `col_0..col_N`）：
     - `league_comps`（8,084 行）：`uid, ordinal, dbid, name_en, name_zh_cn` + W5-01B 具名核心字段（如 `division_level`, `reputation`, `trophy_type`, `var`, `fg_colour`, `bg_colour`, `trim_colour`, `nation_ordinal`, `continent_ordinal`, `parent_comp_ordinal` 等从 `w2_01`+`w5_01` 提取的具名列）
     - `league_clubs`（100,432 行）：`uid, ordinal, dbid, name_en, name_zh_cn` + W5-01B 具名字段（`nation_ordinal`, `city_ordinal`, `training_ground_ordinal`, `rich_benefactor`, `other_income_count`, `regional_divisions_count` 等）+ **EXT-5 实测扩展列**（`cyfn_founded_year`, `kit_count`, `uefa_coeff_count`, `loan_count`, `poly_record_count`）
     - `league_teams`（100,930 行）：`uid, ordinal, dbid` + W5-01B 具名字段（`reputation`, `stadium_ordinal`, `team_type` 等）
     - `league_nations`（251 行）：`uid, ordinal, dbid, name_en, name_zh_cn` + W5-01B 具名字段（`continent_ordinal`, `economic_factor`, `gain_nationality_type`, `years_to_gain_nationality`, `state_of_development` 等）
     - `league_ntc`（502 行）：`uid, ordinal, dbid, gender`（`male` ordinal 0..250 / `female` ordinal 251..501）, `name_en, name_zh_cn` + W5-01B 具名字段（`youth_rating`, `nation_transfer_pref_count`, `continent_transfer_pref_count`, `region_transfer_pref_count`）+ EXT-5 `kit_count`, `poly_record_count`
     - `league_stadiums`（52,406 行）：`uid, ordinal, dbid, name_en, name_zh_cn` + W5-01B 具名字段（`capacity`, `city_ordinal` 等核心具名列）
     - `rule_group_fields`（来自 W5-02：4,723 条规则字段声明，支持按中英文/4CC/模块/FM27新增/comps频次索引）
     - `db_changes_fields`（来自 W5-03：1,918 条写入字段，含 `property_fourcc`, `property_uint`, `property_int`, `entity`, `value_type`, `name_en`, `dbc_count`, `nation_to_ntc_moved`）
     - `hard_enums`（来自 W5-03：15 条硬枚举状态）
   - 为常用查询列建立索引（`uid`, `ordinal`, `name_en`, `name_zh_cn`, `property_fourcc`, `property_uint`）。
   - **构建速度要求**：批量事务插入，利用 `ext5_server_extra_l3` 直接从内存解码 `table_extra_3`（~9s）与 `table_extra_9`（~0.05s），整库构建控制在合理时间内（目标 < 120s）。

2. **生成统一文档与总账（全部写到 `scratch/w5_04_rebuild/out/`）**：
   - `FM27_LEAGUE_MASTER_DICTIONARY.md`：一站式 FM27 联赛制作中文总手册（涵盖：6 大底库主表可用字段速查、CLUB/NTC 扩展字段、高级规则高频模块导航、db_changes 整数 property 与 FM24→FM27 367 条 nation→NTC 搬迁速查、SQLite 实战查询示例）
   - `w5_coverage_comparison.json`：Wave 5 之前（基线）vs Wave 5 之后全维度精确对比数据（13 `.dat` 闭合率 29/30 → **30/30 = 100%**；6 大主表具名列 90 → **252/877**；规则组词典 0 → **4,723 字段 / 80 XML / 169 新增**；`db_changes` 写入词典 0 → **1,918 字段 / 3,692 双向索引**；15 硬枚举静态覆盖 5 → **10+ 静态定级**；新联赛数仓具名列比例）
   - `REPORT.md` & `DONE.md`

3. **标准 CLI 与验收**：
   - `scripts/w5_04_rebuild_league_hub.py` 支持：
     - `--help`（rc=0）
     - `--build`（构建全部产物，rc=0）
     - `--selftest`（验证 `integrity_check=ok`、各表行数精确对齐 `8084 / 100432 / 100930 / 251 / 502 / 52406 / 4723 / 1918 / 15`、抽查著名实体：曼联 `uid=680, Cyfn=1878`、阿森纳 `uid=602, Cyfn=1886`、英超 `uid=11, division_level=0`、老特拉福德 `uid=680, capacity=74879`、中国/英格兰男女足 NTC、以及 `query` 子命令返回有效结果，rc=0）
     - `query <club|comp|nation|ntc|stadium|rule|prop> <关键词或UID>`（实用查询子命令，方便做联赛随手查！）
