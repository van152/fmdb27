# FM27 联赛规则组（`format/rule group/`）全量中英文字段词典与官方用法索引

证据：L1 官方 XML / cbd. v4 静态字节闭合 + L2 跨档对照 · **L4 = 0** · 生成于 `2026-11-29T07:15:05.821351+00:00`

本手册只解释编辑器规则**声明**与官方赛制流**实际写法**；不宣称运行时语义已完成 L3/L4 验证。
官方英文名与枚举值取自 `format.fmf`；中文名按 FM 足球经理通用术语翻译，无法从官方名翻译时明确标 `code_fallback`。
`comps.dbc` 的频次按 1,340 个**赛制流成员**统计，同一赛事可能有多个赛季/分支成员，不等于去重赛事数。

## 目录

1. [怎么查](#1-怎么查)
2. [覆盖率总览](#2-覆盖率总览)
3. [官方赛制高频 Top 200](#3-官方赛制高频-top-200)
4. [联赛制作专题速查](#4-联赛制作专题速查)
5. [模块字段索引](#5-模块字段索引)
6. [FM27 新增 169 规则字段](#6-fm27-新增-169-规则字段)
7. [枚举取值速查](#7-枚举取值速查)
8. [规则 XML 文件清单](#8-规则-xml-文件清单)
9. [证据边界](#9-证据边界)

## 1. 怎么查

```powershell
py -V:3.12 -B scripts/w5_02_rule_group_dict.py search 外援
py -V:3.12 -B scripts/w5_02_rule_group_dict.py search promotion_places
py -V:3.12 -B scripts/w5_02_rule_group_dict.py module 升降级
py -V:3.12 -B scripts/w5_02_rule_group_dict.py --module 洲际名额
py -V:3.12 -B scripts/w5_02_rule_group_dict.py --search AttV --json
```

机读全量数据：`scratch/w5_02_rule_group_dict/out/fm27_rule_group_dictionary.json`。
可用模块：赛事总纲、基础规则模板、联赛积分与升降级、杯赛轮次与晋级、赛程与日期规则、转会与租借规则、注册阵容与外援U23、洲际资格体系、参赛队选取、纪律与红黄牌、阶段与分组、合同与选秀、规则验证测试、枚举与取值、国家级规则、其他规则。
常用别名：外援注册 / U23 / 转会窗 / 升降级附加赛 / 洲际名额 / 赛程规则 / 红黄牌。

## 2. 覆盖率总览

| 指标 | 数值 |
|---|---|
| 规则 XML 文件 | 80 |
| 根规则组 | 141 |
| 字段声明（含重复码/多父路径） | 4,723 |
| 不同字段码 | 1,879 |
| 有官方英文名 | 4,679 |
| 有中文译名（含 code_fallback） | 4,723 |
| 由官方英文名翻译的中文名 | 4,679 |
| 全局/补充枚举表与枚举项 | 67 / 1,741 |
| 字段内联枚举项 | 1,635 |
| `comps.dbc` 成员（规则/赛程块） | 1,340（1,272/68） |
| `comps.dbc` 不同语义码 | 1,058 |
| XML 字段码在官方赛制流命中 | 159（8.46%） |
| 高频 Top 200 | 200 |
| FM27 新增规则字段 | 169/169（100.0%） |
| `basic comps.fmf` 国家模板 | 61 |
| 解析错误 | 0 |

## 3. 官方赛制高频 Top 200

排名按 `comps.dbc` 全部赛制流成员（含嵌套规则节点）出现次数降序；`XML` 列标出是否有规则组声明。

| # | 字段码 | 中文 | 官方英文 | 类型 | 频次 | 代表官方赛事 | XML |
|---|---|---|---|---|---|---|---|
| 1 | `comp` | 联赛级别 | Division | database_record_uniq… | 28,325 | rsa comps, rsa prem, egy prem 2025 | 是 |
| 2 | `dyow` | 日的周 | Day Of Week | day_of_week | 17,837 | rsa prem, aus nsl 12 teams, aus nsl 13 teams | 是 |
| 3 | `year` | 年份 | Year | integer | 17,613 | rsa prem, rsa fa cup, aus nsl 12 teams | 是 |
| 4 | `mnsn` | 未在规则 XML 声明 | — | — | 17,194 | chn u23, rsa ko cup, chn u20 | 否 |
| 5 | `type` | 类型 | Type | enum | 16,873 | rsa rules, egy rules, rsa prem | 是 |
| 6 | `dyom` | 未在规则 XML 声明 | — | — | 15,072 | rsa prem, rsa fa cup, rsa ko cup | 否 |
| 7 | `mont` | 月 | Month | month | 15,072 | rsa prem, rsa fa cup, rsa ko cup | 是 |
| 8 | `stgn` | 未在规则 XML 声明 | — | — | 13,179 | chn u20, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 9 | `time` | 时间 | Time | time | 12,311 | 中国足协杯 / Chinese FA Cup, rsa fa cup, aus ffa cup | 是 |
| 10 | `strl` | 未在规则 XML 声明 | — | — | 10,716 | aus nsl 12 teams, aus nsl 13 teams, wmn aus nsl 11 teams | 否 |
| 11 | `ntms` | 数量的名额 | Number Of Places | integer | 10,581 | aus nsl 13 teams, aus nsl 12 teams, wmn aus nsl 11 teams | 是 |
| 12 | `levl` | 联赛级别 | Division Level | integer | 9,791 | rsa prem, rsa reserves diski, aus nsl 13 teams | 是 |
| 13 | `crk` | 未在规则 XML 声明 | — | — | 9,384 | chn u20, chn u23, idn piala presiden cup | 否 |
| 14 | `in_2` | 其他赛事年份 | Other Competition Year | integer | 9,246 | chn u23, rsa ko cup, rsa fa cup | 是 |
| 15 | `team` | 球队 | Team | database_record_uniq… | 9,239 | chn u20, chn u23, aus nsl 12 teams | 是 |
| 16 | `stag` | 阶段名称 | Stage Name | database_record_uniq… | 9,076 | hon u18 prem championship, chn u20, hon u18 prem challenge | 是 |
| 17 | `nmmt` | 未在规则 XML 声明 | — | — | 8,593 | 中国足协杯 / Chinese FA Cup, aus ffa cup, aus nsl 12 teams | 否 |
| 18 | `id_2` | 未在规则 XML 声明 | — | — | 6,464 | rsa prem, chn rules, rsa first | 否 |
| 19 | `id_1` | 未在规则 XML 声明 | — | — | 5,982 | rsa prem, chn rules, rsa first | 否 |
| 20 | `stnm` | 阶段名称 | Stage Name | database_record_uniq… | 5,946 | 中国足协杯 / Chinese FA Cup, rsa fa cup, aus nsl 12 teams | 是 |
| 21 | `Ttea` | 球队 | Team | database_record_uniq… | 5,935 | ind u18 nfl, idn league two, aus nsl 12 teams | 是 |
| 22 | `przm` | 未在规则 XML 声明 | — | — | 5,454 | chn first relegation playoff, rsa prem, rsa reserves diski | 否 |
| 23 | `cash` | 工资 | Wage | cash | 4,735 | rsa first, rsa prem, chn first relegation playoff | 是 |
| 24 | `seed` | 种子 | Seeding | integer | 4,303 | chn u20, aus ffa cup, aus nsl 12 teams | 是 |
| 25 | `lwrk` | 未在规则 XML 声明 | — | — | 4,298 | chn u20, idn piala presiden cup, chn u23 | 否 |
| 26 | `hgrk` | 未在规则 XML 声明 | — | — | 4,296 | chn u20, idn piala presiden cup, chn u23 | 否 |
| 27 | `in_1` | 杯赛1名额 | Cup 1 Places | string | 4,076 | idn piala presiden cup, idn league two, rsa prem | 是 |
| 28 | `indx` | 球衣 | Kit | enum | 3,889 | aus nsl 12 teams, aus nsl 13 teams, wmn aus nsl 11 teams | 是 |
| 29 | `date` | 日期 | Date | date | 3,674 | 中国足协杯 / Chinese FA Cup, rsa fa cup, egy fa cup | 是 |
| 30 | `tvty` | 电视 | TV | enum | 3,615 | egy prem 2025, egy prem 2026, egy prem 2027 | 是 |
| 31 | `sbsn` | 未在规则 XML 声明 | — | — | 3,600 | chn u20, idn cup, kor fa cup 2025 | 否 |
| 32 | `semt` | 未在规则 XML 声明 | — | — | 3,573 | chn u20, aus ffa cup, idn league cup | 否 |
| 33 | `mxtm` | 最高的俱乐部所需 | Maximum Of Clubs Needed | integer | 3,487 | aus ffa cup, chn comps, chn first relegation playoff | 是 |
| 34 | `curr` | 当前排名 | Current Ranking | string | 3,455 | chn rules, rsa prem, chn first relegation playoff | 是 |
| 35 | `mtrl` | 未在规则 XML 声明 | — | — | 3,322 | 中国足协杯 / Chinese FA Cup, rsa fa cup, egy fa cup | 否 |
| 36 | `ofsd` | 未在规则 XML 声明 | — | — | 3,266 | 中国足协杯 / Chinese FA Cup, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 37 | `dyof` | 数量的天数至移动按 | Number Of Days To Move By | integer | 3,220 | 中国足协杯 / Chinese FA Cup, aus ffa cup, rsa fa cup | 是 |
| 38 | `tvmt` | 未在规则 XML 声明 | — | — | 3,120 | rsa prem, egy prem 2025, egy prem 2026 | 否 |
| 39 | `ndow` | 未在规则 XML 声明 | — | — | 2,992 | rsa prem, idn league two, idn league one | 否 |
| 40 | `ntim` | 未在规则 XML 声明 | — | — | 2,879 | kor k league challenge, rsa prem, egy prem 2025 | 否 |
| 41 | `nmsn` | 未在规则 XML 声明 | — | — | 2,871 | idn league two, hon u18 prem championship, aus nsl 12 teams | 否 |
| 42 | `info` | 百分比 | Percentage | integer | 2,815 | nam leagues cup, asi, idn league two | 是 |
| 43 | `desc` | 描述 | Description | string | 2,564 | egy rules, egy super cup, rsa diski shield | 是 |
| 44 | `prio` | 优先级 | Priority | integer | 2,556 | aus ffa cup, rsa ko cup, aus nsl 12 teams | 是 |
| 45 | `nmlg` | 未在规则 XML 声明 | — | — | 2,503 | 中国足协杯 / Chinese FA Cup, rsa fa cup, egy fa cup | 否 |
| 46 | `drdt` | 平局日期 | Draw Date | date_fields | 2,495 | 中国足协杯 / Chinese FA Cup, rsa fa cup, egy fa cup | 是 |
| 47 | `subr` | 未在规则 XML 声明 | — | — | 2,462 | egy prem 2025, egy prem 2026, egy prem 2027 | 否 |
| 48 | `topp` | 初始索引 | Starting Index | integer | 2,371 | chn u20, aus nsl 12 teams, aus nsl 13 teams | 是 |
| 49 | `hidl` | 未在规则 XML 声明 | — | — | 2,365 | rsa fa cup, chn rules, rsa ko cup | 否 |
| 50 | `tems` | 球队 | Teams | integer | 2,340 | egy prem 2025, egy prem 2026, egy prem 2027 | 是 |
| 51 | `igmt` | 未在规则 XML 声明 | — | — | 2,328 | jpn cup, jpn cup 2025, kor comps | 否 |
| 52 | `nmxt` | 未在规则 XML 声明 | — | — | 2,276 | 中国足协杯 / Chinese FA Cup, rsa fa cup, egy fa cup | 否 |
| 53 | `strq` | 要求 | Requirements | integer | 2,272 | egy prem 2025, egy prem 2026, egy prem 2027 | 是 |
| 54 | `lwdl` | 联赛级别 | Division Level | integer | 2,075 | rsa fa cup, rsa ko cup, chn rules | 是 |
| 55 | `sche` | 未在规则 XML 声明 | — | — | 1,860 | chn u20, rsa prem, rsa first | 否 |
| 56 | `btpl` | 未在规则 XML 声明 | — | — | 1,858 | chn u20, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 57 | `bsyo` | 未在规则 XML 声明 | — | — | 1,743 | jpn league cup 2025, chn rules, jpn rules | 否 |
| 58 | `Nnat` | 国家 | Nation | database_record_uniq… | 1,652 | aus ffa cup, ind comps, hon canton interport | 是 |
| 59 | `sdfd` | 未在规则 XML 声明 | — | — | 1,644 | chn rules, rsa prem, aus rules | 否 |
| 60 | `pref` | 未在规则 XML 声明 | — | — | 1,583 | hon u18 prem championship, chn u20, egy prem 2025 | 否 |
| 61 | `valu` | 未在规则 XML 声明 | — | — | 1,575 | chn rules, kor rules, mas rules | 否 |
| 62 | `nrpl` | 未在规则 XML 声明 | — | — | 1,552 | rsa first, rsa prem, chn first relegation playoff | 否 |
| 63 | `lrnk` | 未在规则 XML 声明 | — | — | 1,549 | jpn league cup 2026, jpn league cup 2025, idn cup | 否 |
| 64 | `wrnk` | 未在规则 XML 声明 | — | — | 1,549 | jpn league cup 2026, jpn league cup 2025, idn cup | 否 |
| 65 | `drrl` | 未在规则 XML 声明 | — | — | 1,543 | aus ffa cup, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 66 | `mntm` | 最低的俱乐部所需 | Minimum Of Clubs Needed | integer | 1,510 | aus comps, chn comps, rsa comps | 是 |
| 67 | `ftac` | 未在规则 XML 声明 | — | — | 1,478 | rsa prem, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 68 | `stdt` | 开始日期 | Start Date | date | 1,464 | hon prem, hon prem 11 teams, hon prem compat | 是 |
| 69 | `edfd` | 未在规则 XML 声明 | — | — | 1,458 | rsa prem, chn rules, aus rules | 否 |
| 70 | `rank` | 未在规则 XML 声明 | — | — | 1,448 | chn u20, chn u23, hon u18 | 否 |
| 71 | `cmty` | 未在规则 XML 声明 | — | — | 1,443 | chn rules, kor rules, mas rules | 否 |
| 72 | `tmPL` | 未在规则 XML 声明 | — | — | 1,441 | asi challenge league, jpn cup, jpn cup 2025 | 否 |
| 73 | `bsyi` | 未在规则 XML 声明 | — | — | 1,438 | rsa first, rsa prem, chn rules | 否 |
| 74 | `ctin` | 未在规则 XML 声明 | — | — | 1,428 | jpn league cup 2026, jpn league cup 2025, jpn second third 2026 specia… | 否 |
| 75 | `nxss` | 未在规则 XML 声明 | — | — | 1,401 | kor comps, sam, nam | 否 |
| 76 | `umox` | 未在规则 XML 声明 | — | — | 1,398 | kor comps, sam, nam | 否 |
| 77 | `rst1` | 未在规则 XML 声明 | — | — | 1,388 | kor reserve, jpn reserves 2026, hon u18 prem fa cup | 否 |
| 78 | `uhtt` | 未在规则 XML 声明 | — | — | 1,380 | kor reserve, jpn reserves 2026, hon u18 prem fa cup | 否 |
| 79 | `sort` | 未在规则 XML 声明 | — | — | 1,377 | chn u20, egy prem 2025, egy prem 2026 | 否 |
| 80 | `posn` | 位置 | Position | integer | 1,349 | jpn first 2026, idn league one, ksa premier | 是 |
| 81 | `tvds` | 日期已处理电视比赛 | Date Processed TV Matches | date | 1,336 | 中国足协杯 / Chinese FA Cup, aus nsl 12 teams, aus nsl 13 teams | 是 |
| 82 | `srcc` | 未在规则 XML 声明 | — | — | 1,326 | kor k league classic 12, hon u18 prem championship, idn league two | 否 |
| 83 | `mtdy` | 未在规则 XML 声明 | — | — | 1,275 | chn u20, egy prem 2025, egy prem 2026 | 否 |
| 84 | `styo` | 未在规则 XML 声明 | — | — | 1,261 | egy fa cup, egy league cup, egy league cup 2025 | 否 |
| 85 | `nrds` | 未在规则 XML 声明 | — | — | 1,248 | chn u20, chn u23, hon u18 | 否 |
| 86 | `enmn` | 未在规则 XML 声明 | — | — | 1,237 | egy fa cup, egy league cup, egy league cup 2025 | 否 |
| 87 | `stmn` | 未在规则 XML 声明 | — | — | 1,237 | egy fa cup, egy league cup, egy league cup 2025 | 否 |
| 88 | `lfte` | 未在规则 XML 声明 | — | — | 1,212 | kor k league classic 12, hon u18 prem championship, bel first compat | 否 |
| 89 | `dats` | 未在规则 XML 声明 | — | — | 1,184 | chn u23, hon u18, egy prem 2025 | 否 |
| 90 | `endt` | 结束日期 | End Date | date | 1,159 | hon prem, hon prem 11 teams, hon prem compat | 是 |
| 91 | `lcrg` | 本地地区 | Local Region | database_record_uniq… | 1,105 | jpn cup, jpn cup 2025, nor cup | 是 |
| 92 | `chcl` | 未在规则 XML 声明 | — | — | 1,098 | chn u20, chn u23, hon u18 | 否 |
| 93 | `mxto` | 未在规则 XML 声明 | — | — | 1,097 | jpn cup, jpn cup 2025, idn league cup | 否 |
| 94 | `nmrp` | 未在规则 XML 声明 | — | — | 1,086 | 中国足协杯 / Chinese FA Cup, rsa fa cup, idn cup | 否 |
| 95 | `lsdi` | 未在规则 XML 声明 | — | — | 1,074 | kor k league challenge, kor k league challenge 17, kor k league challe… | 否 |
| 96 | `gpid` | 未在规则 XML 声明 | — | — | 1,057 | ind u18 nfl, 南美解放者杯 / Copa Libertadores, idn league cup | 否 |
| 97 | `enyo` | 未在规则 XML 声明 | — | — | 1,050 | egy fa cup, egy league cup, egy league cup 2025 | 否 |
| 98 | `rnds` | 轮次[赛事阶段类型用于panel] | Rounds[COMP stage type for panel] | list | 1,032 | aus nsl 12 teams, aus nsl 13 teams, hon u18 prem championship | 是 |
| 99 | `srnd` | 未在规则 XML 声明 | — | — | 1,032 | aus nsl 12 teams, aus nsl 13 teams, hon u18 prem championship | 否 |
| 100 | `SrTs` | 未在规则 XML 声明 | — | — | 956 | nam canadian champions league, asi champions league 2, idn league cup | 否 |
| 101 | `fxds` | 未在规则 XML 声明 | — | — | 955 | rsa ko cup, rsa prem, rsa fa cup | 否 |
| 102 | `ctmp` | 未在规则 XML 声明 | — | — | 949 | jpn league cup 2026, jpn league cup 2025, idn cup | 否 |
| 103 | `pvrn` | 未在规则 XML 声明 | — | — | 948 | 中国足协杯 / Chinese FA Cup, jpn cup 2025, rsa fa cup | 否 |
| 104 | `styr` | 未在规则 XML 声明 | — | — | 939 | 中国足球协会超级联赛 / CSL（16 teams）, chn first relegation playoff, jpn rules | 否 |
| 105 | `ttac` | 未在规则 XML 声明 | — | — | 933 | chn u20, chn u23, hon u18 | 否 |
| 106 | `t001` | 1 | 1 | integer | 862 | eng champ, eng league one, eng league two | 是 |
| 107 | `t002` | 2 | 2 | integer | 862 | eng champ, eng league one, eng league two | 是 |
| 108 | `t003` | 3 | 3 | integer | 862 | eng champ, eng league one, eng league two | 是 |
| 109 | `t004` | 4 | 4 | integer | 862 | eng champ, eng league one, eng league two | 是 |
| 110 | `CCin` | 未在规则 XML 声明 | — | — | 853 | start dates, start dates fmt, start dates fmm | 否 |
| 111 | `lcrl` | 未在规则 XML 声明 | — | — | 841 | jpn cup, jpn cup 2025, por u19 2 | 否 |
| 112 | `vlgr` | 未在规则 XML 声明 | — | — | 809 | 中国足协杯 / Chinese FA Cup, idn cup, aus nsl 12 teams | 否 |
| 113 | `stad` | 球场 | Stadium | database_record_uniq… | 806 | hon u18 prem championship, hon u18, hon u18 prem challenge | 是 |
| 114 | `nati` | 国家 | Nation | database_record_uniq… | 796 | aus ffa cup, egy comps, egy reserve comps | 是 |
| 115 | `FBkt` | 未在规则 XML 声明 | — | — | 792 | eng comps, bel comps, esp comps | 否 |
| 116 | `bkdw` | 未在规则 XML 声明 | — | — | 786 | bel first compat, bel first no relegation, bul rules | 否 |
| 117 | `t005` | 5 | 5 | integer | 781 | eng champ, eng league one, eng league two | 是 |
| 118 | `t006` | 6 | 6 | integer | 781 | eng champ, eng league one, eng league two | 是 |
| 119 | `atin` | 未在规则 XML 声明 | — | — | 764 | jpn league cup 2026, jpn league cup 2025, jpn second third 2026 specia… | 否 |
| 120 | `spld` | 未在规则 XML 声明 | — | — | 764 | eng champ, ita a, 英格兰超级联赛 / Premier League | 否 |
| 121 | `t007` | 7 | 7 | integer | 759 | eng champ, eng league one, eng league two | 是 |
| 122 | `t008` | 8 | 8 | integer | 759 | eng champ, eng league one, eng league two | 是 |
| 123 | `hcti` | 未在规则 XML 声明 | — | — | 738 | jpn league cup 2026, jpn league cup 2025, jpn second third 2026 specia… | 否 |
| 124 | `qtsd` | 未在规则 XML 声明 | — | — | 738 | asi challenge league, 南美解放者杯 / Copa Libertadores, asi champions league | 否 |
| 125 | `dat2` | 未在规则 XML 声明 | — | — | 737 | jpn league cup 2025, jpn league cup 2026, idn cup | 否 |
| 126 | `blpm` | 未在规则 XML 声明 | — | — | 736 | rsa prem, hon prem, hon prem 11 teams | 否 |
| 127 | `ddsd` | 未在规则 XML 声明 | — | — | 735 | jpn league cup 2025, jpn league cup 2026, egy fa cup | 否 |
| 128 | `spdO` | 未在规则 XML 声明 | — | — | 707 | eng champ, eng league one, eng league two | 否 |
| 129 | `t009` | 9 | 9 | integer | 700 | eng champ, eng league one, eng league two | 是 |
| 130 | `t010` | 10 | 10 | integer | 700 | eng champ, eng league one, eng league two | 是 |
| 131 | `TiTu` | 未在规则 XML 声明 | — | — | 699 | bul rules, bul a, bul a no euro playoff | 否 |
| 132 | `fsdi` | 未在规则 XML 声明 | — | — | 688 | kor k league challenge, kor k league challenge 17, kor k league challe… | 否 |
| 133 | `name` | 描述 | Description | string | 685 | kor rules, chn rules, hon rules | 是 |
| 134 | `t011` | 11 | 11 | integer | 682 | eng champ, eng league one, eng league two | 是 |
| 135 | `t012` | 12 | 12 | integer | 682 | eng champ, eng league one, eng league two | 是 |
| 136 | `ignt` | 未在规则 XML 声明 | — | — | 672 | jpn league cup 2025, jpn league cup 2026, 南美解放者杯 / Copa Libertadores | 否 |
| 137 | `hlct` | 未在规则 XML 声明 | — | — | 664 | jpn league cup 2026, jpn second third 2026 special, jpn league cup 202… | 否 |
| 138 | `hlti` | 未在规则 XML 声明 | — | — | 664 | jpn league cup 2026, jpn second third 2026 special, jpn league cup 202… | 否 |
| 139 | `city` | 城市至使用作为边界 | City To Use As Boundary | database_record_uniq… | 640 | fin cup 2020, oce professional league, eng nat u18 all | 是 |
| 140 | `iEsT` | 未在规则 XML 声明 | — | — | 639 | kor k league classic 12, hon u18 prem championship, hon champions cup | 否 |
| 141 | `alct` | 未在规则 XML 声明 | — | — | 638 | jpn second third 2026 special, jpn league cup 2026, jpn league cup 202… | 否 |
| 142 | `alti` | 未在规则 XML 声明 | — | — | 638 | jpn second third 2026 special, jpn league cup 2026, jpn league cup 202… | 否 |
| 143 | `idts` | 未在规则 XML 声明 | — | — | 635 | wmn inter u20 asia nations, wmn eng leag cup, isr national toto cup | 否 |
| 144 | `sqsr` | 未在规则 XML 声明 | — | — | 634 | chn rules, kor rules, asi | 否 |
| 145 | `fRlv` | 未在规则 XML 声明 | — | — | 610 | jpn second third 2026 special, jpn first 2026 special, ksa premier | 否 |
| 146 | `nssn` | 未在规则 XML 声明 | — | — | 604 | bul a, jpn third 2026, bul a no euro playoff | 否 |
| 147 | `t013` | 13 | 13 | integer | 602 | eng champ, eng league one, eng league two | 是 |
| 148 | `t014` | 14 | 14 | integer | 602 | eng champ, eng league one, eng league two | 是 |
| 149 | `t015` | 15 | 15 | integer | 602 | eng champ, eng league one, eng league two | 是 |
| 150 | `t016` | 16 | 16 | integer | 602 | eng champ, eng league one, eng league two | 是 |
| 151 | `bnsc` | 未在规则 XML 声明 | — | — | 594 | aus rules, jpn rules, kor rules | 否 |
| 152 | `spst` | 未在规则 XML 声明 | — | — | 591 | hon u18 prem championship, hon u18, hon u18 prem challenge | 否 |
| 153 | `ind1` | 未在规则 XML 声明 | — | — | 577 | idn piala presiden cup, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 154 | `sths` | 未在规则 XML 声明 | — | — | 568 | kor reserve, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 155 | `gmsb` | 未在规则 XML 声明 | — | — | 564 | kor rules, ksa rules, aus rules | 否 |
| 156 | `t017` | 17 | 17 | integer | 553 | eng champ, eng league one, eng league two | 是 |
| 157 | `t018` | 18 | 18 | integer | 553 | eng champ, eng league one, eng league two | 是 |
| 158 | `qurl` | 未在规则 XML 声明 | — | — | 552 | idn piala presiden cup, idn league two, idn u18 league one | 否 |
| 159 | `bktm` | 未在规则 XML 声明 | — | — | 526 | aut prem no euro playoff, ned prm euro teams, ned prm | 否 |
| 160 | `nwdt` | 未在规则 XML 声明 | — | — | 523 | kor fa cup 2025, bul cup, bul a | 否 |
| 161 | `mxpl` | 未在规则 XML 声明 | — | — | 503 | hon u18 prem challenge, hon u18 prem championship, idn league two | 否 |
| 162 | `nrdw` | 未在规则 XML 声明 | — | — | 503 | asi champions league 2, 女足欧洲冠军联赛 / Women's Champions League（new format… | 否 |
| 163 | `wnpz` | 未在规则 XML 声明 | — | — | 500 | jpn cup, idn cup, idn piala presiden cup | 否 |
| 164 | `CrTm` | 未在规则 XML 声明 | — | — | 499 | wmn inter u19 euro champ, eng u21 international cup, eng u21 premier c… | 否 |
| 165 | `sfar` | 未在规则 XML 声明 | — | — | 495 | kor k league classic 12, aus nsl 12 teams, aus nsl 13 teams | 否 |
| 166 | `pots` | Pts[(积分)] | Pts[(points)] | integer | 493 | 女足欧洲冠军联赛 / Women's Champions League（new format）, eur conference cup 20… | 是 |
| 167 | `relr` | 未在规则 XML 声明 | — | — | 492 | hon u18 prem championship, egy prem, egy prem 2025 | 否 |
| 168 | `nrdl` | 未在规则 XML 声明 | — | — | 488 | asi champions league 2, 女足欧洲冠军联赛 / Women's Champions League（new format… | 否 |
| 169 | `t019` | 19 | 19 | integer | 474 | eng champ, eng league one, eng league two | 是 |
| 170 | `fate` | 联赛去向 | League Fate | enum | 470 | bel first compat, kor k league classic 12, bel first no relegation | 是 |
| 171 | `t020` | 20 | 20 | integer | 469 | eng champ, eng league one, eng league two | 是 |
| 172 | `quty` | 未在规则 XML 声明 | — | — | 465 | nam central american cup, nam caribbean club championship 2023, nam le… | 否 |
| 173 | `mnpl` | 未在规则 XML 声明 | — | — | 456 | hon u18 prem challenge, hon u18 prem championship, idn league two | 否 |
| 174 | `t021` | 21 | 21 | integer | 440 | eng champ, eng league one, eng league two | 是 |
| 175 | `fxor` | 未在规则 XML 声明 | — | — | 434 | kor k league classic 12, idn league cup, idn league two | 否 |
| 176 | `iqum` | 未在规则 XML 声明 | — | — | 434 | aus nsl 12 teams, aus nsl 13 teams, ind u18 nfl | 否 |
| 177 | `cnic` | 未在规则 XML 声明 | — | — | 431 | start dates, start dates fmt, start dates fmm | 否 |
| 178 | `lspz` | 未在规则 XML 声明 | — | — | 431 | rsa fa cup, rsa ko cup, aus ffa cup | 否 |
| 179 | `sed1` | 未在规则 XML 声明 | — | — | 428 | asi champions league, sam sud cup, eur conference cup 2024 | 否 |
| 180 | `sed2` | 未在规则 XML 声明 | — | — | 428 | asi champions league, sam sud cup, eur conference cup 2024 | 否 |
| 181 | `t022` | 22 | 22 | integer | 428 | eng champ, eng league one, eng league two | 是 |
| 182 | `t023` | 23 | 23 | integer | 416 | eng champ, eng league one, eng league two | 是 |
| 183 | `t024` | 24 | 24 | integer | 409 | eng champ, eng league one, eng league two | 是 |
| 184 | `lgrl` | 未在规则 XML 声明 | — | — | 405 | kor k league classic 12, idn league two, egy prem 2025 | 否 |
| 185 | `tcpf` | 未在规则 XML 声明 | — | — | 404 | hon rules, chn rules, kor rules | 否 |
| 186 | `usqn` | 未在规则 XML 声明 | — | — | 404 | chn rules, kor rules, hon rules | 否 |
| 187 | `frty` | 未在规则 XML 声明 | — | — | 395 | wmn fra leag cup, wmn eng leag cup, ita c | 否 |
| 188 | `ngrt` | 未在规则 XML 声明 | — | — | 390 | jpn league cup 2025, jpn league cup 2026, ind u18 nfl | 否 |
| 189 | `brpd` | 未在规则 XML 声明 | — | — | 389 | rsa first, rsa prem, rsa reserves diski | 否 |
| 190 | `Bktm` | Backup球队 | Backup Teams | boolean | 384 | cze comps, bel comps, esp comps | 是 |
| 191 | `osti` | 未在规则 XML 声明 | — | — | 374 | eng u21 premier, asi champions league, asi champions league 2 | 否 |
| 192 | `gnty` | 未在规则 XML 声明 | — | — | 372 | jpn league cup 2025, jpn league cup 2026, chn u20 | 否 |
| 193 | `gpdt` | 未在规则 XML 声明 | — | — | 372 | jpn league cup 2025, jpn league cup 2026, chn u20 | 否 |
| 194 | `grrl` | 未在规则 XML 声明 | — | — | 372 | jpn league cup 2025, jpn league cup 2026, chn u20 | 否 |
| 195 | `ngps` | 未在规则 XML 声明 | — | — | 372 | jpn league cup 2025, jpn league cup 2026, chn u20 | 否 |
| 196 | `enyr` | 未在规则 XML 声明 | — | — | 354 | 中国足球协会超级联赛 / CSL（16 teams）, chn first relegation playoff, sin league 9… | 否 |
| 197 | `jcom` | 未在规则 XML 声明 | — | — | 352 | kor k league classic 12, blr highest 2020 15 teams, bel first compat | 否 |
| 198 | `dtfl` | 未在规则 XML 声明 | — | — | 350 | ksa u21, 南美解放者杯 / Copa Libertadores, eng league two | 否 |
| 199 | `bsyr` | 未在规则 XML 声明 | — | — | 338 | rsa first, rsa prem, rsa fa cup | 否 |
| 200 | `exlg` | 未在规则 XML 声明 | — | — | 334 | rsa first, rsa prem, idn league two | 否 |

## 4. 联赛制作专题速查

### 4.1 通用

共 3533 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 阶段与分组 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 阶段与分组 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 阶段与分组 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 2. `dyow` | 日的周 | Day Of Week | day_of_week | 规则验证测试 | 17837 | Top200 |
| 3. `year` | 年份 | Year | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | Invalid年份 | Invalid Year | integer | 洲际资格体系 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |

### 4.2 男女足规则

共 6 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 262. `PLgn` | 球员性别 | Player Gender | enum | 洲际资格体系 | 179 |  |
| 262. `PLgn` | 球员性别 | Player Gender | enum | 阶段与分组 | 179 |  |
| 262. `PLgn` | 球员性别 | Player Gender | enum | 阶段与分组 | 179 |  |
| 262. `PLgn` | 性别 | Gender | enum | 参赛队选取 | 179 |  |
| 262. `PLgn` | 球员性别 | Player Gender | enum | 规则验证测试 | 179 |  |
| `TFpg` | 球员性别 | Player Gender | enum | 规则验证测试 | — |  |

### 4.3 赛程与奖金

共 748 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 1. `comp` | 赛程名称 | Fixture Name | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 基准年份 | Base Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 特殊日期年份 | Special Date Year | integer | 杯赛轮次与晋级 | 17613 | Top200 |
| 3. `year` | 特殊日期年份 | Special Date Year | integer | 赛程与日期规则 | 17613 | Top200 |
| 3. `year` | 基准年份 | Base Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份至处理首更新 | Year To Process First Update | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | enum | 转会与租借规则 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | enum | 转会与租借规则 | 17613 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 联赛积分与升降级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 联赛积分与升降级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 比赛时间 | Match Time | time | 阶段与分组 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 阶段与分组 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 阶段与分组 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 阶段与分组 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 阶段与分组 | 12311 | Top200 |
| 29. `date` | 日期 | Date | date | 杯赛轮次与晋级 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 杯赛轮次与晋级 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 杯赛轮次与晋级 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 赛程与日期规则 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 杯赛轮次与晋级 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 选秀日期 | Draft Date | date_fields | 合同与选秀 | 3674 | Top200 |
| 29. `date` | 新日期 | New Date | date_fields | 阶段与分组 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date_fields | 阶段与分组 | 3674 | Top200 |

### 4.4 洲际名额与资格

共 182 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 3. `year` | 年份偏移 | Year Offset | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | integer | 杯赛轮次与晋级 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | integer | 联赛积分与升降级 | 17613 | Top200 |
| 5. `type` | 资格排序类型 | Qualification Sort Type | enum | 洲际资格体系 | 16873 | Top200 |
| 15. `team` | 合格球队 | Qualified Teams | integer | 规则验证测试 | 9239 | Top200 |
| 28. `indx` | XML资格规则索引 | XML Qualification Rule Index | integer | 规则验证测试 | 3889 | Top200 |
| 480. `ettp` | 新顶级名次 | New Top Position | integer | 阶段与分组 | 31 |  |
| 482. `nCcP` | 数量的洲际杯赛名额至检查 | Number Of Continental Cup Places To Check | integer | 阶段与分组 | 31 |  |
| 490. `etbp` | 新底部名次 | New Bottom Position | integer | 阶段与分组 | 29 |  |
| 607. `ecCp` | 洲际杯赛名额 | Continental Cup Places | list | 阶段与分组 | 12 |  |
| 949. `AcQf` | 洲际杯赛资格分配资金 | Continental Cup Qualification Allocation Money | cash | 阶段与分组 | 1 |  |
| 956. `CSuA` | 洲际支持金额 | Continental Support Amount | cash | 阶段与分组 | 1 |  |
| `Cncq` | 洲际杯赛球队 | Continental Cup Teams | integer | 规则验证测试 | — |  |
| `ECCt` | 洲际杯赛球队 | Continental Cup Teams | list | 规则验证测试 | — |  |
| `ETcy` | 当前年份Coefficient总计 | Current Year Coefficient Total | real | 规则验证测试 | — |  |
| `ETny` | 下一年份Coefficient总计 | Next Year Coefficient Total | real | 规则验证测试 | — |  |
| `ETqu` | 合格球队 | Qualified Teams | record | 规则验证测试 | — |  |
| `ETqu` | 合格球队 | Qualified Teams | list | 规则验证测试 | — |  |
| `Eccn` | 国家资格系统 | Nation Qualification Systems | list | 规则验证测试 | — |  |
| `Eeun` | 强制数量的洲际杯赛名额-国家 | Force Number Of Continental Cup Places - Nation | database_record_unique_i… | 规则验证测试 | — |  |
| `Eeup` | 强制数量的洲际杯赛名额-名额 | Force Number Of Continental Cup Places - Places | integer | 规则验证测试 | — |  |
| `add_extra_place_if_league_team_already_q…` | 添加额外名额如联赛球队Already合格 | Add Extra Place If League Team Already Qualified | boolean | 洲际资格体系 | — |  |
| `all_qualified_teams_play` | 全部合格球队比赛在…中赛事 | All Qualified Teams Play In Competition | boolean | 阶段与分组 | — |  |
| `all_qualified_teams_play` | 全部合格球队比赛在…中赛事 | All Qualified Teams Play In Competition | boolean | 联赛积分与升降级 | — |  |
| `all_qualified_teams_play` | 全部合格球队比赛在…中赛事 | All Qualified Teams Play In Competition | boolean | 参赛队选取 | — |  |
| `all_qualified_teams_play` | 获得合格球队 | Get Qualified Teams | boolean | 阶段与分组 | — |  |
| `alternative_rules` | 替代资格规则 | Alternative Qualification Rules | list | 阶段与分组 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `ccql` | 洲际杯赛资格 | Continental Cup Qualification | string | 规则验证测试 | — |  |
| `ccql` | 洲际杯赛资格 | Continental Cup Qualification | string | 规则验证测试 | — |  |
| `ccql` | 洲际杯赛资格 | Continental Cup Qualification | string | 规则验证测试 | — |  |
| `ccql` | 洲际杯赛资格 | Continental Cup Qualification | string | 规则验证测试 | — |  |
| `ccql` | 洲际杯赛资格 | Continental Cup Qualification | string | 规则验证测试 | — |  |
| `check_cont_cup` | 检查洲际杯赛名次 | Check Continental Cup Positions | boolean | 联赛积分与升降级 | — |  |
| `clear_current_list_of_qualified_teams` | 清除当前列表的合格球队 | Clear current list of qualified teams | boolean | 阶段与分组 | — |  |
| `cncp` | 洲际杯赛 | Continental Cup | string | 规则验证测试 | — |  |

### 4.5 外援注册与U23

共 65 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 801. `mMQp` | 最大数量的Marquee球员 | Max Number of Marquee Players | integer | 阶段与分组 | 4 |  |
| 818. `sSCw` | 最低薪资的Scholarship已签约球员 | Minimum Wage Of Scholarship Contracted Players | integer | 阶段与分组 | 4 |  |
| `bosman_number_days_selling_abroad` | 合同到期前多少天可签预合同（球员出国） | Days Before Contract Expiry For Pre-Contracts (Players Movin… | integer | 转会与租借规则 | — |  |
| `condition_param` | 条件参数 | Condition Parameter | integer | 转会与租借规则 | — |  |
| `foreign_per_player_check` | 是否按每名球员计算 | Is This Per Player? | boolean | 转会与租借规则 | — |  |
| `foreign_trialists_can_play_in_competitiv…` | 外籍试训球员可参加比赛 | Foreign Trialists Can Play In Fixtures | boolean | 赛程与日期规则 | — |  |
| `index_1` | 奖金规则中的外籍球员注册上限 | Maximum Foreign Players Registration for Bonus | integer | 阶段与分组 | — |  |
| `index_1` | 奖金规则中的外籍球员注册上限 | Maximum Foreign Players Registration for Bonus | integer | 阶段与分组 | — |  |
| `league_registrations_apply_to_these_fixt…` | 联赛'注册应用至这些赛程规则 | League Registrations Apply To These Fixture Rules | boolean | 赛程与日期规则 | — |  |
| `max_foreign_players` | 外籍球员上限 | Maximum Players | integer | 转会与租借规则 | — |  |
| `min_foreign_players` | 外籍球员下限 | Minimum Players | integer | 转会与租借规则 | — |  |
| `multiple_foreign_player_signings_transfe…` | 外籍球员费用 | Foreign Player Fees | list | 转会与租借规则 | — |  |
| `national_player_minutes_age_limit` | 本国球员出场分钟年龄界限 | National Player Minutes Age Limit | integer | 阶段与分组 | — |  |
| `national_player_minutes_over_age_weight` | 成年组出场分钟权重 | Over-Age Minutes Weight | integer | 阶段与分组 | — |  |
| `national_player_minutes_tv_money` | 国家球员分钟奖金池 | National Player Minutes Pot | cash | 阶段与分组 | — |  |
| `national_player_minutes_under_age_weight` | 青年组出场分钟权重 | Under-Age Minutes Weight | integer | 阶段与分组 | — |  |
| `national_players_selected_in_match_squad` | 本国球员入选比赛阵容奖金 | National Players Match Squad Selection Money | record | 阶段与分组 | — |  |
| `new_foreigner_fee` | 外籍球员签约费 | Fee For Signing Foreigner | cash | 转会与租借规则 | — |  |
| `new_foreigner_fee` | 外籍球员签约费 | Fee For Signing Foreigner | cash | 转会与租借规则 | — |  |
| `non_foreign_player_wage_cap_percentage` | 国内球员薪资上限百分比 | Domestic Player Wage Cap Percentage | integer | 赛程与日期规则 | — |  |
| `number_national_players` | 最小数量的国家球员 | Min Number of National Players | integer | 阶段与分组 | — |  |
| `number_national_players` | 必需国家球员在…中比赛阵容 | Required National Players In Match Squad | integer | 阶段与分组 | — |  |
| `portuguese_with_b_team_no_u23_team` | 葡萄牙俱乐部带占位符球队(无占位符（%number）23球队) | Portuguese Club with B Teams (Without U23 Team) | boolean | 注册阵容与外援U23 | — |  |
| `portuguese_with_no_b_and_u23_team` | 葡萄牙俱乐部带无占位符or占位符（%number）23球队 | Portuguese Club with no B or U23 Team | boolean | 注册阵容与外援U23 | — |  |
| `portuguese_with_u23_team` | 葡萄牙俱乐部带占位符（%number）23球队(无占位符球队) | Portuguese Club with U23 Team (Without B Teams) | boolean | 注册阵容与外援U23 | — |  |
| `prize_money` | 外籍球员注册奖金 | Foreign Player Registration Bonus | cash | 阶段与分组 | — |  |
| `prize_money` | 外籍球员注册奖金 | Foreign Player Registration Bonus | cash | 阶段与分组 | — |  |
| `remove_if_no_valid_squad_selection_rules` | Remove阵容注册如无有效阵容选择规则 | Remove Squad Registration If No Valid Squad Selection Rules | boolean | 赛程与日期规则 | — |  |
| `set_squad_numbers_start_date` | 阵容注册初始开始日期 | Squad Registration Initial Start Date | record | 赛程与日期规则 | — |  |
| `squad_number_flags` | 注册选项 | Registration options | multiple_enum | 赛程与日期规则 | — |  |
| `squad_number_flags` | 出的窗口注册选项 | Out of Window Registration options | multiple_enum | 赛程与日期规则 | — |  |
| `squad_number_flags` | 注册选项 | Registration options | multiple_enum | 赛程与日期规则 | — |  |
| `squad_number_registration_periods` | 阵容注册'期间 | Squad Registration Periods | record | 赛程与日期规则 | — |  |
| `squad_numbers_date_range` | 阵容注册日期范围 | Squad registration date range | list | 赛程与日期规则 | — |  |
| `squad_numbers_date_range_end_date` | 结束日期 | End Date | date_fields | 赛程与日期规则 | — |  |
| `squad_numbers_date_range_start_date` | 开始日期 | Start Date | date_fields | 赛程与日期规则 | — |  |
| `squad_numbers_date_ranges_for_transfer_w…` | 添加阵容注册日期'范围用于转会'窗口 | Add squad registration dates ranges for transfer windows | integer | 赛程与日期规则 | — |  |
| `squad_numbers_start_date_auto` | 使用自动阵容注册开始日期 | Use auto squad registration start date | record | 赛程与日期规则 | — |  |
| `squad_numbers_start_date_date` | 开始日期 | Start Date | date_fields | 赛程与日期规则 | — |  |
| `squad_numbers_start_date_flags` | 注册选项 | Registration options | multiple_enum | 赛程与日期规则 | — |  |

### 4.6 升降级与附加赛

共 169 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 950. `AmaO` | 外部附加赛分配资金 | Outside Playoffs Allocation Money | cash | 阶段与分组 | 1 |  |
| `IlPr` | 升级/降级 | Promotion/Relegation | list | 规则验证测试 | — |  |
| `b_teams_cannot_be_promoted` | 占位符/预备球队不可为升级 | B/Reserve Teams cannot be promoted | boolean | 联赛积分与升降级 | — |  |
| `b_teams_cannot_be_promoted_if_main_team_…` | 占位符/预备球队非升级如主要球队在…之内2联赛级别等级以上 | B/Reserve Teams not promoted if main team within 2 division … | boolean | 联赛积分与升降级 | — |  |
| `block_lower_division_teams_for_promotion` | 球队That不可为升级来自较低级别联赛级别 | Teams That Cannot Be Promoted From Lower Division | list | 阶段与分组 | — |  |
| `bottom_playoff` | 降级附加赛 | Relegation Playoff | record | 联赛积分与升降级 | — |  |
| `bottom_playoff` | 降级附加赛 | Relegation Playoff | record | 联赛积分与升降级 | — |  |
| `bottom_playoff` | 降级附加赛 | Relegation Playoff | record | 联赛积分与升降级 | — |  |
| `bottom_playoff` | 底部附加赛规则 | Bottom Playoff Rules | record | 联赛积分与升降级 | — |  |
| `bottom_playoff` | 新底部附加赛名额 | New Bottom Playoff Places | integer | 联赛积分与升降级 | — |  |
| `bottom_playoff_fate_place_ranking` | 底部附加赛名额排名 | Bottom Playoff Place Rankings | record | 阶段与分组 | — |  |
| `bottom_playoff_fate_place_ranking` | 底部附加赛名额排名 | Bottom Playoff Place Rankings | record | 阶段与分组 | — |  |
| `bottom_position` | 末国家 | Last Nation | integer | 洲际资格体系 | — |  |
| `bottom_position` | 较低级别名次 | Lower Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 较低级别名次 | Lower Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 末球队偏移来自底部 | Last Team Offset From Bottom | integer | 阶段与分组 | — |  |
| `bottom_position` | 较低级别名次 | Lower Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 较低级别名次 | Lower Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 较低级别名次 | Lower Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次偏移 | Bottom Position Offset | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 位置 | Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 结束索引 | End Index | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 联赛积分与升降级 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 阶段与分组 | — |  |
| `bottom_position` | 结束索引 | End Index | integer | 参赛队选取 | — |  |
| `bottom_position` | 结束索引 | End Index | integer | 参赛队选取 | — |  |

### 4.7 转会窗

共 72 条声明；下表按官方频次取前 40 条。完整清单见 `module` 子命令与机读 JSON。

| 字段码 | 中文 | 官方英文 | 类型 | 模块 | 官方频次 | 标签 |
|---|---|---|---|---|---|---|
| 5. `type` | 类型 | Type | enum | 转会与租借规则 | 16873 | Top200 |
| 23. `cash` | 费用 | Fee | cash | 转会与租借规则 | 4735 | Top200 |
| 791. `ftww` | 最低薪资的完整时间已签约球员 | Minimum Wage Of Full Time Contracted Players | integer | 阶段与分组 | 4 |  |
| 818. `sSCw` | 最低薪资的Scholarship已签约球员 | Minimum Wage Of Scholarship Contracted Players | integer | 阶段与分组 | 4 |  |
| `EDlp` | 租借球员 | Loan Players | database_record_list | 规则验证测试 | — |  |
| `EDlr` | 购买球队租借规则 | Buying Team Loan Rules | list | 规则验证测试 | — |  |
| `Elpe` | 租借球员错误 | Loan Player Error | string | 规则验证测试 | — |  |
| `Estr` | 出售球队租借规则 | Selling Team Loan Rules | list | 规则验证测试 | — |  |
| `Exdt` | 租借到期日期 | Loan Expiry Date | enum | 规则验证测试 | — |  |
| `agps` | 百分比的转会美国大联盟采取-AcademyGraduates与预备合同 | Percentage of transfer MLS takes - Academy Graduates and Res… | integer | 阶段与分组 | — |  |
| `allow_transfer_window_closure_on_saturda…` | 允许转会窗口至close…上一Saturday | Allow transfer window to close on a Saturday | boolean | 阶段与分组 | — |  |
| `allow_transfer_window_closure_on_sunday` | 允许转会窗口至close…上一Sunday | Allow transfer window to close on a Sunday | boolean | 阶段与分组 | — |  |
| `alternative_contract_end_month` | 替代合同到期月 | Alternative Contract Expiry Month | month | 转会与租借规则 | — |  |
| `alternative_contract_end_month_end_year` | 替代合同到期月-结束年份 | Alternative Contract Expiry Month - End Year | integer | 转会与租借规则 | — |  |
| `b_team_fee_paid_to_other_clubs` | 占位符球队Charge至为DividedAmongst其他俱乐部 | B Team Charge To Be Divided Amongst Other Clubs | cash | 阶段与分组 | — |  |
| `bdps` | 百分比的转会美国大联盟采取-Bought下指定球员 | Percentage of transfer MLS takes - Bought Down Designated Pl… | integer | 阶段与分组 | — |  |
| `bosman_number_days` | 数量的天数之前合同到期用于Pre-Contracts | Number Of Days Before Contract Expiry For Pre-Contracts | integer | 阶段与分组 | — |  |
| `bosman_number_days` | 数量的天数之前合同到期用于Pre-Contracts | Number Of Days Before Contract Expiry For Pre-Contracts | integer | 转会与租借规则 | — |  |
| `bosman_number_days_same_nation_player` | 天数之前合同到期用于Pre-Contracts(国内球员) | Days Before Contract Expiry For Pre-Contracts (Domestic Play… | integer | 转会与租借规则 | — |  |
| `bosman_number_days_selling_abroad` | 合同到期前多少天可签预合同（球员出国） | Days Before Contract Expiry For Pre-Contracts (Players Movin… | integer | 转会与租借规则 | — |  |
| `c_team_fee_paid_to_other_clubs` | C球队Charge至为DividedAmongst其他俱乐部 | C Team Charge To Be Divided Amongst Other Clubs | cash | 阶段与分组 | — |  |
| `condition_param` | 条件参数 | Condition Parameter | integer | 转会与租借规则 | — |  |
| `contract_durations` | 合同'时长 | Contract Durations | list | 合同与选秀 | — |  |
| `contract_durations_players_effected_age` | 年龄 | Age | integer | 合同与选秀 | — |  |
| `contract_durations_players_effected_type` | 球员Affected | Players Affected | enum | 合同与选秀 | — |  |
| `contract_durations_players_effected_wage` | 工资 | Wage | cash | 合同与选秀 | — |  |
| `contract_expiry_type` | Expired合同类型 | Expired Contract Type | enum | 合同与选秀 | — |  |
| `contract_renewal` | Existing球员 | Existing Players | record | 阶段与分组 | — |  |
| `contract_renewal` | 合同续约 | Contract Renewal | record | 阶段与分组 | — |  |
| `contract_renewal_period_for_youth` | 合同续约期间用于青年补偿金 | Contract Renewal Period For Youth Compensation | enum | 转会与租借规则 | — |  |
| `contract_rules` | 合同规则 | Contract Rules | record | 合同与选秀 | — |  |
| `developmental_contract_max_age` | Developmental合同最高年龄 | Developmental Contract Maximum Age | integer | 转会与租借规则 | — |  |
| `disable_min_release_fee_rules` | 禁用最低解约条款 | Disable Minimum Release Clauses | boolean | 转会与租借规则 | — |  |
| `expiry_dates` | 租借时长 | Loan Duration | enum | 阶段与分组 | — |  |
| `full_contract_min_age` | 完整合同最小年龄 | Full Contract Min Age | integer | 阶段与分组 | — |  |
| `full_contract_min_age` | 完整合同最低年龄 | Full Contract Minimum Age | integer | 转会与租借规则 | — |  |
| `loan_conditions` | '状况 | Conditions | list | 转会与租借规则 | — |  |
| `loan_contract_end_month` | 租借合同到期月 | Loan Contract Expiry Month | month | 转会与租借规则 | — |  |
| `loan_effects` | Effects | Effects | list | 转会与租借规则 | — |  |
| `loan_players_can_be_recalled` | 租借球员可为召回按自己的俱乐部? | Loan Players Can Be Recalled By Own Club? | enum | 转会与租借规则 | — |  |

## 5. 模块字段索引

### 5.3 联赛积分与升降级（517 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 3. `year` | 年份 | Year | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | integer | 联赛积分与升降级 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | integer | 联赛积分与升降级 | 17613 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | Exceptions | Exceptions | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | Exceptions | Exceptions | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 联赛积分与升降级 | 16873 | Top200 |
| 5. `type` | Method至转会Standings | Method to Transfer Standings | enum | 联赛积分与升降级 | 16873 | Top200 |
| 9. `time` | 时间 | Time | time | 联赛积分与升降级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 联赛积分与升降级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 联赛积分与升降级 | 12311 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 联赛积分与升降级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 联赛积分与升降级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 联赛积分与升降级 | 9239 | Top200 |
| 15. `team` | 位置 | Position | integer | 联赛积分与升降级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 联赛积分与升降级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 联赛积分与升降级 | 9239 | Top200 |

> 其余 487 条请用 `module 联赛积分与升降级` 或 JSON 的 `fields[].module` 过滤。

### 5.4 杯赛轮次与晋级（398 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 3. `year` | 年份偏移 | Year Offset | integer | 杯赛轮次与晋级 | 17613 | Top200 |
| 3. `year` | 特殊日期年份 | Special Date Year | integer | 杯赛轮次与晋级 | 17613 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 城市边界类型 | City Boundary Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 杯赛轮次与晋级 | 16873 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 杯赛轮次与晋级 | 12311 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 杯赛轮次与晋级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 杯赛轮次与晋级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 杯赛轮次与晋级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 杯赛轮次与晋级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | enum | 杯赛轮次与晋级 | 9239 | Top200 |
| 15. `team` | 球队 | Team | enum | 杯赛轮次与晋级 | 9239 | Top200 |

> 其余 368 条请用 `module 杯赛轮次与晋级` 或 JSON 的 `fields[].module` 过滤。

### 5.5 赛程与日期规则（309 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 3. `year` | 年份 | Year | integer | 赛程与日期规则 | 17613 | Top200 |
| 3. `year` | 特殊日期年份 | Special Date Year | integer | 赛程与日期规则 | 17613 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 球员类型 | Player Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 赛程与日期规则 | 16873 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 9. `time` | 时间 | Time | time | 赛程与日期规则 | 12311 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 赛程与日期规则 | 9239 | Top200 |
| 23. `cash` | 工资 | Wage | cash | 赛程与日期规则 | 4735 | Top200 |
| 23. `cash` | 现金 | Cash | cash | 赛程与日期规则 | 4735 | Top200 |
| 23. `cash` | 现金 | Cash | cash | 赛程与日期规则 | 4735 | Top200 |
| 23. `cash` | 资金至Share之间俱乐部 | Money To Share Between Clubs | cash | 赛程与日期规则 | 4735 | Top200 |
| 23. `cash` | 良好-金额 | Fine - Amount | cash | 赛程与日期规则 | 4735 | Top200 |
| 29. `date` | 日期 | Date | date | 赛程与日期规则 | 3674 | Top200 |
| 29. `date` | 日期 | Date | date_fields | 赛程与日期规则 | 3674 | Top200 |
| 29. `date` | 日期至调试 | Date To Debug | date | 赛程与日期规则 | 3674 | Top200 |
| 133. `name` | 描述 | Description | string | 赛程与日期规则 | 685 | Top200 |
| 239. `text` | 描述 | Description | string | 赛程与日期规则 | 224 |  |
| 720. `fxdt` | 日期 | Date | fixture_date | 赛程与日期规则 | 6 |  |

> 其余 279 条请用 `module 赛程与日期规则` 或 JSON 的 `fields[].module` 过滤。

### 5.6 转会与租借规则（153 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 3. `year` | 年份偏移 | Year Offset | enum | 转会与租借规则 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | enum | 转会与租借规则 | 17613 | Top200 |
| 5. `type` | 类型 | Type | enum | 转会与租借规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 转会与租借规则 | 16873 | Top200 |
| 5. `type` | 球员类型 | Player Type | enum | 转会与租借规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 转会与租借规则 | 16873 | Top200 |
| 5. `type` | 教练属性'队徽 | Coaching Badges | enum | 转会与租借规则 | 16873 | Top200 |
| 5. `type` | 规则 | Rule | multiple_enum | 转会与租借规则 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 转会与租借规则 | 16873 | Top200 |
| 9. `time` | 天数 | Days | integer | 转会与租借规则 | 12311 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 转会与租借规则 | 9239 | Top200 |
| 23. `cash` | 最高薪资 | Maximum Wage | cash | 转会与租借规则 | 4735 | Top200 |
| 23. `cash` | 费用 | Fee | cash | 转会与租借规则 | 4735 | Top200 |
| 23. `cash` | 工资 | Wage | cash | 转会与租借规则 | 4735 | Top200 |
| 593. `tea2` | Exempt球队 | Exempt Team | database_record_unique_i… | 转会与租借规则 | 14 |  |
| `age_check_date` | 年龄检查日期 | Age Check Date | record | 转会与租借规则 | — |  |
| `age_check_date_senior_matches` | 年龄检查日期用于成年比赛 | Age Check Date For Senior Matches | record | 转会与租借规则 | — |  |
| `alternative_contract_end_month` | 替代合同到期月 | Alternative Contract Expiry Month | month | 转会与租借规则 | — |  |
| `alternative_contract_end_month_end_year` | 替代合同到期月-结束年份 | Alternative Contract Expiry Month - End Year | integer | 转会与租借规则 | — |  |
| `alternative_window_close_time` | 替代转会窗口Close时间 | Alternative Transfer Window Close Time | time | 转会与租借规则 | — |  |
| `amateur_players_can_join_outside_window` | Amateur球员可加入在Any时间 | Amateur Players Can Join At Any Time | boolean | 转会与租借规则 | — |  |
| `amateurs_from_outside_eu_need_work_permi…` | Amateur球员来自外部（冠词）欧盟需要工作'许可 | Amateur Players From Outside The EU Need Work Permits | boolean | 转会与租借规则 | — |  |
| `bosman_highest_division_level` | Bosman规则级别-最高联赛级别等级 | Bosman Rule Divisions - Highest Division Level | integer | 转会与租借规则 | — |  |
| `bosman_lowest_division_level` | Bosman规则级别-最低联赛级别等级 | Bosman Rule Divisions - Lowest Division Level | integer | 转会与租借规则 | — |  |
| `bosman_number_days` | 数量的天数之前合同到期用于Pre-Contracts | Number Of Days Before Contract Expiry For Pre-Contracts | integer | 转会与租借规则 | — |  |
| `bosman_number_days_same_nation_player` | 天数之前合同到期用于Pre-Contracts(国内球员) | Days Before Contract Expiry For Pre-Contracts (Domestic Play… | integer | 转会与租借规则 | — |  |
| `bosman_number_days_selling_abroad` | 合同到期前多少天可签预合同（球员出国） | Days Before Contract Expiry For Pre-Contracts (Players Movin… | integer | 转会与租借规则 | — |  |
| `cannot_move_over_23_amateur_player_to_ma…` | 不可移动amateur球员年龄23+至主要俱乐部外部窗口 | Cannot move amateur player aged 23+ to main club outside win… | boolean | 转会与租借规则 | — |  |
| `cannot_move_over_23_professional_player_…` | 不可移动professional球员年龄23+至主要俱乐部外部窗口 | Cannot move professional player aged 23+ to main club outsid… | boolean | 转会与租借规则 | — |  |
| `cannot_move_player_if_played_10_games_fo…` | 不可移动球员如出场10比赛用于更高俱乐部 | Cannot move player if played 10 games for higher club | boolean | 转会与租借规则 | — |  |

> 其余 123 条请用 `module 转会与租借规则` 或 JSON 的 `fields[].module` 过滤。

### 5.7 注册阵容与外援U23（46 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 5. `type` | 类型 | Type | enum | 注册阵容与外援U23 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 注册阵容与外援U23 | 16873 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 注册阵容与外援U23 | 9239 | Top200 |
| 23. `cash` | 现金 | Cash | cash | 注册阵容与外援U23 | 4735 | Top200 |
| 42. `info` | '状况 | Conditions | list | 注册阵容与外援U23 | 2815 | Top200 |
| 42. `info` | 为True | Is True | boolean | 注册阵容与外援U23 | 2815 | Top200 |
| 42. `info` | 比赛 | Matches | integer | 注册阵容与外援U23 | 2815 | Top200 |
| 42. `info` | 阶段索引 | Stage Index | integer | 注册阵容与外援U23 | 2815 | Top200 |
| `against_lower_division_team` | 对阵球队在…中较低级别联赛级别 | Against Teams In Lower Division | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `against_upper_division_team` | 对阵球队在…中较高级别联赛级别 | Against Teams In Upper Division | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `ai_teams_only` | 仅 AI 球队 | AI Teams Only | boolean | 注册阵容与外援U23 | — |  |
| `b_teams_only` | 占位符球队or占位符俱乐部仅 | B Teams or B Clubs Only | boolean | 注册阵容与外援U23 | — |  |
| `base_year_interval` | 年份间隔 | Year Interval | integer | 注册阵容与外援U23 | — |  |
| `cannot_make_changes` | 不可变更球员 | Cannot Change Players | boolean | 注册阵容与外援U23 | — |  |
| `compare_type` | 判定条件 | Criteria | enum | 注册阵容与外援U23 | — |  |
| `competition` | 赛事 | Competition | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `end_year` | 结束年份 | End Year | integer | 注册阵容与外援U23 | — |  |
| `except_national_service_clubs` | 排除国家服役球队 | Excluding National Service Teams | boolean | 注册阵容与外援U23 | — |  |
| `except_specified_team` | 非用于球队 | Not For Team | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `except_teams_relegated_from` | 除外球队降级来自 | Except Teams Relegated From | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `expansion_teams` | 扩军球队 | Expansion Teams | boolean | 注册阵容与外援U23 | — |  |
| `game_type` | 比赛版本 | Game Version | enum | 注册阵容与外援U23 | — |  |
| `highest_team_division` | 最高联赛级别的2球队 | Highest Division Of 2 Teams | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `home_team_division` | 主场联赛级别 | Home Division | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `include_int_duty_players` | 国家队征召球员计入规则 | International Duty Players count towards Rule | boolean | 注册阵容与外援U23 | — |  |
| `lowest_team_division` | 最低联赛级别的2球队 | Lowest Division Of 2 Teams | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `match_is_playoff_match` | 附加赛比赛 | Playoff Matches | boolean | 注册阵容与外援U23 | — |  |
| `nation_inside_eu` | 国家在…中欧盟 | Nation In EU | boolean | 注册阵容与外援U23 | — |  |
| `one_team_below_division` | 最低联赛级别的2球队以下此联赛级别 | Lowest Division Of 2 Teams Below This Division | database_record_unique_i… | 注册阵容与外援U23 | — |  |
| `original_extraction_version_end` | 原始Extraction版本结束 | Original Extraction Version End | integer | 注册阵容与外援U23 | — |  |

> 其余 16 条请用 `module 注册阵容与外援U23` 或 JSON 的 `fields[].module` 过滤。

### 5.8 洲际资格体系（119 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 3. `year` | Invalid年份 | Invalid Year | integer | 洲际资格体系 | 17613 | Top200 |
| 5. `type` | 资格排序类型 | Qualification Sort Type | enum | 洲际资格体系 | 16873 | Top200 |
| 5. `type` | 小组标识 | Group ID | id | 洲际资格体系 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 洲际资格体系 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 洲际资格体系 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 洲际资格体系 | 16873 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 洲际资格体系 | 9239 | Top200 |
| 15. `team` | 球队 | Team | enum | 洲际资格体系 | 9239 | Top200 |
| 15. `team` | 特定球队 | Specific Team | database_record_unique_i… | 洲际资格体系 | 9239 | Top200 |
| 42. `info` | 总计 | Total | integer | 洲际资格体系 | 2815 | Top200 |
| 170. `fate` | 联赛去向 | League Fate | enum | 洲际资格体系 | 470 | Top200 |
| 262. `PLgn` | 球员性别 | Player Gender | enum | 洲际资格体系 | 179 |  |
| `add_extra_place_if_league_team_already_q…` | 添加额外名额如联赛球队Already合格 | Add Extra Place If League Team Already Qualified | boolean | 洲际资格体系 | — |  |
| `base_year_offset` | 年份偏移 | Year Offset | integer | 洲际资格体系 | — |  |
| `base_year_offset` | 年份偏移来自当前年份 | Year Offset From Current Year | integer | 洲际资格体系 | — |  |
| `base_year_offset_2` | 年份偏移 | Year Offset | integer | 洲际资格体系 | — |  |
| `bottom_position` | 末国家 | Last Nation | integer | 洲际资格体系 | — |  |
| `club_points` | 积分仅应用至俱乐部 | Points Only Apply To Club | boolean | 洲际资格体系 | — |  |
| `coefficient_weighting_list` | 系数权重 | Coefficient weightings | list | 洲际资格体系 | — |  |
| `coefficient_weighting_value` | Coefficient权重 | Coefficient Weighting | real | 洲际资格体系 | — |  |
| `competition` | 合格赛事 | Qualified Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition` | 赛事 | Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition` | 赛事 | Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition` | 赛事 | Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition_2` | 赛事用于新种子 | Competition For New Seeding | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition_2` | 替补赛事 | Sub Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition_2` | 替补赛事 | Sub Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition_2` | 其他联赛赛事已使用至排序球队 | Other League Competition Used To Sort Teams | database_record_unique_i… | 洲际资格体系 | — |  |
| `competition_2` | 其他赛事 | Other Competition | database_record_unique_i… | 洲际资格体系 | — |  |
| `cont_cup_qual_exceptions` | Exceptions | Exceptions | list | 洲际资格体系 | — |  |

> 其余 89 条请用 `module 洲际资格体系` 或 JSON 的 `fields[].module` 过滤。

### 5.9 参赛队选取（146 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 5. `type` | 比赛版本 | Game Version | enum | 参赛队选取 | 16873 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 参赛队选取 | 9239 | Top200 |
| 15. `team` | 球队 | Team | database_record_unique_i… | 参赛队选取 | 9239 | Top200 |
| 42. `info` | 信息 | Info | integer | 参赛队选取 | 2815 | Top200 |
| 42. `info` | 青年等级 | Youth Level | integer | 参赛队选取 | 2815 | Top200 |
| 43. `desc` | 描述 | Description | string | 参赛队选取 | 2564 | Top200 |
| 170. `fate` | 联赛去向 | League Fate | enum | 参赛队选取 | 470 | Top200 |
| 262. `PLgn` | 性别 | Gender | enum | 参赛队选取 | 179 |  |
| `CcCC` | 当前 | Current | integer | 参赛队选取 | — |  |
| `additional_filter` | 附加筛选 | Additional Filter | enum | 参赛队选取 | — |  |
| `all_qualified_teams_play` | 全部合格球队比赛在…中赛事 | All Qualified Teams Play In Competition | boolean | 参赛队选取 | — |  |
| `assert_date` | 断言日期 | Assert Date | date | 参赛队选取 | — |  |
| `assert_if_team_found` | 断言如球队为Found | Assert If Team Is Found | boolean | 参赛队选取 | — |  |
| `assert_if_used` | 断言如规则为已使用 | Assert If Rule Is Used | boolean | 参赛队选取 | — |  |
| `assert_if_used_after_date` | 断言如规则为已使用之后Real世界日期 | Assert If Rule Is Used After Real World Date | boolean | 参赛队选取 | — |  |
| `backup_teams` | Fallback数量的球队 | Fallback Number Of Teams | integer | 参赛队选取 | — |  |
| `base_year` | 使用球队规则在…中年份-基准年份 | Use Team Rule In Year - Base Year | integer | 参赛队选取 | — |  |
| `base_year_interval` | 使用球队规则在…中年份-基准年份间隔 | Use Team Rule In Year - Base Year Interval | integer | 参赛队选取 | — |  |
| `base_year_offset` | 年份偏移 | Year Offset | integer | 参赛队选取 | — |  |
| `based_nation` | 所属国家 | Based Nation | database_record_unique_i… | 参赛队选取 | — |  |
| `bottom_position` | 结束索引 | End Index | integer | 参赛队选取 | — |  |
| `bottom_position` | 结束索引 | End Index | integer | 参赛队选取 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 参赛队选取 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 参赛队选取 | — |  |
| `bottom_position` | 底部名次 | Bottom Position | integer | 参赛队选取 | — |  |
| `clear_all_teams_if_max_teams_overall_exc…` | 清除全部球队如最高期望数量的球队在…中总体列表为Exceeded | Clear All Teams If Maximum Expected Number Of Teams In Overa… | boolean | 参赛队选取 | — |  |
| `clear_teams_if_not_all_teams_found` | 清除全部球队如最低数量的球队用于规则非Found | Clear All Teams If Minimum Number Of Teams For Rule Not Foun… | boolean | 参赛队选取 | — |  |
| `comp_exists` | Exists在…中DB | Exists In DB | database_record_unique_i… | 参赛队选取 | — |  |
| `competition` | 联赛级别 | Division | database_record_unique_i… | 参赛队选取 | — |  |
| `competition` | 赛事 | Competition | database_record_unique_i… | 参赛队选取 | — |  |

> 其余 116 条请用 `module 参赛队选取` 或 JSON 的 `fields[].module` 过滤。

### 5.10 纪律与红黄牌（45 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 5. `type` | 类型 | Type | enum | 纪律与红黄牌 | 16873 | Top200 |
| 5. `type` | 类型 | Type | enum | 纪律与红黄牌 | 16873 | Top200 |
| 133. `name` | 描述 | Description | string | 纪律与红黄牌 | 685 | Top200 |
| `accumulative_method` | YellowCard规则 | Yellow Card Rules | record | 纪律与红黄牌 | — |  |
| `accumulative_method` | YellowCard/积分规则 | Yellow Card/Points Rules | record | 纪律与红黄牌 | — |  |
| `ban_info` | YellowCard/积分禁赛规则 | Yellow Card/Points Ban Rules | record | 纪律与红黄牌 | — |  |
| `ban_scope` | Banned用于 | Banned For | enum | 纪律与红黄牌 | — |  |
| `ban_scope` | Banned用于 | Banned For | enum | 纪律与红黄牌 | — |  |
| `ban_scope` | Banned用于 | Banned For | enum | 纪律与红黄牌 | — |  |
| `ban_scope` | Banned用于 | Banned For | enum | 纪律与红黄牌 | — |  |
| `can_play_in_reserve_matches_when_banned` | 可比赛在…中预备比赛当…时Banned | Can Play In Reserve Matches When Banned | boolean | 纪律与红黄牌 | — |  |
| `can_update_other_discipline_rules_bans` | 可更新其他Discipline规则禁赛 | Can Update Other Discipline Rules Bans | boolean | 纪律与红黄牌 | — |  |
| `competition` | 赛事 | Competition | database_record_unique_i… | 纪律与红黄牌 | — |  |
| `decision_date` | 判定日期 | Decision Date | enum | 纪律与红黄牌 | — |  |
| `description_id` | 描述类型 | Description Type | enum | 纪律与红黄牌 | — |  |
| `discipline_rules` | Discipline规则 | Discipline Rules | record | 纪律与红黄牌 | — |  |
| `games_banned` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned_2` | 比赛Banned(2nd禁赛) | Games Banned (2nd Ban) | integer | 纪律与红黄牌 | — |  |
| `games_banned_2` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned_3` | 比赛Banned(3rd禁赛) | Games Banned (3rd Ban) | integer | 纪律与红黄牌 | — |  |
| `games_banned_3` | 比赛Banned | Games Banned | integer | 纪律与红黄牌 | — |  |
| `games_banned_4` | 比赛Banned(4th禁赛) | Games Banned (4th Ban) | integer | 纪律与红黄牌 | — |  |
| `games_banned_5` | 比赛Banned(5th禁赛) | Games Banned (5th Ban) | integer | 纪律与红黄牌 | — |  |
| `games_banned_list` | 比赛Banned(列表) | Games Banned (List) | list | 纪律与红黄牌 | — |  |
| `other_discipline_rule_indices_bans_apply…` | 其他Discipline规则禁赛来自此规则Applies至 | Other Discipline Rules Bans From This Rule Applies To | list | 纪律与红黄牌 | — |  |
| `red_card_info` | RedCard禁赛规则 | Red Card Ban Rules | record | 纪律与红黄牌 | — |  |

> 其余 15 条请用 `module 纪律与红黄牌` 或 JSON 的 `fields[].module` 过滤。

### 5.11 阶段与分组（1780 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 阶段与分组 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 阶段与分组 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 阶段与分组 | 28325 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份偏移 | Year Offset | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 数量的年份 | Number Of Years | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 基准年份 | Base Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 阶段与分组 | 17613 | Top200 |
| 3. `year` | 基准年份 | Base Year | integer | 阶段与分组 | 17613 | Top200 |

> 其余 1750 条请用 `module 阶段与分组` 或 JSON 的 `fields[].module` 过滤。

### 5.12 合同与选秀（29 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 5. `type` | 规则类型 | Rule Type | enum | 合同与选秀 | 16873 | Top200 |
| 15. `team` | 球队至使用用于GenerationAdidas球员 | Team To Use For Generation Adidas Players | database_record_unique_i… | 合同与选秀 | 9239 | Top200 |
| 23. `cash` | 现金 | Cash | integer | 合同与选秀 | 4735 | Top200 |
| 29. `date` | 选秀日期 | Draft Date | date_fields | 合同与选秀 | 3674 | Top200 |
| `competition` | 赛事 | Competition | database_record_unique_i… | 合同与选秀 | — |  |
| `competition_2` | 赛事至使用用于Pre-DraftTrials | Competition To Use For Pre-Draft Trials | database_record_unique_i… | 合同与选秀 | — |  |
| `contract_durations` | 合同'时长 | Contract Durations | list | 合同与选秀 | — |  |
| `contract_durations_players_effected_age` | 年龄 | Age | integer | 合同与选秀 | — |  |
| `contract_durations_players_effected_type` | 球员Affected | Players Affected | enum | 合同与选秀 | — |  |
| `contract_durations_players_effected_wage` | 工资 | Wage | cash | 合同与选秀 | — |  |
| `contract_expiry_type` | Expired合同类型 | Expired Contract Type | enum | 合同与选秀 | — |  |
| `contract_rules` | 合同规则 | Contract Rules | record | 合同与选秀 | — |  |
| `date_flags` | 标志 | Flags | multiple_enum | 合同与选秀 | — |  |
| `draft_allocation_type` | 选秀分配类型 | Draft Allocation Type | enum | 合同与选秀 | — |  |
| `draft_player_from_selected_leagues` | 赛事 | Competitions | database_record_list | 合同与选秀 | — |  |
| `drafts` | '选秀 | Drafts | list | 合同与选秀 | — |  |
| `highest_division_level` | 最高联赛级别等级 | Highest Division Level | integer | 合同与选秀 | — |  |
| `info_1` | 年份 | Years | integer | 合同与选秀 | — |  |
| `lowest_division_level` | 最低联赛级别等级 | Lowest Division Level | integer | 合同与选秀 | — |  |
| `max_age` | 最高年龄 | Maximum Age | integer | 合同与选秀 | — |  |
| `max_age` | 最高年龄 | Maximum Age | integer | 合同与选秀 | — |  |
| `min_age` | 最低年龄 | Minimum Age | integer | 合同与选秀 | — |  |
| `min_age` | 最低年龄 | Minimum Age | integer | 合同与选秀 | — |  |
| `number_players` | 数量的球员在…中选秀 | Number Of Players In Draft | integer | 合同与选秀 | — |  |
| `number_rounds` | 数量的轮次 | Number Of Rounds | integer | 合同与选秀 | — |  |
| `number_star_players` | 数量的GenerationAdidas球员至Choose | Number Of Generation Adidas Players To Choose | integer | 合同与选秀 | — |  |
| `setup_date` | 选择日期 | Selection Date | date_fields | 合同与选秀 | — |  |
| `start_year_offset` | 开始年份偏移 | Start Year Offset | integer | 合同与选秀 | — |  |
| `use_before_expansion_year` | 使用此选秀…上年份之前联赛扩军仅 | Use This Draft On Year Before League Expansion Only | boolean | 合同与选秀 | — |  |

### 5.13 规则验证测试（1181 条声明）

| 字段码 | 中文 | 官方英文 | 类型 | 官方频次 | 标签 |
|---|---|---|---|---|---|
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 联赛级别 | Division | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛程名称 | Fixture Name | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 1. `comp` | 赛事 | Competition | database_record_unique_i… | 规则验证测试 | 28325 | Top200 |
| 2. `dyow` | 日的周 | Day Of Week | day_of_week | 规则验证测试 | 17837 | Top200 |
| 3. `year` | 年份 | Year | string | 规则验证测试 | 17613 | Top200 |
| 3. `year` | 年份 | Years | list | 规则验证测试 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 规则验证测试 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 规则验证测试 | 17613 | Top200 |
| 3. `year` | 年份 | Year | integer | 规则验证测试 | 17613 | Top200 |

> 其余 1151 条请用 `module 规则验证测试` 或 JSON 的 `fields[].module` 过滤。

## 6. FM27 新增 169 规则字段

来自 `reports/ext2_fm27_new_fields.json` 的 `rule_or_format_only` 判定，并与规则组 XML 声明 100% 对账。
`新增` 指 FM27 规则/格式层出现；`官方已实装` 指在 `comps.dbc` 中实际出现。

| 字段码 | 中文 | 官方英文 | 类型 | 规则 XML | 官方频次 | 已实装 |
|---|---|---|---|---|---|---|
| `AtPM` | Prize资金-金额 | Prize Money - Amount | cash | format/rule group/advanced/comp.xml, format/rule group/advan… | 70 | 是 |
| `AttP` | 位置 | Position | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 70 | 是 |
| `AttV` | 上座Prize资金金额 | Attendance Prize Money Amounts | list | format/rule group/advanced/comp.xml, format/rule group/advan… | 2 | 是 |
| `CSuA` | 洲际支持金额 | Continental Support Amount | cash | format/rule group/advanced/comp.xml | 1 | 是 |
| `EDCY` | 当前年份 | Current Year | integer | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `EDNC` | 规则小组下一变更日期 | Rule Group Next Change Date | date | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `EDTC` | 联赛级别球队计数 | Division Team Counts | list | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `EDds` | 距离 | Distances | list | format/rule group/advanced/database test/club test.xml | 0 | 否 |
| `EDfm` | 去向映射 | Fate Map | list | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `ET6y` | 年份6 | Year 6 | real | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `ET7y` | 年份7 | Year 7 | real | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `ET8y` | 年份8 | Year 8 | real | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `ETNT` | 球队 | Teams | list | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `EThs` | 球场 | Stadiums | list | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `ETlp` | 强制联赛名次 | Forced League Positions | integer | format/rule group/advanced/conditional situational tests.xml… | 2 | 是 |
| `ETpt` | 可能球队用于决赛赛事 | Possible Teams For Finals Comp | list | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Ecnc` | Cont.杯赛 | Cont.Cup | database_record_uniq… | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Ewfs` | 天气预报统计 | Weather Forecast Stats | list | format/rule group/advanced/database test/stadium test.xml | 0 | 否 |
| `Fmaf` | 之后强制 | After Forced | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmba` | 最佳备选 | Best Alt | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmbl` | 屏蔽 | Blocked | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmfp` | 来自名额 | From Places | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmft` | 去向 | Fate | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmpl` | 名额 | Place | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmpo` | 位置 | Pos | integer | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmps` | 可能 | Possible | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmtm` | 球队 | Team | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `Fmwa` | 最差备选 | Worst Alt | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `JXml` | 额外电视资金用于年份之前末年份联赛表现 | Extra TV Money For Year Before Last Year League Perform… | list | format/rule group/advanced/comp.xml | 1 | 是 |
| `JXmv` | 额外电视资金用于年份之前末联赛表现-金额 | Extra TV Money For Year Before Last League Performance … | cash | format/rule group/advanced/comp.xml | 3 | 是 |
| `NaST` | 支持分配类型 | Support Allocation Type | enum | format/rule group/advanced/comp.xml | 1 | 是 |
| `SfSR` | 指定阶段用于排序规则 | Specified Stage for Sort Rule | integer | format/rule group/advanced/league.xml | 1 | 是 |
| `XTvm` | 额外电视资金用于末年份 | Extra TV Money For Last Year | list | format/rule group/advanced/comp.xml | 1 | 是 |
| `XTvv` | 额外电视资金-金额 | Extra TV Money - Amount | cash | format/rule group/advanced/comp.xml | 10 | 是 |
| `add_extra_place_if_league_team…` | 添加额外名额如联赛球队Already合格 | Add Extra Place If League Team Already Qualified | boolean | format/rule group/qualification system.xml | 0 | 否 |
| `additional_filter` | 附加筛选 | Additional Filter | enum | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `against_lower_division_team` | 对阵球队在…中较低级别联赛级别 | Against Teams In Lower Division | database_record_uniq… | format/rule group/squad selection rules.xml | 0 | 否 |
| `alternative_contract_end_month…` | 替代合同到期月-结束年份 | Alternative Contract Expiry Month - End Year | integer | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `assert_date` | 断言日期 | Assert Date | date | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `assert_if_team_found` | 断言如球队为Found | Assert If Team Is Found | boolean | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `assert_if_used_after_date` | 断言如规则为已使用之后Real世界日期 | Assert If Rule Is Used After Real World Date | boolean | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `attendance_tv_money` | 上座率奖金池 | Attendance Pot | cash | format/rule group/advanced/comp.xml | 0 | 否 |
| `average_league_finish_earnings` | 平均联赛射门Earnings | Average League Finish Earnings | list | format/rule group/advanced/comp.xml | 0 | 否 |
| `best_record_draw_rule_start_ro…` | 最佳记录平局规则开始轮次 | Best Record Draw Rule Start Round | database_record_uniq… | format/rule group/advanced/cup round.xml, format/rule group/… | 0 | 否 |
| `bpla` | 最佳名额 | Best Place | enum | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `breach_allowance_percentage` | BreachAllowance百分比 | Breach Allowance Percentage | integer | format/rule group/advanced/fixture rules.xml | 0 | 否 |
| `cannot_select_previous_club_ma…` | 不可选择上一俱乐部比赛球员 | Cannot Select Previous Club Match Player | boolean | format/rule group/advanced/fixture rules.xml | 0 | 否 |
| `cgps` | 轮次[赛事阶段类型用于panel] | Rounds[COMP stage type for panel] | list | format/rule group/advanced/database test/comp rules.xml, for… | 0 | 否 |
| `coefficient_weighting_list` | 系数权重 | Coefficient weightings | list | format/rule group/qualification system.xml | 0 | 否 |
| `coefficient_weighting_value` | Coefficient权重 | Coefficient Weighting | real | format/rule group/qualification system.xml | 0 | 否 |
| `condition_group` | 状况小组 | Condition Group | integer | format/rule group/loan rules.xml | 0 | 否 |
| `condition_kind` | 状况 | Condition | enum | format/rule group/loan rules.xml | 0 | 否 |
| `condition_param` | 条件参数 | Condition Parameter | integer | format/rule group/loan rules.xml | 0 | 否 |
| `condition_polarity` | Polarity | Polarity | enum | format/rule group/loan rules.xml | 0 | 否 |
| `condition_threshold` | 状况Threshold | Condition Threshold | integer | format/rule group/loan rules.xml | 0 | 否 |
| `ctmi` | 总计(排除忽略) | Total (excluding ignored) | integer | format/rule group/advanced/database test/imported team rules… | 0 | 否 |
| `derby_team_pairings` | 指定德比球队Pairings | Specified Derby Team Pairings | list | format/rule group/advanced/league.xml | 0 | 否 |
| `dont_pass_reserved_place_to_to…` | 不传球保留名额至顶级联赛级别 | Don't Pass Reserved Place To Top Division | boolean | format/rule group/qualification system.xml | 0 | 否 |
| `dont_reimport_helpers` | 不ReimportHelpers每个年份 | Don't Reimport Helpers Each Year | boolean | format/rule group/qualification system.xml | 0 | 否 |
| `dont_use_later_rounds_minimum_…` | 不使用Later规则如数量的球队Found总体为在Least | Don't Use Later Rules If Number Of Teams Found Overall … | integer | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `dpla` | 显示名额 | Display Place | enum | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `dssf` | 延迟阵容选择日期用于热身上友谊赛? | Delay Squad Selection Date For Warm Up Friendly? | boolean | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `dyof` | 数量的天数至移动按 | Number Of Days To Move By | integer | format/rule group/advanced/comp.xml | 3220 | 是 |
| `earliest_game_start_date` | Earliest比赛开始日期 | Earliest Game Start Date | date | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `effect_kind` | Effect | Effect | enum | format/rule group/loan rules.xml | 0 | 否 |
| `expansion_teams` | 扩军球队 | Expansion Teams | boolean | format/rule group/squad selection rules.xml | 0 | 否 |
| `fbss` | 赛程Block阵容选择 | Fixture Block Squad Selection | date | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `finals_comp_year_offset` | 决赛赛事年份偏移 | Finals Comp Year Offset | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `foreign_per_player_check` | 是否按每名球员计算 | Is This Per Player? | boolean | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `ftww` | 最低薪资的完整时间已签约球员 | Minimum Wage Of Full Time Contracted Players | integer | format/rule group/advanced/comp.xml | 4 | 是 |
| `games_banned` | 比赛Banned | Games Banned | integer | format/rule group/advanced/discipline rules.xml, format/rule… | 0 | 否 |
| `games_banned_2` | 比赛Banned(2nd禁赛) | Games Banned (2nd Ban) | integer | format/rule group/advanced/discipline rules.xml, format/rule… | 0 | 否 |
| `games_banned_3` | 比赛Banned(3rd禁赛) | Games Banned (3rd Ban) | integer | format/rule group/advanced/discipline rules.xml, format/rule… | 0 | 否 |
| `glpn` | LP | LP | integer | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `grou` | 小组 | Group | string | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `group_team_seed_to_cup_team` | 给予小组球队'种子至杯赛球队 | Give Group Team Seedings to Cup Teams | boolean | format/rule group/advanced/group.xml | 0 | 否 |
| `grouped_nations_list` | 国家小组 | Nation Groups | list | format/rule group/qualification system.xml | 0 | 否 |
| `gwpn` | 劳工证 | WP | integer | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `info_3` | 标志 | Flags | multiple_enum | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `invalid_years_list` | Invalid年份 | Invalid Years | list | format/rule group/qualification system.xml | 0 | 否 |
| `islk` | 已锁定? | Locked? | boolean | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `isps` | 预选阵容? | Prelim Squad? | boolean | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `keep_null_teams` | 保留空位离开用于球队 | Keep Spaces Left For Teams | boolean | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `latest_game_start_date` | 最新比赛开始日期 | Latest Game Start Date | date | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `lcrg` | 本地地区 | Local Region | database_record_uniq… | format/rule group/advanced/database test/club test.xml | 1105 | 是 |
| `league_points_tv_money` | 联赛积分奖金池 | League Points Pot | cash | format/rule group/advanced/comp.xml | 0 | 否 |
| `loan_conditions` | '状况 | Conditions | list | format/rule group/loan rules.xml | 0 | 否 |
| `loan_effects` | Effects | Effects | list | format/rule group/loan rules.xml | 0 | 否 |
| `loan_players_cannot_play_again…` | 租借球员不可比赛对阵自己的俱乐部在…中杯赛比赛? | Loan Players Cannot Play Against Own Club In Cup Matche… | enum | format/rule group/loan rules.xml | 0 | 否 |
| `look_at_previous_fixtures_when…` | 使用相反'场地的赛程在…中其他阶段 | Use Opposite Venues of Fixtures in Other Stage | boolean | format/rule group/advanced/league.xml | 0 | 否 |
| `lssd` | 末选择日期 | Last Selection Date | date | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `mMQp` | 最大数量的Marquee球员 | Max Number of Marquee Players | integer | format/rule group/advanced/comp.xml | 4 | 是 |
| `main_contract_end_month_start_…` | 合同到期月-首年份 | Contract Expiry Month - First Year | integer | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `main_stage_index` | 主要阶段索引 | Main Stage Index | integer | format/rule group/advanced/conditional situational tests.xml… | 0 | 否 |
| `max_foreign_players` | 外籍球员上限 | Maximum Players | integer | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `max_home_matches_per_team` | 最大主场电视比赛每球队 | Max Home TV Matches Per Team | integer | format/rule group/advanced/league schedule.xml | 0 | 否 |
| `max_matches_per_team` | 最大电视比赛每球队 | Max TV Matches Per Team | integer | format/rule group/advanced/league schedule.xml | 0 | 否 |
| `max_matches_per_team_for_rule` | 最大电视比赛每球队用于此规则 | Max TV Matches Per Team For This Rule | integer | format/rule group/advanced/league schedule.xml | 0 | 否 |
| `maximum_host_teams_in_finals` | 最高数量的主办球队在…中决赛 | Maximum Number Of Host Teams In Finals | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `maximum_qualified_teams_in_fin…` | 最高数量的合格球队在…中决赛 | Maximum Number Of Qualified Teams In Finals | integer | format/rule group/advanced/stage.xml | 0 | 否 |
| `min_b_teams` | 最低占位符球队在…中联赛 | Minimum B Teams In League | integer | format/rule group/advanced/league.xml | 0 | 否 |
| `min_foreign_players` | 外籍球员下限 | Minimum Players | integer | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `min_years_between_hosting` | 最低年份之间Hosting | Minimum Years Between Hosting | integer | format/rule group/advanced/comp.xml | 0 | 否 |
| `minimum_host_teams_in_finals` | 最低数量的主办球队在…中决赛 | Minimum Number Of Host Teams In Finals | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `minimum_number_teams_overall` | 最低球队在…中杯赛 | Minimum Teams in Cup | integer | format/rule group/advanced/cup fate actions.xml | 0 | 否 |
| `minimum_qualified_teams_in_fin…` | 最低数量的合格球队在…中决赛 | Minimum Number Of Qualified Teams In Finals | integer | format/rule group/advanced/stage.xml | 0 | 否 |
| `multiple_foreign_player_signin…` | 外籍球员费用 | Foreign Player Fees | list | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `national_player_minutes_age_li…` | 本国球员出场分钟年龄界限 | National Player Minutes Age Limit | integer | format/rule group/advanced/comp.xml | 0 | 否 |
| `national_player_minutes_over_a…` | 成年组出场分钟权重 | Over-Age Minutes Weight | integer | format/rule group/advanced/comp.xml | 0 | 否 |
| `national_player_minutes_tv_mon…` | 国家球员分钟奖金池 | National Player Minutes Pot | cash | format/rule group/advanced/comp.xml | 0 | 否 |
| `national_player_minutes_under_…` | 青年组出场分钟权重 | Under-Age Minutes Weight | integer | format/rule group/advanced/comp.xml | 0 | 否 |
| `nfxd` | 下一赛程日期 | Next Fixture Date | date | format/rule group/advanced/database test/national team conta… | 114 | 是 |
| `no_relegation_teams_unless_B_t…` | 球队That不可为降级除非预备球队升级进入联赛级别 | Teams That Cannot Be Relegated Unless Reserve Team Prom… | list | format/rule group/advanced/league.xml | 0 | 否 |
| `non_competetive_comps_list` | Non-Competetive赛事 | Non-Competetive Competitions | list | format/rule group/advanced/transfer rules.xml | 0 | 否 |
| `number_extra_lower_teams_to_be…` | 数量的额外较低级别联赛级别球队至为升级 | Number of extra lower division teams to be promoted | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `number_extra_teams_in_child_co…` | 数量的额外球队至为新增至子项赛事 | Number of extra teams to be added to child competition | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `number_national_players` | 最小数量的国家球员 | Min Number of National Players | integer | format/rule group/advanced/comp.xml | 0 | 否 |
| `number_of_expected_first_year_…` | 数量的期望首年份'种子 | Number of Expected First Year Seedings | list | format/rule group/advanced/comp.xml | 0 | 否 |
| `only_use_if_not_using_reserve_…` | 仅使用如非使用预备球队用于全部俱乐部 | Only Use If Not Using Reserve Teams For All Clubs | boolean | format/rule group/advanced/competitions.xml | 0 | 否 |
| `original_extraction_version_en…` | 原始Extraction版本结束 | Original Extraction Version End | integer | format/rule group/squad selection rules.xml | 0 | 否 |
| `original_extraction_version_st…` | 原始Extraction版本开始 | Original Extraction Version Start | integer | format/rule group/squad selection rules.xml | 0 | 否 |
| `other_requirements` | 其他要求 | Other Requirements | multiple_enum | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `parent_competition_two` | 第二其他赛事 | Second Other Competition | database_record_uniq… | format/rule group/qualification system.xml | 0 | 否 |
| `parent_competition_two_year_of…` | 第二其他赛事年份偏移 | Second Other Competition Year Offset | integer | format/rule group/qualification system.xml | 0 | 否 |
| `parent_competition_year_offset` | 其他赛事年份偏移 | Other Competition Year Offset | integer | format/rule group/qualification system.xml | 0 | 否 |
| `point_prize_money` | Prize资金用于积分 | Prize Money For Point | cash | format/rule group/advanced/league.xml | 0 | 否 |
| `preU` | 降水-未调整 | Precipitation - Unadjusted | enum | format/rule group/advanced/database test/stadium test.xml | 0 | 否 |
| `prize_money_total` | Prize资金总计奖金池 | Prize Money Total Pot | cash | format/rule group/advanced/continent.xml, format/rule group/… | 0 | 否 |
| `process_imported_teams_for_sta…` | 处理Imported球队用于阶段 | Process Imported Teams For Stage | boolean | format/rule group/advanced/comp.xml | 0 | 否 |
| `qualification_places_can_chang…` | 可资格名额变更 | Can Qualification Places Change | boolean | format/rule group/qualification system.xml | 0 | 否 |
| `qualification_unique_id` | 资格UID | Qualification UID | id | format/rule group/qualification system.xml | 0 | 否 |
| `rbfd` | 付款日期(来自赛程日期) | Payment Date (from fixture dates) | record | format/rule group/advanced/comp.xml | 1 | 是 |
| `region_filter_id` | 地区筛选标识 | Region Filter ID | id | format/rule group/qualification system.xml | 0 | 否 |
| `region_group_id` | 地区小组标识 | Region Group ID | id | format/rule group/qualification system.xml | 0 | 否 |
| `sSCw` | 最低薪资的Scholarship已签约球员 | Minimum Wage Of Scholarship Contracted Players | integer | format/rule group/advanced/comp.xml | 4 | 是 |
| `scww` | 每周薪资上限 | Weekly Salary Cap | integer | format/rule group/advanced/comp.xml | 4 | 是 |
| `sdfr` | 种子用于轮次 | Seeding For Round | integer | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `seeding_to_match` | 种子至比赛 | Seeding To Match | integer | format/rule group/advanced/cup fate actions.xml | 0 | 否 |
| `serious_offence_rules` | SeriousOffence规则 | Serious Offence Rules | list | format/rule group/advanced/discipline rules.xml | 0 | 否 |
| `sort_at_end_of_comp` | 赛季末国家排序 | Sort nations at the end of the comp | boolean | format/rule group/qualification system.xml | 0 | 否 |
| `sort_first_year` | 首年国家排序 | Sort nations in first year | boolean | format/rule group/qualification system.xml | 0 | 否 |
| `sort_stage_teams` | 排序球队 | Sort teams | enum | format/rule group/advanced/group.xml, format/rule group/adva… | 0 | 否 |
| `spread_teams_across_regional_d…` | Spread球队跨地区性级别 | Spread Teams Across Regional Divisions | boolean | format/rule group/advanced/stage teams.xml | 0 | 否 |
| `sqmd` | 阵容集合日期 | Squad Meetup Date | date | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `squad_selection_eligibility_sc…` | 阵容选择资格覆盖 | Squad Selection Eligibility Overrides | list | format/rule group/advanced/continent.xml, format/rule group/… | 0 | 否 |
| `sssi` | 替补替补阶段索引 | Sub Sub Stage Index | integer | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `staff_rule_type` | 职员规则类型 | Staff Rule Type | enum | format/rule group/advanced/fixture rules.xml | 0 | 否 |
| `staff_rule_value` | 数值 | Value | integer | format/rule group/advanced/fixture rules.xml | 0 | 否 |
| `staff_selection_rules` | 职员选择规则 | Staff Selection Rules | list | format/rule group/advanced/fixture rules.xml | 0 | 否 |
| `stage_names` | 阶段名称(最佳名次球队) | Stage Names (Best Placed Teams) | list | format/rule group/advanced/stage.xml | 0 | 否 |
| `start_count_from_num_teams` | 开始Counting排名来自无.球队 | Start Counting Rankings from No. Teams | boolean | format/rule group/advanced/ranking level info.xml | 0 | 否 |
| `sub_stage_index` | 替补阶段索引 | Sub Stage Index | integer | format/rule group/advanced/conditional situational tests.xml… | 0 | 否 |
| `target_number_teams_next_year` | 目标数量的球队下一年份 | Target number of teams next year | integer | format/rule group/advanced/comp.xml, format/rule group/advan… | 0 | 否 |
| `tea2` | Exempt球队 | Exempt Team | database_record_uniq… | format/rule group/advanced/transfer rules.xml | 14 | 是 |
| `team_rules` | 球队规则 | Team Rule | enum | format/rule group/advanced/group.xml, format/rule group/adva… | 0 | 否 |
| `temU` | 温度-未调整 | Temperature - Unadjusted | integer | format/rule group/advanced/database test/stadium test.xml | 0 | 否 |
| `tosp` | 其他阶段联赛名次 | Other Stage League Position | integer | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `total_fate_places` | 总计数量的名额 | Total Number Of Places | integer | format/rule group/advanced/group.xml | 0 | 否 |
| `unlk` | 解锁日期 | Unlock Date | date | format/rule group/advanced/database test/national team conta… | 0 | 否 |
| `use_for_get_group_for_team` | 使用Entry至Override小组抽签 | Use Entry To Override Group Draws | boolean | format/rule group/advanced/group.xml | 0 | 否 |
| `use_next_space_if_stage_exists` | 使用下一自由球队Space(上一阶段'需要至Exist) | Use Next Free Team Space (Previous Stage Needs To Exist… | boolean | format/rule group/advanced/stage.xml | 0 | 否 |
| `use_seeded_team_for_draw_rules` | 使用Seeded球队用于平局规则 | Use Seeded Team For Draw Rules | boolean | format/rule group/advanced/stage.xml | 0 | 否 |
| `winU` | 风-未调整 | Wind - Unadjusted | enum | format/rule group/advanced/database test/stadium test.xml | 0 | 否 |
| `win_prize_money_away_team` | Prize资金用于Win(客场球队) | Prize Money For Win (Away Team) | cash | format/rule group/advanced/league.xml | 0 | 否 |
| `window_end` | 窗口结束 | Window End | record | format/rule group/loan rules.xml | 0 | 否 |
| `window_start` | 窗口开始 | Window Start | record | format/rule group/loan rules.xml | 0 | 否 |
| `wpla` | 最差名额 | Worst Place | enum | format/rule group/advanced/database test/comp test.xml | 0 | 否 |
| `year_of_nation_qualification_t…` | 年份的国家资格至洲际杯赛 | Year Of Nation Qualification To Continental Cup | record | format/rule group/qualification system.xml | 0 | 否 |
| `yearly_threshold_increase_perc…` | 每年ThresholdIncrease百分比 | Yearly Threshold Increase Percentage | integer | format/rule group/advanced/fixture rules.xml | 0 | 否 |

## 7. 枚举取值速查

全局枚举表完整值见 JSON `enums[]`；下表给出表 ID、中文类别与项目数，并列出前 6 项。

| 枚举表 | 项数 | 前 6 项（4CC/值=中文） | 来源 |
|---|---|---|---|
| `tvts` | 5 | none=None, satellite=Satellite, national=国家队, pay_per_view=支付每查看, dont_televise=不Televise | format/rule group/enums.xml |
| `rtif` | 21 | 0=Unknown, 1=联赛名次, 2=杯赛胜者, 3=杯赛亚军上, 4=开局阶段胜者, 5=收官阶段胜者 | format/rule group/enums.xml |
| `ExFt` | 5 | 1=C, 2=非降级, 8=非升级, 16=已使用在…中顶级附加赛, 4=PQ | format/rule group/enums.xml |
| `LxEd` | 18 | 1_month=1月, 2_months=2月数, 3_months=3月数, 4_months=4月数, 5_months=5月数, 6_months=6月数 | format/rule group/enums.xml |
| `LxTs` | 14 | 1_month=1月, 2_months=2月数, 3_months=3月数, 4_months=4月数, 5_months=5月数, 6_months=6月数 | format/rule group/enums.xml |
| `SrSt` | 23 | desc_reputation=声望(descending), asc_last_position=末名次(ascending), asc_seeding=种子(ascending), desc_seeding=种子(descending)… | format/rule group/enums.xml |
| `SeMe` | 11 | same_seeding=全部球队获得（冠词）相同种子, incremental_seeding=球队获得incremental种子数值初始来自（冠词）种子数值, decremental_seeding=球队获得decremental种子数… | format/rule group/enums.xml |
| `SeMd` | 12 | same_seeding=全部球队获得（冠词）相同种子, incremental_seeding=球队获得incremental种子数值初始来自（冠词）种子数值, decremental_seeding=球队获得decremental种子数… | format/rule group/enums.xml |
| `prio` | 10 | friendly=友谊赛, league_low=国内联赛-低, national_cup_low=国内杯赛-低, league_high=国内联赛-高, national_cup_high=国内杯赛-高, continental_cup_… | format/rule group/enums.xml |
| `cdes` | 3 | small=Small环境, medium=Medium环境, large=大环境 | format/rule group/enums.xml |
| `EDti` | 7 | No_Autosave=关闭, Daily=Daily, Weekly=每周, Monthly=每月, Yearly=每年, 5 Years=5年份 | format/rule group/enums.xml |
| `EDra` | 3 | 3-Rolling=3-滚动, 5-Rolling=5-滚动, 10-Rolling=10-滚动 | format/rule group/enums.xml |
| `lfta` | 9 | champions=冠军, do_not_rank=Do非排名, promoted=升级, qualified=合格, top_playoff=升级附加赛, bottom_playoff=保级附加赛 | format/rule group/enums.xml |
| `lgft` | 9 | champions=冠军, do_not_rank=Do非排名, promoted=升级, qualified=合格, top_playoff=升级附加赛, bottom_playoff=保级附加赛 | format/rule group/enums.xml |
| `strl` | 33 | home=主场, national=国家队, u21_national=占位符（%number）21国家, neutral=中立场地, host=主办, ask_competition=Ask赛事中立 | format/rule group/enums.xml |
| `StTy` | 37 | get_division_teams=获得全部球队来自联赛级别, get_best_division_teams=获得最佳球队来自联赛级别, get_random_division_teams=获得随机球队来自联赛级别, get_reser… | format/rule group/enums.xml |
| `nstr` | 39 | home=主场, national=国家队, u21_national=占位符（%number）21国家, neutral=中立场地, host=主办, ask_competition=Ask赛事中立 | format/rule group/enums.xml |
| `sffr` | 3 | home=主场, neutral=中立场地, stadium_0=球场0 | format/rule group/enums.xml |
| `Dflg` | 6 | dont_use_date=不使用日期, cwc=使用日期当…时俱乐部为Involved在…中俱乐部世界冠军联赛仅, dont_use_dec_world_cup=不使用日期用于December世界杯赛年份, dont_use_in_tv_… | format/rule group/enums.xml |
| `gmvs` | 6 | fm_and_fmc=FM/FMT, fmh=FMH, fmc=FMT, fm=FM, fmc_and_fmh=FMT/FMH, disabled=已禁用 | format/rule group/enums.xml |
| `stfl` | 13 | store_stats_for_stage=Store统计, permanent_stage=永久, store_stage_name_with_history=Store阶段名称带历史, use_playoff_rankings=使用附加… | format/rule group/enums.xml |
| `stfc` | 2 | dont_include_goals_for_awards=不包含进球在…中赛事奖项, loser_goes_to_loser_stage='负者Progress至负者阶段 | format/rule group/enums.xml |
| `smtr` | 4 | extra_time=加时赛, pen=点球大战, abba_pen_format=ABBA 点球顺序, away_goals=客场进球 | format/rule group/enums.xml |
| `mtrl` | 13 | extra_time=加时赛, pen=点球大战, abba_pen_format=ABBA 点球顺序, away_goals_after_90_mins=客场进球之后90最小, away_goals_after_extra_time=客场… | format/rule group/enums.xml |
| `srrl` | 48 | goal_difference=进球差异, goal_difference_own_match=进球差异(用于比赛之间球队…上相同积分), goal_difference_home=进球差异在…中主场比赛, goal_difference_… | format/rule group/enums.xml |
| `wpdd` | 5 | immediate=Immediate, up_to_1_week=上至1周, 2_weeks=2'周, 2_to_3_weeks=2至3'周, 1_month=1月 | format/rule group/enums.xml |
| `bwpt` | 4 | %_of_int_apps_in_last_16=百分比的Int.出场在…中末16比赛, weekly_wage=每周薪资, potential_ability=潜力能力, %_first_team_apps=百分比的首球队比赛出场在…中 | format/rule group/enums.xml |
| `DcSq` | 47 | 2_3_4=2, 3, 4,etc, 2_4_6=2, 4, 6,etc, 2_4_5_6=2, 4, 5, 6,etc, 3_4_5_6_7=3, 4, 5, 6,etc, 3_5_6_7_8=3, 5, 6, 7,etc, 3_5_7_… | format/rule group/enums.xml |
| `ftex` | 11 | cont_cup_qualifiers=洲际杯赛Qualifiers, host_nation_of_finals=主办国家的决赛, host_nation_of_finals_dont_reallocate=主办国家的决赛(不Reallo… | format/rule group/enums.xml |
| `wpdt` | 20 | %_of_int_apps_in_last_16=百分比的Int.出场在…中末16比赛, pct_of_int_apps_in_last_16_based_on_ranking=百分比的Int.出场在…中末16比赛Dependent…上排名… | format/rule group/enums.xml |
| `wpnp` | 2 | weekly_wage=每周薪资, uk_non_player_system=[%国家#1-国籍]职员工作许可System | format/rule group/enums.xml |
| `btvt` | 4 | shared=平均分配, big=焦点比赛, minor=次要比赛, big_away_team_attendance=Big客场球队上座比赛 | format/rule group/enums.xml |
| `spcd` | 54 | easter_saturday=EasterSaturday, easter_sunday=EasterSunday, easter_monday=EasterMonday, easter_tuesday=EasterTuesday, ea… | format/rule group/enums.xml |
| `tvmt` | 36 | shared=平均分配, big=焦点比赛, rival_matches_only=仅德比战, rival_matches=德比战, boca_or_river_home=BocaOrRiver主场比赛, boca_or_river_awa… | format/rule group/enums.xml |
| `cmty` | 51 | division=国内联赛级别, main_cup=国内主要杯赛, league_cup=国内联赛杯赛, cup=杯赛, super_cup=Super杯赛, international_finals=国家队决赛 | format/rule group/enums.xml |
| `sfar` | 11 | send_teams_to_cont_cup_seedings=Send球队至洲际杯赛'种子, add_history_record=添加历史记录, process_league_finshed_into_records=处理Finishe… | format/rule group/enums.xml |
| `lgpl` | 6 | promotion=升级, qualification=资格, top_playoff=升级附加赛, bottom_playoff=保级附加赛, relegation=降级, other=其他 | format/rule group/enums.xml |
| `mtsl` | 47 | None=比赛阵容规则, less_than_all_foreign_players_in_match_squad=比赛阵容外籍球员上限, less_than_non_eec_players_in_match_squad=比赛阵容非欧盟球员… | format/rule group/enums.xml |
| `ssqs` | 23 | less_than_yearly_wage=最高Annual薪资, less_than_non_eec_players_in_squad=最高的非欧盟球员在…中阵容, less_than_all_foreign_players_in_squ… | format/rule group/enums.xml |
| `cdss` | 50 | senior_internationals=成年'国家队, discovery_players_in_squad=Discovery球员在…中阵容, non_eec_players_in_squad=非欧盟球员在…中阵容, all_fore… | format/rule group/enums.xml |
| `sqsl` | 430 | None=比赛阵容规则, None=超龄, over_33_players_in_match_squad=Over-33球员在…中比赛阵容, over_30_players_in_match_squad=Over-[23#1]球员在…中比赛… | format/rule group/enums.xml |
| `MMSQ` | 13 | under_24_players_in_match_squad=占位符（%number）24球员在…中比赛阵容, under_23_players_in_match_squad=占位符（%number）23球员在…中比赛阵容, under_… | format/rule group/enums.xml |
| `ssfl` | 45 | do_not_send_news_on_start_day=Do非send'新…上开始日, do_not_send_news_on_end_day=Do非send'新…上结束日, allow_any_numbers=允许any阵容数量, r… | format/rule group/enums.xml |
| `ssel` | 54 | None=始终合规球员, under_23_players_are_always_selected=U23, under_22_players_are_always_selected=U22, under_21_players_are_al… | format/rule group/enums.xml |
| `SSEL` | 70 | None=始终合规球员, under_23_players_are_always_selected=U23, under_22_players_are_always_selected=U22, under_21_players_are_al… | format/rule group/enums.xml |
| `htty` | 7 | no_fallback=无Fall-back, next_higher_team=下一更高球队, next_lower_team=下一较低级别球队, next_higher_then_lower=下一更高球队首,Then下一较低级别, ne… | format/rule group/enums.xml |
| `drls` | 50 | lower_division_team_at_home=较低级别联赛级别球队出场在主场, higher_division_team_at_home=更高联赛级别球队出场在主场, seeded_draw=种子抽签, fixed_draw=固定… | format/rule group/enums.xml |
| `srls` | 7 | best_of_3=三局两胜, brazilian_best_of_3=最佳的3比赛, 6积分所需(3pts用于win, 1用于平局), only_play_if_rankings_differ=仅比赛杯赛对阵如胜者与负者排名Differ(… | format/rule group/enums.xml |
| `twen` | 2 | 0=开始的窗口, 2=结束的窗口 | format/rule group/enums.xml |
| `ifdt` | 8 | all_matches=全部比赛, all_domestic_matches=全部国内比赛, all_competitive_domestic_matches=全部Competitive国内比赛, all_competitive_domes… | format/rule group/enums.xml |
| `ccrt` | 3 | same_team_won_comps=相同球队胜'赛事, team_won_by_default=球队胜按默认, no_available_period_for_comp=无Available期间用于赛事 | format/rule group/enums.xml |
| `ahlp` | 136 | None='男子, None=世界, world_cup=[%赛事#1], inter_u20_world_cup=[%赛事#1], inter_olympics=[%赛事#1], None=Africa | format/rule group/enums.xml |
| `ssvl` | 56 | None=国内, domestic_division=国内联赛级别, domestic_other_division=国内其他联赛级别, domestic_cup=国内杯赛[23#1], domestic_cup_2=国内杯赛[23#1],… | format/rule group/enums.xml |
| `cahp` | 12 | None='男子, afr_seedings=Africa'种子, asi_seedings=亚洲'种子, nam_seedings=北American'种子, oce_seedings=Oceania'种子, sam_seedings=南… | format/rule group/enums.xml |
| `nahp` | 7 | usa_mls=[%赛事#1], australian_a_league=[%赛事#1], squad_reward=阵容Reward, nation_join_eu=国家至加入欧盟, fixture_rules_changes=赛程规则变… | format/rule group/enums.xml |
| `nwty` | 15 | qualifying_phase=资格赛阶段, first_group_phase=首小组阶段, latter_stages=Latter阶段, first_three_rounds=首三轮次, season_roster=赛季Roster… | format/rule group/enums.xml |
| `fixp` | 28 | mls_games_against_six_non_conference_teams=美国大联盟比赛对阵六Non-Conference球队, mls_games_against_five_non_conference_teams=美国大联盟… | format/rule group/enums.xml |
| `strx` | 4 | None=女子, number_of_female_backroom_staff=数量的女子Backroom职员, number_of_female_head_or_assistant_coach=数量的女子职员在…中头球教练/助理教练角色… | format/rule group/enums.xml |
| `LCkd` | 15 | inside_city=内部城市, professional_status=Professional状态, age_range=球员年龄范围, nation=俱乐部Footballing国家, division_set=俱乐部联赛级别, c… | format/rule group/enums.xml |
| `LCpl` | 2 | restrict=Restrict, exempt=Exempt | format/rule group/enums.xml |
| `LEkd` | 1 | no_continental_matches=无洲际比赛 | format/rule group/enums.xml |
| `VARH` | 6 | 1=裁判Review, 2=RemoteReview, 3=裁判与/OrRemoteReview, 4=UnknownVAR（视频助理裁判）类型, 5=无VAR（视频助理裁判）, 100=使用门线技术 | editor/format/db enums.xml |
| `bnsc` | 6 | all_comps_in_nation=全部赛事在…中国家, leagues=国内联赛, cups=国内杯赛, one_competition=单赛事, global=Global, all_comps_which_use_these_di… | editor/format/db enums.xml |
| `pdrs` | 9 | 1=比赛Fixing, 2=观众Disorder, 5=FieldingIneligible球员, 6=Violation的预算规则, 7=财务Mismanagement, 8=Forfeiting比赛 | editor/format/db enums.xml |
| `rstt` | 4 | first_youth_team=首青年球队, second_youth_team=第二青年球队, first_youth_team_disabled=首青年球队(已禁用until所需), second_youth_team_disable… | editor/format/db enums.xml |
| `rsty` | 7 | reserves=预备, u23=占位符（%number）23s, u21=占位符（%number）21s, u20=占位符（%number）20s, u19=占位符（%number）19s, u18=占位符（%number）18s | editor/format/db enums.xml |
| `tmty` | 19 | 0=首球队, 16=2球队, 17=3球队, 14=Amateur球队, 3=占位符球队, 19=首球队如Available | editor/format/db enums.xml |

## 8. 规则 XML 文件清单

| 路径 | 分组 | 字段声明 | 内联枚举项 | SHA256 前缀 |
|---|---|---|---|---|
| `format/rule group/basic child comp.xml` | basic | 4 | 3 | `2d0394d40002` |
| `format/rule group/basic continent rules.xml` | basic | 8 | 2 | `595ecbed277f` |
| `format/rule group/basic continental cup.xml` | basic | 14 | 3 | `6107875a7b23` |
| `format/rule group/basic cup settings.xml` | basic | 67 | 32 | `0bef16addf76` |
| `format/rule group/basic discipline rules.xml` | basic | 13 | 47 | `cbdadf3cfba2` |
| `format/rule group/basic international cup.xml` | basic | 17 | 21 | `c6deb7b8cdcd` |
| `format/rule group/basic international rules.xml` | basic | 4 | 0 | `6aac2f3ff1ef` |
| `format/rule group/basic international stage.xml` | basic | 30 | 6 | `3375e14f05d6` |
| `format/rule group/basic league dates.xml` | basic | 18 | 4 | `f1f1c196fc3a` |
| `format/rule group/basic league fixture rules.xml` | basic | 9 | 0 | `85472ebc56fb` |
| `format/rule group/basic league fixtures.xml` | basic | 3 | 0 | `e1d346fffbdd` |
| `format/rule group/basic league format.xml` | basic | 29 | 6 | `44791c882ed9` |
| `format/rule group/basic league other rules.xml` | basic | 4 | 0 | `0dc44e498479` |
| `format/rule group/basic league playoffs.xml` | basic | 58 | 12 | `ff06b3b790d7` |
| `format/rule group/basic league prize money.xml` | basic | 6 | 0 | `9b74f176f538` |
| `format/rule group/basic league settings.xml` | basic | 36 | 7 | `551780a4b218` |
| `format/rule group/basic league stage fixtures.xml` | basic | 8 | 0 | `92ebd20564fb` |
| `format/rule group/basic nation rules.xml` | basic | 40 | 5 | `838a2f2fc14a` |
| `format/rule group/basic other continental cup.xml` | basic | 17 | 15 | `92e6454c77d7` |
| `format/rule group/basic reserve cup settings.xml` | basic | 43 | 21 | `f47a057b0ed9` |
| `format/rule group/basic reserve rules.xml` | basic | 16 | 3 | `f02ab4df6f57` |
| `format/rule group/basic stage.xml` | basic | 35 | 10 | `7000b331fa54` |
| `format/rule group/basic versus cup.xml` | basic | 2 | 0 | `2c20ae07e2ed` |
| `format/rule group/basic versus rules.xml` | basic | 0 | 0 | `921f944ae796` |
| `format/rule group/contract rules.xml` | shared | 13 | 14 | `0058adfde839` |
| `format/rule group/drafts.xml` | shared | 16 | 14 | `b5147001e8ff` |
| `format/rule group/enums.xml` | shared | 0 | 0 | `71e34fd521d5` |
| `format/rule group/loan rules.xml` | shared | 49 | 109 | `713a377fd374` |
| `format/rule group/qualification system.xml` | shared | 49 | 13 | `6999a51d4f61` |
| `format/rule group/squad selection rules.xml` | shared | 46 | 45 | `050d090db409` |
| `format/rule group/work permit rules.xml` | shared | 33 | 1 | `de4d8b733f5f` |
| `format/rule group/add advanced feature/average points.xml` | add advanced feature | 3 | 2 | `1846ca689685` |
| `format/rule group/add advanced feature/fixture schedule across groups.xml` | add advanced feature | 7 | 0 | `024d1472d1c8` |
| `format/rule group/add advanced feature/opening closing stage.xml` | add advanced feature | 5 | 0 | `6a1660fe2cb4` |
| `format/rule group/add advanced feature/promotion playoffs.xml` | add advanced feature | 5 | 0 | `20a109d86d15` |
| `format/rule group/advanced/advanced rules.xml` | advanced | 20 | 27 | `2f45b3a1b708` |
| `format/rule group/advanced/comp.xml` | advanced | 930 | 152 | `fc9670d2509c` |
| `format/rule group/advanced/competitions.xml` | advanced | 8 | 0 | `cbb8fb8329bb` |
| `format/rule group/advanced/conditional situational tests.xml` | advanced | 24 | 3 | `c6eea3b4a765` |
| `format/rule group/advanced/cont cup qual rules.xml` | advanced | 62 | 55 | `734efffc5a85` |
| `format/rule group/advanced/continent.xml` | advanced | 50 | 7 | `3c782d9bf0c4` |
| `format/rule group/advanced/cup fate actions.xml` | advanced | 48 | 27 | `8a1cf43e623e` |
| `format/rule group/advanced/cup group data.xml` | advanced | 9 | 0 | `16c2bade1e1e` |
| `format/rule group/advanced/cup match.xml` | advanced | 15 | 0 | `7df9e6610da9` |
| `format/rule group/advanced/cup rankings.xml` | advanced | 3 | 0 | `3e41278270b4` |
| `format/rule group/advanced/cup round.xml` | advanced | 147 | 41 | `98bdb6b08ca4` |
| `format/rule group/advanced/default cup round.xml` | advanced | 13 | 0 | `242a1e36caa4` |
| `format/rule group/advanced/discipline rules.xml` | advanced | 32 | 51 | `a25209f5cbcc` |
| `format/rule group/advanced/fixture dates.xml` | advanced | 28 | 0 | `48f9a80ae4e1` |
| `format/rule group/advanced/fixture rules for year.xml` | advanced | 5 | 0 | `2a42a1a81bd2` |
| `format/rule group/advanced/fixture rules.xml` | advanced | 126 | 124 | `bae87d9fb4fe` |
| `format/rule group/advanced/group data.xml` | advanced | 13 | 0 | `d546ecd830f9` |
| `format/rule group/advanced/group.xml` | advanced | 76 | 71 | `64cfa11ffed4` |
| `format/rule group/advanced/international.xml` | advanced | 2 | 0 | `c0d150fa99f0` |
| `format/rule group/advanced/league optional.xml` | advanced | 4 | 0 | `52a2695012d3` |
| `format/rule group/advanced/league rankings.xml` | advanced | 7 | 0 | `a338cfb2ffde` |
| `format/rule group/advanced/league schedule.xml` | advanced | 123 | 27 | `b675a8462feb` |
| `format/rule group/advanced/league.xml` | advanced | 350 | 115 | `530d68d87f03` |
| `format/rule group/advanced/nation.xml` | advanced | 228 | 51 | `156f9d09d2e2` |
| `format/rule group/advanced/qualified teams.xml` | advanced | 2 | 0 | `f34e72546c2f` |
| `format/rule group/advanced/ranking level info.xml` | advanced | 22 | 23 | `0934103fced8` |
| `format/rule group/advanced/required teams.xml` | advanced | 22 | 2 | `20763b3585f6` |
| `format/rule group/advanced/reserves.xml` | advanced | 70 | 33 | `c48c4876f7b5` |
| `format/rule group/advanced/stage teams with pool.xml` | advanced | 1 | 0 | `850000c02cce` |
| `format/rule group/advanced/stage teams.xml` | advanced | 121 | 16 | `305acaa32a67` |
| `format/rule group/advanced/stage.xml` | advanced | 155 | 12 | `e71c39f98f0e` |
| `format/rule group/advanced/start date rule.xml` | advanced | 12 | 13 | `629a5e376755` |
| `format/rule group/advanced/subsequent cup match.xml` | advanced | 1 | 0 | `a44d35ea480d` |
| `format/rule group/advanced/transfer rules.xml` | advanced | 104 | 94 | `846f3ed6de49` |
| `format/rule group/advanced/versus rules.xml` | advanced | 2 | 0 | `99b051b03bd7` |
| `format/rule group/advanced/database test/broken stage rules.xml` | advanced/database test | 15 | 2 | `59c9f25346f8` |
| `format/rule group/advanced/database test/club test.xml` | advanced/database test | 130 | 32 | `6f5a81e8037f` |
| `format/rule group/advanced/database test/comp rules.xml` | advanced/database test | 9 | 5 | `ab545e543005` |
| `format/rule group/advanced/database test/comp test.xml` | advanced/database test | 636 | 170 | `c672534d2ead` |
| `format/rule group/advanced/database test/continent test.xml` | advanced/database test | 15 | 0 | `91ff9337594f` |
| `format/rule group/advanced/database test/imported team rules.xml` | advanced/database test | 17 | 13 | `1864d61d0c7f` |
| `format/rule group/advanced/database test/national team container test.xml` | advanced/database test | 120 | 8 | `6b5463b61cea` |
| `format/rule group/advanced/database test/stadium test.xml` | advanced/database test | 25 | 39 | `c9580f7d99a0` |
| `format/rule group/advanced/database test/stage rules.xml` | advanced/database test | 11 | 2 | `18689ee46c99` |
| `format/rule group/advanced/database test/test.xml` | advanced/database test | 203 | 25 | `a5b32c9cce72` |

## 9. 证据边界

- L1：`format.fmf` / `basic comps.fmf` 由已验收 FMF v8 解码器内存只读解包；`comps.dbc` 由 cbd. v4 解码器逐成员解码，外部目录零写入。
- L2：FM27 规则组差异、ext2 新增码目录与 FM24 参照交叉核对；同名短码在不同父路径下可能语义不同，本词典保留完整父路径。
- XML 声明 ≠ 运行时生效：字段是否真的被编辑器保存/游戏读取仍需 L3/L4 证据。
- `comps.dbc` 是官方赛制流，不是去重赛事表；频次用于判断常用度，不用于推断字段合法性。
- 规则组引用但只读输入中未找到定义的枚举：EdST, srdl, subs；保留 `enum_ref`，不伪造取值。
- L4 = 0；未启动 `editor.exe` / `fm.exe`，未挂载进程，未写游戏或编辑器目录。
