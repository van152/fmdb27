# t152 — FM24 SQLite 数仓 v2（`fm24_warehouse_v2.sqlite`）

- Built in 3.3s; DB size 157,585,408 B; integrity_check `ok`; total rows **1,953,268** across 27 tables.
- Base: full copy of t139 `fm24_core.sqlite` (24 core tables + basic_people + star cards).
- Incremental tables: `manager_attributes` (t137d, 34 L3 非球员属性), `lang_zh_cn` (t143 中文译名 showcase), `career_history_summary` (t127 pl_hist + t128 non_pl_hist).

## 表与行数

| table | rows | note |
|---|---:|---|
| awards | 3,545 |  |
| basic_people | 658,011 |  |
| career_history_summary | 11 | t127 球员生涯 + t128 教练履历 |
| cities | 56,293 |  |
| club_links | 9,261 |  |
| clubs | 84,259 |  |
| common_name_links | 12,056 |  |
| competitions | 7,047 |  |
| currencies | 173 |  |
| export_meta | 9 |  |
| fantasy_draft_names | 40 |  |
| injuries | 115 |  |
| lang_zh_cn | 152 | t143 showcase 本地化（简/繁中） |
| languages | 126 |  |
| manager_attributes | 680 | t137d 20 位教练 × 34 L3 属性 = 680 |
| name_common | 85,668 |  |
| name_first | 245,981 |  |
| name_second | 542,060 |  |
| nations | 251 |  |
| simple_vars | 28,552 |  |
| stadiums | 48,413 |  |
| star_player_attributes | 1,134 |  |
| star_players | 21 |  |
| starting_records | 84,477 |  |
| table_inventory | 92 |  |
| teams | 84,507 |  |
| weather | 334 |  |

## 查询 CLI

```
py -V:3.12 -B scripts/t152_warehouse_v2.py --build
py -V:3.12 -B scripts/t152_warehouse_v2.py --query 28049320
py -V:3.12 -B scripts/t152_warehouse_v2.py --query Harry Kane
py -V:3.12 -B scripts/t152_warehouse_v2.py --query 英超
py -V:3.12 -B scripts/t152_warehouse_v2.py --selftest
```

## 增量表说明

- `manager_attributes`: (uid, full_name, fourcc, label, category, value, ...)，主键 (uid, fourcc)，值域 0..20。
- `lang_zh_cn`: (uid, dbid, entity, language_id, language, primary_name, ...)，按 uid / primary_name 双语索引。
- `career_history_summary`: (uid, name, person_type, n_periods, year_from, year_to, total_apps, total_goals, last_club_id/name, ...)，person_type ∈ {player, manager}。

- `warehouse_v2_benchmark.json`：`status=complete`，含表清单、行数、体积、典型查询耗时与校验样本。
