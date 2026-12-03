# FM27 联赛制作一站式总词典（W5-04）

> 证据等级：L1/L2/L3（editor.exe 静态 + 容器字节闭合 + 官方 XML/DBC）；L4=0。
> 所有字段均来自 `scratch/w5_04_rebuild/out/fm27_league_warehouse.sqlite`，不再返回 `col_N`。
> 业务列取值直接由 W1 wire 语法逐行解码后按 W5-01B 规范路径读取（不是按 `col_N` 偏移猜值）。

## 1. 六张底库业务表

| 表 | 行数 | 说明 |
|---|---:|---|
| league_comps | 8,084 | 赛事/联赛，含赛级、奖杯、颜色、VAR、声望 |
| league_clubs | 100,432 | 俱乐部，W5-01B 具名字段 + EXT-5 Cyfn/球衣/UEFA/贷款/条款 |
| league_teams | 100,930 | 俱乐部队/国家队，含 reputation/stadium/team_type |
| league_nations | 251 | 国家，含经济因子/国籍年限/发展程度 |
| league_ntc | 502 | 男女足 NTC；ordinal 0..250 男足，251..501 女足 |
| league_stadiums | 52,406 | 球场，含容量/城市/坐标/草皮 |

> 另有 `rule_group_fields`（4,723）、`db_changes_fields`（1,918）、`property_index`（4CC↔整数双向）、`hard_enums`（15）。

## 2. 具名字段速查（W5-01B 绑定）

### league_comps

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `fg_colour` | 前景色 | cfcl | 0/3 |
| `bg_colour` | 背景色 | cbcl | 0/4 |
| `trim_colour` | 饰边色 | ctcl | 0/5 |
| `division_level` | 联赛金字塔级别 | levl | 0/9/0/0 |
| `trophy_type` | 奖杯类型 | CTty | 0/9/0/3 |
| `continent_ordinal` | 大洲 | ccti | 0/10 |
| `nation_ordinal` | 国家 | cnti | 0/11 |
| `parent_comp_ordinal` | 上级赛事 | cpcm | 0/13 |
| `reputation` | 声望 | crep | 0/15 |
| `comp_type` | 类型 | dbty | 0/29 |
| `player_gender` | 球员性别 | PLgn | 0/30 |
| `registered_teams_count` | 注册球队 | crgt | 0/32 |
| `var` | 视频助理裁判 | VARt | 0/37/0/2 |
| `goal_line_technology` | 使用门线技术 | HKEt | 0/38/0/2 |

### league_clubs

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `nation_ordinal` | 国家 | Cnti | 0/0, 12/1 |
| `based_nation_ordinal` | 所在地国家 | Cbni | 0/2, 12/3 |
| `continental_cup_nation_ordinal` | 洲际杯赛归属国家 | Cccn | 0/3, 12/4 |
| `city_ordinal` | 城市 | Ccty | 0/4, 12/5 |
| `status` | 状态 | Cprs | 0/8, 12/9 |
| `rich_benefactor` | 富有资助者 | Chsd | 0/13/0/1 |
| `other_income_count` | 其他收入 | Coin | 0/14, 12/15 |
| `regional_divisions_count` | 地区联赛 | Crdl | 0/15, 12/16 |
| `training_ground_ordinal` | 训练基地 | Ctsi | 0/17, 12/18 |

### league_teams

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `reputation` | 声望 | Trep | 10/2, 11/23 |
| `division_ordinal` | 联赛级别所在赛事 | Tdvi | 10/3, 11/24 |
| `next_division_ordinal` | 下赛季联赛 | Tndi | 10/5, 11/26 |
| `stadium_ordinal` | 球场 | Tsti | 10/6, 11/27 |
| `team_type` | 球队类别 | Ttyp | 10/21, 11/42 |
| `max_age` | 最高年龄 | Cmag | 10/24, 11/45 |
| `min_age` | 最低年龄 | Cnag | 10/25, 11/46 |

### league_nations

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `gain_nationality_type` | 取得国籍方式 | Ngct | 0/19 |
| `continent_ordinal` | 大洲 | Ncti | 0/20 |
| `region_ordinal` | 地区 | Nrgi | 0/21 |
| `currency_ordinal` | 货币 | Ncur | 0/23 |
| `state_of_development` | 发展程度 | Nsod | 0/24 |
| `economic_factor` | 经济因子 | Necf | 0/25 |
| `years_to_gain_nationality` | 取得国籍所需年数 | Nygn | 0/27 |
| `languages_count` | 语言 | Nlns | 0/28 |
| `no_dual_nationality` | 不允许双重国籍 | Nndn | 0/42 |

