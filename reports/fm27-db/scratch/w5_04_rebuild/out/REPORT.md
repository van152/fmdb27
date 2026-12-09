# W5-04 联赛专用具名数仓与总词典合流报告

- 证据等级：L1/L2/L3；L4=0。
- 数据库：`<fm27-db>\scratch\w5_04_rebuild\out\fm27_league_warehouse.sqlite`（`PRAGMA integrity_check = ok`）
- 构建耗时：65.71s；索引 0.71s

## 表行数

| 表 | 行数 |
|---|---:|
| league_comps | 8,084 |
| league_clubs | 100,432 |
| league_teams | 100,930 |
| league_nations | 251 |
| league_ntc | 502 |
| league_stadiums | 52,406 |
| rule_group_fields | 4,723 |
| db_changes_fields | 1,918 |
| hard_enums | 15 |
| property_index | 2,230 |

## 合流内容

- **列语义**：W5-01B 的 252 个具名 wire 列归并为 63 个业务列（无 `col_N` 外露）。
- **列取值**：不依赖 `col_N` 偏移猜值，而是用 W1 wire 语法逐行重解 payload 后按 W5-01B 规范路径（如 `0/9/0/0`、`10/3`）直接读取；`col_N` 仅作为与 W2 仓库的交叉引用保留。
- **EXT-5**：从内存直接解码 server/table_extra_3（100,432 俱乐部）与 table_extra_9（502 NTC），5 个成员 diff=0；曼联 1878 / 阿森纳 1886。
- **W5-02**：4,723 条规则字段声明、80 XML、169 个 FM27 新增 code 入 `rule_group_fields`。
- **W5-03**：1,918 条 db_changes 写入字段、2,215 条 4CC↔整数索引、15 硬枚举入表；`property_index` 额外合并硬枚举 code，共 2,230 条。
- **名称**：英文/中文均来自只读 `lang_en` / `lang_zh_cn`，未写源库。

## 交叉校验

- 6 张主表行数与 W2 仓库逐表 `count(*)` 相等（构建时断言）。
- W5-01B 展示样例 544 个单元格（6 表 × 全部具名列）与数仓值 **544/544 一致**。
- `PRAGMA integrity_check = ok`。

## 已知空值（数据事实，非解析失败）

- `league_comps.var` / `goal_line_technology`：wire 上只有 135 / 58 行带该子块。
- `league_clubs` 的 4 行 LEAGUE_BODY_CLUB 变体（uid 2000000000-3）无名称与 Chsd 子块。
- `league_clubs.uefa_coeff_count`：仅 692 家有 UEFA 系数历史。
- `league_teams.name_en` / `league_ntc.name_en` 各 251 行为空：女足 NTC 在 lang_db 中无名称。

## 验收

`--help` / `--build` / `--selftest` / `query <kind> <term>` 均 rc=0；抽查：英超 division_level=0、曼联 Cyfn=1878、阿森纳 1886、老特拉福德 capacity=74879、男/女 NTC 各 251。
