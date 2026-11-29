# FM27 联赛 db_changes 实战速查

## 1. 基本写法

- `property` 的 XML 整数值 = 4CC 大端 DWORD（如 `ccti` = 1667462249）。
- 外层必带 `database_table_type`, `db_unique_id`, `property`, `new_value`, `version`, `db_random_id`。
- 新建实体用 `ADDR`：`new_value` 是 record，内含目标 `database_table_type`。
- 实体引用用 record：`contents`(u64) + `DBID`(整数)。
- 列表用 list + record，子字段见词典的 `list_item_fields`；`crgt` 子字段为 Ttea/nati/year/info。
- 男/女足用 `PLgn`：male=0、female=1；NTC 专属字段 `Ne10/Neu6/Neu7/Nfap/Nntp` 必须 tt=9。

## 2. 高频属性

- `ccti` u32=1667462249 signed=1667462249
- `Ncti` u32=1315140713 signed=1315140713
- `Cdvi` u32=1130657385 signed=1130657385
- `Cndi` u32=1131308137 signed=1131308137
- `Cnam` u32=1131307373 signed=1131307373
- `Csnm` u32=1131638381 signed=1131638381
- `Cl3n` u32=1131164526 signed=1131164526
- `crgt` u32=1668441972 signed=1668441972
- `PLgn` u32=1347184494 signed=1347184494
- `Nfrp` u32=1315336816 signed=1315336816
- `Snam` u32=1399742829 signed=1399742829
- `ADDR` u32=1094992978 signed=1094992978
- `comm` u32=1668246893 signed=1668246893
- `DELE` u32=1145392197 signed=1145392197

## 3. 官方 DBC 真实样例（模板）

官方 22 个 DBC 共 16126 条变更，属性种类 102。
### crgt（151 次，首见 youthleague.dbc）

```xml
<record><int8 id="database_table_type" value="25"/><pair32 id="db_unique_id" value="214404 / 214404"/><flags id="property" value="crgt"/><record id="new_value"><flags id="id  " value="1853322860"/><int8 id="lsop" value="3"/></record><int16 id="version" value="3753"/><integer id="db_random_id" value="899933163"/></record>
```

### Cnam（106 次，首见 brazil_kits.dbc）

```xml
<record><int8 id="database_table_type" value="3"/><pair32 id="db_unique_id" value="19382040 / 19382040"/><flags id="property" value="Cnam"/><string id="new_value" value="RFC"/><int16 id="version" value="3713"/><integer id="db_random_id" value="983866695"/><string id="old_value" value="Retrô Futebol Clube Brasil"/><boolean id="ISCF" value="true"/><boolean id="ISLF" value="true"/></record>
```

### Snam（11 次，首见 fv_licensing_changes.dbc）

```xml
<record><int8 id="database_table_type" value="21"/><pair32 id="db_unique_id" value="1000 / 1000"/><flags id="property" value="Snam"/><string id="new_value" value="Stade Marcel Tribut"/><int16 id="version" value="3753"/><integer id="db_random_id" value="807964248"/><string id="old_value" value="Stade Marcel-Tribut"/><boolean id="ISCF" value="true"/><boolean id="ISLF" value="true"/><integer id="DBCI" value="3921473"/></record>
```

### ADDR（1 次，首见 uae_board_memebers_new.dbc）

```xml
<record><int8 id="database_table_type" value="55"/><pair32 id="db_unique_id" value="1 / 1"/><flags id="property" value="ADDR"/><record id="new_value"><int8 id="database_table_type" value="1"/><flags id="dcty" value="1"/><pair32 id="db_unique_id" value="2002042489 / 939947854"/></record><int16 id="version" value="3722"/><integer id="db_random_id" value="104867065"/><boolean id="ISCF" value="true"/></record>
```

### DELE（2455 次，首见 fv_licensing_changes.dbc）

```xml
<record><int8 id="database_table_type" value="0"/><pair32 id="db_unique_id" value="2000070719 / 2000070719"/><flags id="property" value="DELE"/><boolean id="new_value" value="true"/><int16 id="version" value="3753"/><integer id="db_random_id" value="224467043"/><boolean id="ISCF" value="true"/><integer id="DBCI" value="5233484"/></record>
```

### comm（3626 次，首见 create a club.dbc）

```xml
<record><int8 id="database_table_type" value="55"/><integer id="db_unique_id" value="ff"/><flags id="property" value="comm"/><string id="new_value" value=""BLOCKED_TEAM_NAME" "Adelaide""/><int16 id="version" value="2270"/><integer id="db_random_id" value="109979721"/></record>
```

## 4. FM24 → FM27 迁移红线

- `nation` → NTC 派生搬迁 358 个字段；summary 基线 353。
- 已删除 56 个码；异型：`Nfrp` integer→real，`lpnd` string→date。
- 不要把女足球队/赛事写到男足实体；PLgn 与 NTC tt=9 是硬红线。

## 5. 硬枚举

- `Posi`: STATIC_EXACT，静态值 15，Hook VA 0x1401bf8e0
- `afms`: L3_MAPPING_EXTRACTED，静态值 0，Hook VA 0x1401bd537
- `crrp`: STATIC_RULE，静态值 0，Hook VA 0x1401bfcdf
- `dfms`: L3_MAPPING_EXTRACTED，静态值 0，Hook VA 0x1401bd544
- `foms`: L3_MAPPING_EXTRACTED，静态值 0，Hook VA 0x1401bd510
- `mdbj`: STATIC_EXACT，静态值 177，Hook VA 0x1401be145
- `mdjc`: STATIC_PARTIAL，静态值 2，Hook VA 0x1401be7d1
- `mdjz`: STATIC_EXACT，静态值 178，Hook VA 0x1401be152
- `mdnj`: STATIC_PARTIAL，静态值 12，Hook VA 0x1401be763
- `mj+c`: STATIC_EXACT，静态值 179，Hook VA 0x1401be15f
- `nprl`: RUNTIME_CAPTURE_REQUIRED，静态值 0，Hook VA 0x1401bf021
- `ovrl`: RUNTIME_CAPTURE_REQUIRED，静态值 0，Hook VA 0x1401becee
- `pfms`: L3_MAPPING_EXTRACTED，静态值 0，Hook VA 0x1401bd51d
- `sfms`: L3_MAPPING_EXTRACTED，静态值 0，Hook VA 0x1401bd52a
- `subs`: STATIC_EXACT，静态值 91，Hook VA 0x14000eeef
