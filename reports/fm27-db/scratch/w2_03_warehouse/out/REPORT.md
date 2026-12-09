# W2-03 — FM27 SQLite 全库数仓

- 数据库 `<fm27-db>\scratch\w2_03_warehouse\out\fm27_warehouse.sqlite`，1,517,199,360 B，构建 342.344s，`integrity_check=ok`。
- 89 张表 / 11,981,853 行；证据等级 L1/L2/L3，L4=0。
- `wire_rows` 保留 79 个编号成员的全部字段（zlib JSON），`curated` 表把每张表所有行共有的字段展开成真实列，因此列值无 NULL、也无跨行错位。
- `lang_db.dat` 25 语种 × 15 表 + 25 个 person_names 成员全部按成员闭合解码；`t3` 的 FM27 布局为 `SBSBSSSBSVBHS`（相对 FM24 多 `BH`），三种语言 diff=0。
- 未闭合分支一律标 `held` 并记录精确断点，未做任何猜测或跳字节。

## 表行数

| table | rows |
|---|---:|
| awards | 3,902 |
| basic_people | 701,095 |
| cities | 58,475 |
| clubs | 100,432 |
| comps | 8,084 |
| continents | 7 |
| currencies | 173 |
| lang_en | 528,881 |
| lang_zh_cn | 457,109 |
| lang_zh_tw | 429,309 |
| languages | 126 |
| local_regions | 2,532 |
| name_pools | 1,063,170 |
| national_team_containers | 502 |
| nations | 251 |
| non_pl_hist_summary | 739,120 |
| person_names | 656,362 |
| pl_hist_summary | 646,036 |
| regions | 28 |
| stadiums | 52,406 |
| summary_cities | 55,180 |
| summary_clubs | 96,170 |
| summary_metrics | 64 |
| summary_nations | 251 |
| summary_people | 4,473 |
| summary_stage_names | 7 |
| summary_uid_sets | 2,956 |
| t_client_0 | 3,902 |
| t_client_10 | 251 |
| t_client_18 | 1,681 |
| t_client_19 | 28 |
| t_client_2 | 58,475 |
| t_client_21 | 52,406 |
| t_client_23 | 288 |
| t_client_25 | 8,084 |
| t_client_27 | 398 |
| t_client_3 | 100,432 |
| t_client_35 | 924 |
| t_client_41 | 173 |
| t_client_47 | 2,532 |
| t_client_5 | 7 |
| t_client_6 | 136 |
| t_client_7 | 180 |
| t_client_8 | 126 |
| t_client_9 | 502 |
| t_server_12 | 33,608 |
| t_server_18 | 1,681 |
| t_server_22 | 691 |
| t_server_23 | 288 |
| t_server_26 | 111,809 |
| t_server_27 | 398 |
| t_server_29 | 11,796 |
| t_server_30 | 104,712 |
| t_server_31 | 27,632 |
| t_server_32 | 144 |
| t_server_33 | 35,522 |
| t_server_34 | 9,097 |
| t_server_35 | 924 |
| t_server_36 | 8,276 |
| t_server_37 | 558,864 |
| t_server_38 | 3,577 |
| t_server_39 | 127 |
| t_server_42 | 19,641 |
| t_server_43 | 1,290 |
| t_server_45 | 99,066 |
| t_server_46 | 7 |
| t_server_48 | 5,974 |
| t_server_49 | 1,038,650 |
| t_server_50 | 69 |
| t_server_51 | 31 |
| t_server_58 | 6 |
| t_server_59 | 11,226 |
| t_server_6 | 136 |
| t_server_60 | 61 |
| t_server_62 | 41,414 |
| t_server_63 | 2 |
| t_server_64 | 8,728 |
| t_server_65 | 2,663 |
| t_server_66 | 901 |
| t_server_67 | 6,767 |
| t_server_68 | 253 |
| t_server_69 | 788 |
| t_server_7 | 180 |
| t_server_70 | 13,408 |
| t_server_71 | 581,205 |
| t_server_72 | 459 |
| teams | 100,930 |
| wire_rows | 3,301,147 |
| wire_tables | 79 |

## 查询延迟（20 次均值，毫秒）

- `basic_people_by_uid`: 0.0635
- `clubs_by_uid`: 0.0383
- `clubs_name_like`: error: no such column: col_27
- `lang_en_name_like`: 70.1551
- `lang_zh_cn_by_key`: 0.0498
- `lang_zh_cn_name_like`: 57.1351
- `person_names_by_qualifier`: 0.0318
- `summary_people_name`: 0.5109
- `pl_hist_by_uid`: 0.0361
- `name_pool_like`: 4.6006
- `wire_row_lookup`: 0.0531
- `summary_clubs_by_nation`: 0.1355

## 关键闭合

- 编号表 79/79，共 3,301,147 行，footer 全部闭合。
- basic_people 701,095 行（重建 diff=0）。
- 姓名池 1,063,170 行（uid==ordinal，payload 全闭合）。
- lang_db 成员 400，语言 25，表类型 15。
- 历史聚合 pl 646,036 / non_pl 739,120。

跨库外键与官方悬空 UID 审计见 `fk_audit.json`。