### league_ntc

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `ranking_points` | 排名积分 | Nfrp | 0/9 |
| `game_importance` | 足球重视程度 | Ngim | 0/54 |
| `max_youth_age` | 青少年最高年龄 | Nmya | 0/59 |
| `fa_financial_power` | 足协财力 | Nfap | 0/60 |
| `fa_patience` | 足协耐心 | Nfpa | 0/63 |
| `foreign_manager_likelihood` | 聘用外籍主教练倾向 | Nfml | 0/64 |
| `nation_transfer_pref_count` | 国家转会偏好 | Nntp | 0/67 |
| `continent_transfer_pref_count` | 大洲转会偏好 | Nctp | 0/68 |
| `region_transfer_pref_count` | 地区转会偏好 | Nrtp | 0/69 |
| `year_affiliated` | 加入组织年份 | Nfay | 0/70 |
| `year_federation_affiliated` | 加入联合会年份 | Nfdy | 0/71 |
| `year_association_formed` | 足协成立年份 | Nafy | 0/72 |
| `youth_rating` | 青训评分 | NYRt | 0/73 |

### league_stadiums

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `capacity` | 容量 | Scpy | 0/0 |
| `seating_capacity` | 座席容量 | Sscy | 0/1 |
| `expansion_capacity` | 扩建容量 | Secy | 0/2 |
| `all_seater_capacity` | 全座席赛事容量 | Scas | 0/3 |
| `stadium_decay` | 球场老化程度 | Sdcy | 0/5 |
| `pitch_length` | 场地长度 | Spln | 0/7 |
| `pitch_width` | 场地宽度 | Spwd | 0/8 |
| `pitch_type` | 球场草皮类型 | SsfT | 0/11 |
| `city_ordinal` | 城市 | Scti | 0/72 |
| `latitude` | 纬度 | Slat | 0/76 |
| `longitude` | 经度 | Slon | 0/77 |

## 3. CLUB / NTC 扩展列（EXT-5 实测）

- `league_clubs.cyfn_founded_year`：server/table_extra_3 解码 Cyfn；曼联 1878、阿森纳 1886。
- `kit_count` / `poly_record_count`：L3 多态条款计数（含 NEXT_SALE_PCT / APP_MONEY / STARTING_PLAYER_RECORD）。
- `uefa_coeff_count` / `loan_count`：UEFA 系数历史条数、贷款数量。
- `league_ntc.gender` 由 ordinal 251 分界，附加球衣数/多态数。

## 4. 高级规则与 db_changes 导航

- `rule_group_fields`：4,723 条规则字段声明（1,879 个 distinct code），支持 `module`、`fm27_new`、`comps_frequency`、`basic_comps_frequency`、`code` 索引；`fm27_new=1` 命中 232 行，对应 169 个 distinct FM27 新增 code（同 code 多文件重复声明）。
- `db_changes_fields`：1,918 条实体写入字段，`property_fourcc` / `property_uint` 双向索引，含 `nation_to_ntc_moved`。
- `hard_enums`：15 条硬枚举静态定级与 Frida Hook 点。
- `property_index`：4CC ↔ u32 ↔ s32 双向索引，`query prop 1349481321` 可直接查 `Posi`。

## 5. 常用 SQL

```sql
SELECT name_en, name_zh_cn, cyfn_founded_year, kit_count FROM league_clubs WHERE uid=680;
SELECT * FROM league_comps WHERE uid=11;
SELECT * FROM league_ntc WHERE gender='female' AND name_zh_cn LIKE '%中国%';
SELECT * FROM rule_group_fields WHERE code='competition' LIMIT 20;
SELECT entity, property_fourcc, name_en FROM db_changes_fields WHERE property_uint=1349481321;
```

## 6. 证据链（可复现）

| 环节 | 来源 | 等级 | 关键事实 |
|---|---|---|---|
| 行语法 | `w2_01_fm27_reader`（W1 Unicorn/IDA 反汇编推导） | L3 | 6 张表 13 万行全量 `_walk` 无错，footer diff=0 |
| 列语义 | `w5_01_league6_wire`（editor.exe RTTI + 写入点） | L3 | 877 列中 252 列具名，63 列落到业务列 |
| 列取值 | 本任务逐行重解 wire 后按规范路径取值 | L1 | 展示样例 544/544 单元格与 W5-01B 导出值完全一致 |
| 扩展列 | `ext5_server_extra`（table_extra_3/9） | L1 | 5 个成员 diff=0，曼联 1878 / 阿森纳 1886 |
| 规则字典 | `w5_02`（官方 format XML） | L2 | 80 XML / 4,723 声明 / 169 新增 code |
| db_changes | `w5_03`（官方 DBC + editor 静态） | L2/L3 | 1,918 字段 / 2,215 4CC 索引 / 15 硬枚举 |

> 本数仓**未使用** `col_N` 偏移猜值作为取值路径：`col_N` 仅作为与 W2 仓库的交叉引用保留。

## 7. 名称与口径说明

