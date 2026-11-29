# FM27 联赛制作一站式总词典（W5-04）

> 证据等级：L1/L2/L3（editor.exe 静态 + 容器字节闭合 + 官方 XML/DBC）；L4=0。
> 所有字段均来自 `.work/w5_04_rebuild/out/fm27_league_warehouse.sqlite`，不再返回 `col_N`。

## 1. 六张底库业务表

| 表 | 行数 | 说明 |
|---|---:|---|
| league_comps | 8,084 | 赛事/联赛，含赛级、奖杯、颜色、VAR、声望 |
| league_clubs | 100,432 | 俱乐部，W5-01B 具名字段 + EXT-5 Cyfn/球衣/UEFA/贷款/条款 |
| league_teams | 100,930 | 俱乐部队/国家队，含 reputation/stadium/team_type |
| league_nations | 251 | 国家，含经济因子/国籍年限/发展程度 |
| league_ntc | 502 | 男女足 NTC；ordinal 0..250 男足，251..501 女足 |
| league_stadiums | 52,406 | 球场，含容量/城市/坐标/草皮 |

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
| `nation_ordinal` | 国家 | Cnti | 0/0 |
| `based_nation_ordinal` | 所在地国家 | Cbni | 0/2 |
| `continental_cup_nation_ordinal` | 洲际杯赛归属国家 | Cccn | 0/3 |
| `city_ordinal` | 城市 | Ccty | 0/4 |
| `status` | 状态 | Cprs | 0/8 |
| `rich_benefactor` | 富有资助者 | Chsd | 0/13/0/1 |
| `other_income_count` | 其他收入 | Coin | 0/14 |
| `regional_divisions_count` | 地区联赛 | Crdl | 0/15 |
| `training_ground_ordinal` | 训练基地 | Ctsi | 0/17 |

### league_teams

| 输出列 | 中文 | fourcc | wire 路径 |
|---|---|---|---|
| `reputation` | 声望 | Trep | 10/2 |
| `division_ordinal` | 联赛级别所在赛事 | Tdvi | 10/3 |
| `next_division_ordinal` | 下赛季联赛 | Tndi | 10/5 |
| `stadium_ordinal` | 球场 | Tsti | 10/6 |
| `team_type` | 球队类别 | Ttyp | 10/21 |
| `max_age` | 最高年龄 | Cmag | 10/24 |
| `min_age` | 最低年龄 | Cnag | 10/25 |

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

- `league_clubs.cyfn_founded_year`：server/table_extra_3 解码 Cyfn；保留数据库原值，不用外部参考年替换。
- `kit_count` / `poly_record_count`：L3 多态条款计数（含 NEXT_SALE_PCT / APP_MONEY / STARTING_PLAYER_RECORD）。
- `uefa_coeff_count` / `loan_count`：UEFA 系数历史条数、贷款数量。
- `league_ntc.gender` 由 ordinal 251 分界，附加球衣数/多态数。

## 4. 高级规则与 db_changes 导航

- `rule_group_fields`：4,723 条规则字段，支持 `module`、`fm27_new`、`comps_frequency`、`basic_comps_frequency`、`code` 索引。
- `db_changes_fields`：1,918 条实体写入字段，`property_fourcc` / `property_uint` 双向索引，含 `nation_to_ntc_moved`。
- `hard_enums`：15 条硬枚举静态定级与 Frida Hook 点。

## 5. 常用 SQL

```sql
SELECT name_en, name_zh_cn, cyfn_founded_year, kit_count FROM league_clubs WHERE uid=680;
SELECT * FROM league_comps WHERE uid=11;
SELECT * FROM league_ntc WHERE gender='female' AND name_zh_cn LIKE '%中国%';
SELECT * FROM rule_group_fields WHERE code='competition' LIMIT 20;
SELECT entity, property_fourcc, name_en FROM db_changes_fields WHERE property_uint=1349481321;
```

## 6. 覆盖率前后总账

```json
{
  "schema": "fm27.w5_04.coverage_comparison",
  "evidence_level": "L1/L2/L3 static evidence composition; L4=0",
  "L4": 0,
  "dat_archive_closure": {
    "before_metadata_export": {
      "closed": 29,
      "total": 30,
      "ratio": 0.9666666666666667
    },
    "after_metadata_export": {
      "closed": 30,
      "total": 30,
      "ratio": 1.0,
      "all_member_diffs_zero": true
    }
  },
  "league6_named_columns": {
    "before_metadata_export": 90,
    "after_metadata_export": 252,
    "total_wire_columns": 877,
    "ratio_before": 0.10262257696693272,
    "ratio_after": 0.28734321550741165
  },
  "rule_group_dictionary": {
    "before_metadata_export": {
      "fields": 0,
      "xml": 0,
      "fm27_new": 0
    },
    "after_metadata_export": {
      "fields": 4723,
      "xml": 80,
      "fm27_new": 169,
      "enums": 67,
      "comps_members": 1340
    }
  },
  "db_changes_dictionary": {
    "before_metadata_export": {
      "fields": 0,
      "property_index": 0
    },
    "after_metadata_export": {
      "fields": 1918,
      "property_index": 2215,
      "official_dbc_samples": 68,
      "nation_to_ntc_fields": 358
    }
  },
  "hard_enums": {
    "before_metadata_export": {
      "statically_graded": 5
    },
    "after_metadata_export": {
      "total": 15,
      "statically_graded": 10,
      "grade_counts": {
        "STATIC_EXACT": 5,
        "L3_MAPPING_EXTRACTED": 5,
        "STATIC_RULE": 1,
        "STATIC_PARTIAL": 2,
        "RUNTIME_CAPTURE_REQUIRED": 2
      }
    }
  },
  "new_league_warehouse": {
    "named_entity_columns": 63,
    "total_business_columns": 100,
    "ratio": 0.63,
    "table_counts": {
      "league_comps": 8084,
      "league_clubs": 100432,
      "league_teams": 100930,
      "league_nations": 251,
      "league_ntc": 502,
      "league_stadiums": 52406
    },
    "integrity_check": "ok"
  }
}
```