- `name_en` / `name_zh_cn` 取自只读 `lang_en` / `lang_zh_cn`（table_type 3/9/10/21/24/25）。
- FM27 的 `lang_db` 没有 table_type=10（nations）行：国家名实际存在 table_type=9 上，构建时按 `row_key` 回填到 `league_nations`。
- 同样没有 table_type=24（teams）行：`league_teams` 的名称按 uid 从所属 club（3）或 nation（9）回填，100,679/100,930 有名称；剩余 251 行是女足 NTC。
- 女足 NTC（ordinal ≥ 251）无 lang 名称，`name_en` 为空是数据事实，非解析缺失。
- 两个具名口径不可混用：**252** 是 W5-01B 的 wire 列具名数（分母 877）；**63** 是本数仓可直接 SELECT 的业务列数。
- 归档闭合口径：W1-02 的 30 个非编号成员 + EXT-5 新增闭合，当前 29/30，`client/simple_vars` 仍 held（如实计入，不冒充 30/30）。

## 8. 空值语义（不是解析缺失）

| 表 | 空值列 | 解释 |
|---|---|---|
| league_comps | var 7,949 / goal_line_technology 8,026 | 实测仅 135 / 58 行的 wire 上有 `0/37/0/2` / `0/38/0/2` 子块，其余行该路径不存在（非解析丢失） |
| league_clubs | name 4 | 4 个 LEAGUE_BODY_CLUB 变体行（uid 2000000000-3）无 lang 名称 |
| league_clubs | rich_benefactor 4 | 同上变体行无该子块 |
| league_clubs | uefa_coeff_count 99,740 | 只有 692 家有 UEFA 系数历史 |
| league_teams | name_en 251 | 女足 NTC 无 lang 名称 |
| league_ntc | name_en 251 | 同上 |

## 9. 覆盖率前后总账

```json
{
  "schema": "fm27.w5_04.coverage_comparison",
  "evidence_level": "L1/L2/L3 static evidence composition; L4=0",
  "L4": 0,
  "dat_archive_closure": {
    "scope": "server_db + client_db + summary.dat 的 30 个非编号成员（W1-02 口径）",
    "before_wave5": {
      "closed": 24,
      "total": 30,
      "ratio": 0.8
    },
    "after_wave5": {
      "closed": 29,
      "total": 30,
      "ratio": 0.9666666666666667,
      "closed_by_wave5": [
        "client/table_extra_3",
        "client/table_extra_9",
        "server/simple_vars",
        "server/table_extra_3",
        "server/table_extra_9"
      ],
      "still_held": [
        "client/simple_vars"
      ]
    }
  },
  "league6_named_columns": {
    "scope": "W5-01B 具名口径：server 6 张联赛表的全部 877 个 wire 列",
    "before_wave5": 90,
    "after_wave5": 252,
    "total_wire_columns": 877,
    "ratio_before": 0.10262257696693272,
    "ratio_after": 0.28734321550741165,
    "named_plus_internal_ratio": 0.3215507411630559,
    "meets_w5_01b_target": false
  },
  "naming_scopes": {
    "note": "两个具名口径不可混用：252 是 wire 列具名数，63 是数仓可直接查询的业务列数。",
    "wire_named_columns": 252,
    "warehouse_business_columns": 63
  },
  "rule_group_dictionary": {
    "before_wave5": {
      "fields": 0,
      "xml": 0,
      "fm27_new": 0
    },
    "after_wave5": {
      "fields": 4723,
      "xml": 80,
      "fm27_new": 169,
      "enums": 67,
      "comps_members": 1340
    }
  },
  "db_changes_dictionary": {
    "before_wave5": {
      "fields": 0,
      "property_index": 0
    },
    "after_wave5": {
      "fields": 1918,
      "property_index": 2215,
      "official_dbc_samples": 68,
      "nation_to_ntc_fields": 353,
      "nation_to_ntc_migration_list_size": 358,
      "nation_to_ntc_flag_note": "summary 的 353 为 W5-03 去重后口径；nation_migrations 原始清单 358 条，数仓 nation_to_ntc_moved=1 按原始清单打标。"
    }
  },
  "hard_enums": {
    "before_wave5": {
      "statically_graded": 5
    },
    "after_wave5": {
      "total": 15,
      "statically_graded": 10,
      "grade_counts": {
        "STATIC_EXACT": 5,
        "L3_MAPPING_EXTRACTED": 5,
        "STATIC_RULE": 1,
        "STATIC_PARTIAL": 2,
        "WAVE2_HOOK_REQUIRED": 2
      }
    }
  },
  "new_league_warehouse": {
    "named_entity_columns": 63,
    "total_columns": 101,
    "identity_and_name_columns": 30,
    "derived_columns": 8,
    "named_share_of_data_columns": 1.0,
    "table_counts": {
      "league_comps": 8084,
      "league_clubs": 100432,
      "league_teams": 100930,
      "league_nations": 251,
      "league_ntc": 502,
      "league_stadiums": 52406
    },
    "table_column_counts": {
      "league_comps": 19,
      "league_clubs": 19,
      "league_teams": 12,
      "league_nations": 14,
      "league_ntc": 21,
      "league_stadiums": 16
    },
    "extra_columns": {
      "league_clubs": [
        "cyfn_founded_year",
        "kit_count",
        "uefa_coeff_count",
        "loan_count",
        "poly_record_count"
      ],
      "league_ntc": [
        "kit_count",
        "poly_record_count"
      ]
    },
    "integrity_check": "ok"
  }
}
```
