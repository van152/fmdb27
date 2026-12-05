# FM27 全库中英文字段含义总词典

数据库：`2700_fm` / DB 版本 `0x0FA0` = 4000 · 证据：L1+L2+L3（XML 官方词典 + ext1/ext2/ext3 已验收 L3 产物） · **L4 = 0**

本词典把 FM27 官方 Pre-Game Editor XML 字段名与全库二进制结构联表，
让 `TCrp` / `Cprs` / `Cyfn` / `PDfn` 这类 4CC 代码能直接读出人话含义。

所有官方英文名均直接来自 `fm27_schema_index.json`（106 个 XML）或
`ext1_people_l3_schema.json`；中文名按 FM 通用中文术语翻译；
XML 中不存在的纯内部偏移一律标 `internal_no_xml_name`，不臆造业务含义。

> **版本/覆盖提示**：本词典是 EXT1–EXT3 阶段的快照。Wave 6 对 CLUB、STADIUM、NTC、NATION、TEAM、COMP 和规则码新增了 L3 映射，见 [Wave 6 总结](../reports/research/w6_master_summary.md)；这些结果尚未合并进本页及对应 JSON，勿将两份覆盖率直接相加。

---

## 目录

1. [覆盖率总览](#1-覆盖率总览)
2. [重点实体速查表](#2-重点实体速查表)
   - [3 CLUB — 俱乐部](#3-club)
   - [10 NATION — 国家](#10-nation)
   - [9 NATIONAL_TEAM_CONTAINER — 国家队容器](#9-national_team_container)
   - [25 COMP — 赛事/联赛](#25-comp)
   - [24 TEAM — 球队](#24-team)
   - [21 STADIUM — 球场](#21-stadium)
   - [2 CITY — 城市](#2-city)
3. [球员 54 项核心属性](#3-球员-54-项核心属性)
4. [15 个位置与 38 项非球员内部属性](#4-15-个位置与-38-项非球员内部属性)
5. [34 项教练公开属性](#5-34-项教练公开属性)
6. [FM27 新增 schema 字段（74 / 22 / 18）](#6-fm27-新增-schema-字段742218)
7. [15 个 FM27 硬枚举](#7-15-个-fm27-硬枚举)
8. [36 个内部持久化偏移](#8-36-个内部持久化偏移)
9. [79 张编号表全量索引](#9-79-张编号表全量索引)
10. [CLI 检索用法](#10-cli-检索用法)
11. [XML 有定义但 wire 未读取的字段](#11-xml-有定义但-wire-未读取的字段)
12. [`TCrp` 专题：为何查不到官方名](#12-tcrp-专题为何查不到官方名)
13. [高频未命名 4CC 清单](#13-高频未命名-4cc-清单)

---

## 1. 覆盖率总览

| 指标 | 数值 |
|---|---:|
| XML 实体文件 | 106 |
| XML 字段码（4CC） | 2,229 |
| 其中有官方英文名 | 2,085 |
| XML 枚举表 | 179 |
| 编号表 | 79 |
| wire 字段总数 | 12,930 |
| 已挂官方英文名 | 10,708（82.82%） |
| 内部持久化（无 4CC） | 432 |
| 4CC 无英文名 | 1,790（XML 无该码 1,406 / 有码无名 384） |
| 不同具名 4CC | 388 |
| wire 侧不同 4CC | 426（具名 388 / 无名 38） |
| XML 有定义但 wire 未读 | 1,697 |
| 球员属性 | 54 |
| 位置 | 15 |
| 非球员内部属性 | 38 |
| 教练公开属性 | 34 |
| 新增 schema `player_74` | 74 |
| 新增 schema `person_22` | 22 |
| 新增 schema `nonplayer_18` | 18 |
| 硬枚举 | 15 |
| 未译英文单词 | 0（中文译名完整覆盖） |

### 名称状态图例

- `xml_named` — 官方英文名直接来自 FM27 Pre-Game Editor XML
- `xml_named_no_wire` — 官方 XML 有定义，但 79 张编号表 wire 读取中未出现
- `xml_code_no_name` — XML 中存在该 4CC 但无英文名（无 name 属性）
- `no_xml_definition` — 官方 XML 词典中根本没有该 4CC，因此无官方英文名
- `ext1_named` — 英文名来自 ext1_people_l3_schema.json（已验收 L3）
- `internal_no_xml_name` — 纯内部持久化偏移，编辑器无 4CC 命名

### 4CC 统计口径

本词典**以每条 wire field 的 primary `fourcc` 为唯一主键**：去重后 **426 个 4CC**，其中 **388 个有官方英文名**、**38 个无名**。

早期探查曾报出 482 / 431 的口径，那个数字把 `fourcc_all`（同偏移上的候选码）也计入去重，
因此偏大。本词典把候选码放在各字段的 `fourcc_all` 里作为**候选证据**展示，
不参与主统计，避免把未确认的候选当成已确认字段。

---

## 2. 重点实体速查表

下列每张表列出**全部已挂官方英文名的 4CC**，含中文名、字节偏移、C 类型、
反编译引用 VA 与枚举。未列入的 4CC 属于“XML 无英文名”或“内部偏移”。

### 3 CLUB

- 中文名：**俱乐部**
- 行数：100432 · wire 字段：84 · 具名 4CC：2

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `play` | Player | 球员 | 0x8 | — | 0x14101f540:163 |
| `Cprs` | Status | 状态 | 0x16a | _BYTE | 0x1408ed8b0:4117 |

**枚举取值：**

- `Cprs` Status （Status）：1=Professional; 2=Semi Professional; 3=Amateur; 20=Always Amateur; 0=Not Set

### 10 NATION

- 中文名：**国家**
- 行数：251 · wire 字段：492 · 具名 4CC：7

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `Nagr` | Agreements | 协议 | 0x184, 0x18c, 0x188 | _DWORD | 0x140ac2960:1308 |
| `Nndn` | Does Not Allow Dual Nationality | 不允许双重国籍 | 0x1e8 | _WORD | 0x140ac2960:1737 |
| `Necf` | Economic Factor | 经济系数 | 0x1f0 | — | 0x140ac2960:1707 |
| `Nfmp` | Famous Players | 著名球员 | 0x1f1, 0x1f2, 0x1f3 | — | 0x140adcea0:2911 |
| `Ngct` | Gain Nationality Type | 入籍类型 | 0x1eb | — | 0x140ac2960:781 |
| `Nsod` | State Of Development | 发展程度 | 0x1ec | — | 0x140ac2960:291 |
| `Nygn` | Years To Gain Nationality | 入籍所需年数 | 0x1ed | — | 0x140ac2960:636 |

**枚举取值：**

- `Ngct` Gain Nationality Type （Gain Nationality Type）：1=Continuous; 2=Accumulative
- `Nsod` State Of Development （State Of Development）：0=Not Set; 1=Developed State; 2=Developing State; 3=Lower Developed State

### 9 NATIONAL_TEAM_CONTAINER

- 中文名：**国家队容器**
- 行数：502 · wire 字段：1200 · 具名 4CC：30

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `Numa` | Allow Multiple Assistant Managers | 允许多名助理教练 | 0x87e | _BYTE | 0x140adcea0:446 |
| `Natt` | Attacking | 进攻训练 | 0x889 | _BYTE | 0x140adcea0:1861 |
| `Nchi` | Coaches | 教练 | 0x566 | _BYTE | 0x140adcea0:2364 |
| `Ndep` | Depth | 深度 | 0x88a | _BYTE | 0x140adcea0:1431 |
| `Ndir` | Directness | 直接性 | 0x88b | _BYTE | 0x140adcea0:1434 |
| `Nndn` | Does Not Allow Dual Nationality | 不允许双重国籍 | 0x1e8 | _WORD | 0x140ac2960:1737 |
| `Necf` | Economic Factor | 经济系数 | 0x1f0 | — | 0x140ac2960:1707 |
| `Nfap` | FA Financial Power | 足协财力 | 0x883 | _BYTE | 0x140adcea0:1437 |
| `Nfpa` | FA Patience | 足协耐心 | 0x885 | _BYTE | 0x140adcea0:1374 |
| `Nfmp` | Famous Players | 著名球员 | 0x22c, 0x230, 0x1f4 | — | 0x140adcea0:2911 |
| `Nflm` | Flamboyancy | 华丽度 | 0x88c | _BYTE | 0x140adcea0:1391 |
| `Nflx` | Flexibility | 灵活性 | 0x88d | _BYTE | 0x140adcea0:1394 |
| `Nfml` | Foreign Manager Likelihood | 外籍主教练倾向 | 0x886 | _BYTE | 0x140adcea0:1397 |
| `Nfrl` | Free Roles | 自由人 | 0x88e | _BYTE | 0x140adcea0:1377 |
| `Ngim` | Game Importance | 比赛重要性 | 0x87d | _BYTE | 0x140adcea0:1380 |
| `Nmar` | Marking | 盯人 | 0x88f | _BYTE | 0x140adcea0:1092 |
| `Nmya` | Max. Youth Age | 青训最高年龄 | 0x884 | _BYTE | 0x140adcea0:1095 |
| `Noff` | Offside | 越位 | 0x890 | _BYTE | 0x140adcea0:812 |
| `Nprs` | Pressing | 逼抢 | 0x891 | _BYTE | 0x140adcea0:815 |
| `Nfrp` | Ranking Points | 排名积分 | 0x274 | float | 0x140adcea0:3326 |
| `Nstb` | Sitting Back | 回收防守 | 0x892 | _BYTE | 0x140adcea0:463 |
| `Nsod` | State Of Development | 发展程度 | 0x1ec | — | 0x140ac2960:291 |
| `Ntpo` | Tempo | 节奏 | 0x893 | _BYTE | 0x140adcea0:466 |
| `Nupm` | Use of Playmaker | 使用组织核心 | 0x894 | _BYTE | 0x140adcea0:449 |
| `Nwid` | Width | 宽度 | 0x895 | _BYTE | 0x140adcea0:452 |
| `Nffm` | Worldwide Governing Body Full Member | 世界管理机构正式成员 | 0x87f | _BYTE | 0x140adcea0:1423 |
| `Nfay` | Year Affiliated | 加入年份 | 0x864 | _WORD | 0x140adcea0:1407 |
| `Nfdy` | Year Affiliated to Federation | 加入足协年份 | 0x866 | _WORD | 0x140adcea0:1415 |
| `Nafy` | Year Association Formed | 协会成立年份 | 0x868 | _WORD | 0x140adcea0:1851 |
| `NYRt` | Youth Rating | 青训评分 | 0x86c | __int16 | 0x140adcea0:1834 |

**枚举取值：**

- `Ngim` Game Importance （Game Importance）：0=Not Set; 1=Very Important; 2=Important; 3=Fairly Unimportant; 4=Unimportant
- `Nsod` State Of Development （State Of Development）：0=Not Set; 1=Developed State; 2=Developing State; 3=Lower Developed State

### 25 COMP

- 中文名：**赛事/联赛**
- 行数：8084 · wire 字段：732 · 具名 4CC：19

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `levl` | Division Level | 联赛级别 | 0x1aa | _BYTE | 0x14080b800:4702 |
| `LAUC` | Lowest Official Category Allowed | 允许的最低官方级别 | 0x102 | _BYTE | 0x14080b800:2021 |
| `cmxl` | Maximum Pitch Length | 最大草皮长度 | 0x168 | _WORD | 0x14080b800:2403 |
| `cmxw` | Maximum Pitch Width | 最大草皮宽度 | 0x16a | _WORD | 0x14080b800:2416 |
| `cmnl` | Minimum Pitch Length | 最小草皮长度 | 0x164 | _WORD | 0x14080b800:2467 |
| `cmnw` | Minimum Pitch Width | 最小草皮宽度 | 0x166 | _WORD | 0x14080b800:2479 |
| `cosr` | Overriden Subs Rules | 被覆盖替补规则 | 0xfd | char | 0x14080b800:3287 |
| `PLgn` | Player Gender | 球员性别 | 0xf9 | _BYTE | 0x14080b800:2004 |
| `CPdl` | Points Deductions | 扣分 | 0x16c, 0x16d, 0x144 | _QWORD | 0x14080b800:1407 |
| `crgt` | Registered Teams | 注册球队 | 0x32 | _QWORD | 0x14080b800:2932 |
| `crep` | Reputation | 声望 | 0x188 | __int16 | 0x14080b800:2910 |
| `c3ln` | Three Letter Name | 三字母名称 | 0xfe, 0xfa, 0xf0 | _DWORD | 0x14080b800:2276 |
| `CTty` | Trophy Type | 奖杯类型 | 0x100 | _BYTE | 0x14080b800:1409 |
| `dbty` | Type | 类型 | 0xf8 | _BYTE | 0x14080b800:4793 |
| `cuae` | Uses Extra Officials | 使用额外裁判 | 0xfb | _BYTE | 0x14080b800:3716 |
| `csso` | Uses Seated Stadiums Only | 仅用全座席球场 | 0xfc | _BYTE | 0x14080b800:3673 |
| `VARs` | VAR - From Stage Onwards (Sub Stage Name) | VAR（视频助理裁判）-来自阶段起(替补阶段名称) | 0x8 | _QWORD | 0x1407ed1d0:92 |
| `wben` | Winter Ball End Date | 冬球停用日期 | 0x154 | _WORD | 0x14080b800:4169 |
| `wbst` | Winter Ball Start Date | 冬球启用日期 | 0x150 | _WORD | 0x14080b800:4249 |

**枚举取值：**

- `PLgn` Player Gender （Player Gender）：male=Male; female=Female
- `PLgn` Player Gender （Player Gender）：male=Male; female=Female
- `PLgn` Player Gender （Player Gender）：male=Male; female=Female
- `PLgn` Player Gender （Player Gender）：male=Male; female=Female
- `CTty` Trophy Type （Trophy Type）：0=Not set; 1=Silver Plate; 4=National Cup [%number#1]; 3=National Cup [%number#1]; 2=National Cup [%number#1]; 7=National Championship [%number#1]; 6=National Championship [%number#1]; 5=National Championship [%number#1]; 9=International Cup [%number#1]; 8=International Cup [%number#1]; 11=Continental Cup [%number#1]; 10=Continental Cup [%number#1]

### 24 TEAM

- 中文名：**球队**
- 行数：100930 · wire 字段：432 · 具名 4CC：13

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `Cbni` | Based Nation | 所属国家 | 0xe8 | _QWORD | 0x1408ed8b0:8820 |
| `Cnag` | Minimum Age | 最低年龄 | 0x2d | _BYTE | 0x140be8b90:62 |
| `Mper` | Period | 期间 | 0xe0 | _BYTE | 0x140f905a0:558 |
| `Sprr` | Pitch Recovery Rate | 草皮恢复速度 | 0xae | _BYTE | 0x140ec95f0:456 |
| `Sprl` | Pitch Relay Required Date | 草皮重铺必需日期 | 0x2e | _DWORD | 0x140ec95f0:448 |
| `SsfT` | Pitch Type | 草皮类型 | 0xad | _BYTE | 0x140ec95f0:650 |
| `play` | Player | 球员 | 0x8 | — | 0x14101f540:163 |
| `Crgs` | Regional Strength | 地区强度 | 0xe4 | float | 0x140affe40:140 |
| `Trep` | Reputation | 声望 | 0xa8 | _WORD | 0x140aaf3f0:175 |
| `PMsq` | Squad Status | 阵容定位 | 0xc4 | _BYTE | 0x140ef8810:487 |
| `Sste` | State | 州/状态 | 0xaf | _BYTE | 0x140ec95f0:652 |
| `Sunt` | Used By National Team | 供国家队使用 | 0xb1 | _BYTE | 0x140ec95f0:514 |
| `VARt` | Video Assistant Referee | 视频助理裁判（VAR） | 0xd0 | _QWORD | 0x14080b800:2074 |

**枚举取值：**

- `Mper` Period （Period）：1=Anytime; 2=Weekday Morning; 3=Sunday; 4=Weekly; 5=Monthly; 6=Bi Monthly; 7=Quarterly; 8=Yearly; 9=Weekday Evening; 10=Monday; 11=Tuesday; 12=Wednesday; 13=Thursday; 14=Friday; 15=Saturday
- `SsfT` Pitch Type （Pitch Type）：1=Grass; 2=Synthetic (New Type - Soft); 3=Synthetic (Old Type - Hard); 4=Gravel/Clay/Sand; 5=Gravel; 6=Clay; 7=Sand; 8=Grass/Synthetic Mix
- `Sste` State （State）：1=Very Good; 2=Good; 3=Average; 4=Poor; 5=Very Poor

### 21 STADIUM

- 中文名：**球场**
- 行数：52406 · wire 字段：492 · 具名 4CC：33

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `Sbld` | Build Date | 建成年份 | 0x30 | _DWORD | 0x140ec95f0:157 |
| `Scpy` | Capacity | 容量 | 0x7c | _DWORD | 0x140ec95f0:102 |
| `Scas` | Capacity For All-Seater Competitions | 容量用于全座席赛事 | 0x88, 0x7b, 0x7a | _DWORD | 0x140ec95f0:164 |
| `Doco` | Date Of Current Ownership | 当前所有权日期 | 0x38 | _DWORD | 0x140ec95f0:143 |
| `endt` | End Date | 结束日期 | 0x3c | _DWORD | 0x140fc54b0:39 |
| `Senv` | Environment | 环境 | 0xb0 | _BYTE | 0x140ec95f0:347 |
| `Secy` | Expansion Capacity | 扩建容量 | 0x8c | _DWORD | 0x140ec95f0:333 |
| `Sdah` | Has Digital Ad Hoarding | 有数字广告牌 | 0xab | _BYTE | 0x140ec95f0:71 |
| `Slat` | Latitude | 纬度 | 0x70 | float | 0x140ec95f0:367 |
| `Slon` | Longitude | 经度 | 0x74 | float | 0x140ec95f0:223 |
| `Smxl` | Maximum Pitch Length | 最大草皮长度 | 0xa4 | _WORD | 0x140ec95f0:262 |
| `Smxw` | Maximum Pitch Width | 最大草皮宽度 | 0xa6 | _WORD | 0x140ec95f0:277 |
| `Smnl` | Minimum Pitch Length | 最小草皮长度 | 0xa0 | _WORD | 0x140ec95f0:225 |
| `Smnw` | Minimum Pitch Width | 最小草皮宽度 | 0xa2 | _WORD | 0x140ec95f0:240 |
| `Nucf` | Not Used In Continental Final | 洲际决赛不使用 | 0xb6 | _WORD | 0x140ec95f0:150 |
| `Soty` | Owner Type | 所有者类型 | 0xb4 | _BYTE | 0x140ec95f0:430 |
| `Sptc` | Pitch Condition | 草皮状况 | 0xa8 | _WORD | 0x140ec95f0:477 |
| `Sdtr` | Pitch Deterioration Rate | 草皮退化速度 | 0xac | _BYTE | 0x140ec95f0:62 |
| `SlIM` | Pitch Length for International Matches | 草皮长度用于国际比赛 | 0x98, 0x9c | __int16 | 0x140ec95f0:365 |
| `Sprr` | Pitch Recovery Rate | 草皮恢复速度 | 0xae | _BYTE | 0x140ec95f0:456 |
| `Sprl` | Pitch Relay Required Date | 草皮重铺必需日期 | 0x2c | _DWORD | 0x140ec95f0:448 |
| `SsfT` | Pitch Type | 草皮类型 | 0xad | _BYTE | 0x140ec95f0:650 |
| `Spwd` | Pitch Width | 草皮宽度 | 0x9a | _WORD | 0x140ec95f0:486 |
| `SwIM` | Pitch Width for International Matches | 草皮宽度用于国际比赛 | 0x9e | __int16 | 0x140ec95f0:538 |
| `Srbd` | Re-Build Date | 重建年份 | 0x34 | _DWORD | 0x140ec95f0:488 |
| `Sscy` | Seating Capacity | 座席容量 | 0x80 | _DWORD | 0x140ec95f0:625 |
| `Sdcy` | Stadium Decay | 球场老化 | 0xaa | _BYTE | 0x140ec95f0:56 |
| `Snam` | Stadium Name | 球场名称 | 0xb8 | _QWORD | 0x140ec95f0:294 |
| `Sste` | State | 州/状态 | 0xaf | _BYTE | 0x140ec95f0:652 |
| `Sunt` | Used By National Team | 供国家队使用 | 0xb1 | _BYTE | 0x140ec95f0:514 |
| `Su19` | Used By National U19 Team | 供 U19 国家队使用 | 0xb3 | _BYTE | 0x140ec95f0:566 |
| `Su21` | Used By National U21 Team | 供 U21 国家队使用 | 0xb2 | _BYTE | 0x140ec95f0:571 |
| `Sucy` | Used Capacity | 已用容量 | 0x84 | _QWORD | 0x140ec95f0:576 |

**枚举取值：**

- `Senv` Environment （Environment）：0=Not Set; 1=Basic; 2=Standard; 3=High End; 4=State Of The Art
- `Soty` Owner Type （Owner Type）：1=Club; 2=Council; 3=Private; 4=Chairperson; 5=Fans
- `Sdtr` Pitch Deterioration Rate （Pitch Deterioration Rate）：1=Slow; 2=Medium; 3=Fast
- `SsfT` Pitch Type （Pitch Type）：1=Grass; 2=Synthetic (New Type - Soft); 3=Synthetic (Old Type - Hard); 4=Gravel/Clay/Sand; 5=Gravel; 6=Clay; 7=Sand; 8=Grass/Synthetic Mix
- `Sste` State （State）：1=Very Good; 2=Good; 3=Average; 4=Poor; 5=Very Poor

### 2 CITY

- 中文名：**城市**
- 行数：58475 · wire 字段：72 · 具名 4CC：5

| 4CC | 官方英文名 | 中文含义 | 偏移 | C 类型 | 反编译引用 |
|---|---|---|---|---|---|
| `Calt` | Altitude | 海拔 | 0x50 | _WORD | 0x140eeca10:36 |
| `Catt` | Attraction | 吸引力 | 0x54 | _BYTE | 0x140eeca10:42 |
| `Clat` | Latitude | 纬度 | 0x48 | float | 0x140eeca10:54 |
| `Cnam` | Name | 名称 | 0x53 | _QWORD | 0x140eeca10:127 |
| `play` | Player | 球员 | 0x8 | — | 0x14101f540:163 |

---

## 3. 球员 54 项核心属性

玩家属性块：wire 偏移 29，长 69 字节（前 15 字节位置 + 54 项属性，wire 44–97）。

| 序 | 4CC | 官方英文名 | 中文含义 | 分类 | wire | obj |
|---:|---|---|---|---|---:|---:|
| 15 | `PDcr` | Crossing | 传中 | Technical | 44 | 23 |
| 16 | `PDdr` | Dribbling | 盘带 | Technical | 45 | 24 |
| 17 | `PDfn` | Finishing | 射门 | Technical | 46 | 25 |
| 18 | `PDhd` | Heading | 头球 | Technical | 47 | 26 |
| 19 | `PDls` | Long Shots | 远射 | Technical | 48 | 27 |
| 20 | `PDmr` | Marking | 盯人 | Technical | 49 | 28 |
| 21 | `PDmv` | Movement | 移动 | Mental | 50 | 29 |
| 22 | `PDps` | Passing | 传球 | Technical | 51 | 30 |
| 23 | `PDpn` | Penalty Taking | 点球 | Technical | 52 | 31 |
| 24 | `PDtk` | Tackling | 抢断 | Technical | 53 | 32 |
| 25 | `PDvs` | Vision | 视野 | Mental | 54 | 33 |
| 26 | `PDhn` | Handling | 手控球 | Goalkeeping | 55 | 34 |
| 27 | `PDae` | Aerial Ability | 制空能力 | Goalkeeping | 56 | 35 |
| 28 | `PDca` | Command Of Area | 禁区指挥 | Goalkeeping | 57 | 36 |
| 29 | `PDcm` | Communication | 沟通 | Goalkeeping | 58 | 37 |
| 30 | `PDkc` | Kicking | 开球 | Goalkeeping | 59 | 38 |
| 31 | `PDth` | Throwing | 掷球 | Goalkeeping | 60 | 39 |
| 32 | `PDan` | Anticipation | 预判 | Mental | 61 | 40 |
| 33 | `PDdc` | Decisions | 决断 | Mental | 62 | 41 |
| 34 | `PDoo` | One On Ones | 单刀 | Goalkeeping | 63 | 42 |
| 35 | `PDpt` | Positioning | 位置感 | Mental | 64 | 43 |
| 36 | `PDrf` | Reflexes | 反应 | Goalkeeping | 65 | 44 |
| 37 | `PDft` | First Touch | 停球 | Technical | 66 | 45 |
| 38 | `PDtc` | Technique | 技术 | Technical | 67 | 46 |
| 39 | `PDlf` | Left Foot | 左脚 | Foot | 68 | 47 |
| 40 | `PDri` | Right Foot | 右脚 | Foot | 69 | 48 |
| 41 | `PDfl` | Flair | 才华 | Mental | 70 | 49 |
| 42 | `PDcs` | Corners | 角球 | Technical | 71 | 50 |
| 43 | `PDtm` | Team Work | 球队工作 | Mental | 72 | 51 |
| 44 | `PDwr` | Work Rate | 工作投入 | Mental | 73 | 52 |
| 45 | `PDlt` | Long Throws | 长距离界外球 | Technical | 74 | 53 |
| 46 | `PDec` | Eccentricity | 古怪 | Goalkeeping | 75 | 54 |
| 47 | `PDro` | Rushing Out (Tendency) | 出击（倾向） | Goalkeeping | 76 | 55 |
| 48 | `PDtp` | Tendency To Punch | 击球倾向 | Goalkeeping | 77 | 56 |
| 49 | `PDac` | Acceleration | 加速 | Physical | 78 | 57 |
| 50 | `PDfk` | Free Kicks | 自由踢球 | Technical | 79 | 58 |
| 51 | `PDst` | Strength | 强壮 | Physical | 80 | 59 |
| 52 | `PDsm` | Stamina | 耐力 | Physical | 81 | 60 |
| 53 | `PDpc` | Pace | 速度 | Physical | 82 | 61 |
| 54 | `PDjm` | Jumping Reach | 弹跳高度 | Physical | 83 | 62 |
| 55 | `PDld` | Leadership | 领导力 | Mental | 84 | 63 |
| 56 | `PDdt` | Dirtiness | 肮脏度 | Hidden | 85 | 64 |
| 57 | `PDbl` | Balance | 平衡 | Physical | 86 | 65 |
| 58 | `PDbr` | Bravery | 勇敢 | Mental | 87 | 66 |
| 59 | `PDcy` | Consistency | 稳定性 | Hidden | 88 | 67 |
| 60 | `PDag` | Aggression | 侵略性 | Mental | 89 | 68 |
| 61 | `PDal` | Agility | 灵活 | Physical | 90 | 69 |
| 62 | `PDim` | Important Matches | 重要比赛 | Hidden | 91 | 70 |
| 63 | `PDij` | Injury Proneness | 受伤倾向 | Hidden | 92 | 71 |
| 64 | `PDvt` | Versatility | 多面性 | Hidden | 93 | 72 |
| 65 | `PDnf` | Natural Fitness | 天生体能 | Physical | 94 | 73 |
| 66 | `PDde` | Determination | 决心 | Mental | 95 | 74 |
| 67 | `PDcp` | Composure | 冷静 | Mental | 96 | 75 |
| 68 | `PDcc` | Concentration | 专注 | Mental | 97 | 76 |

---

## 4. 15 个位置与 38 项非球员内部属性

### 4.1 位置（15 字节，posm 枚举）

| 序 | 官方英文名 | 中文含义 | wire | obj |
|---:|---|---|---:|---:|
| 0 | Goalkeeper | 门将 | 29 | 23 |
| 1 | Sweeper | 清道夫 | 30 | 24 |
| 2 | Defender Right | 右后卫 | 31 | 25 |
| 3 | Defender Left | 左后卫 | 32 | 26 |
| 4 | Defender Central | 中后卫 | 33 | 27 |
| 5 | Wing-Back Right | 右翼卫 | 34 | 28 |
| 6 | Wing-Back Left | 左翼卫 | 35 | 29 |
| 7 | Defensive Midfielder | 防守型中场 | 36 | 30 |
| 8 | Midfielder Right | 右中场 | 37 | 31 |
| 9 | Midfielder Left | 左中场 | 38 | 32 |
| 10 | Midfielder Central | 中中场 | 39 | 33 |
| 11 | Attacking Midfielder Right | 右攻击型中场 | 40 | 34 |
| 12 | Attacking Midfielder Left | 左攻击型中场 | 41 | 35 |
| 13 | Attacking Midfielder Central | 中攻击型中场 | 42 | 36 |
| 14 | Striker | 前锋 | 43 | 37 |

### 4.2 38 项非球员内部属性（`NDxx`）

| 4CC | 官方英文名 | 中文含义 | obj | 状态 |
|---|---|---|---:|---|
| `NDat` | Attacking | 进攻训练 | 8 | verified |
| `NDbs` | Business | 商业 | 9 | verified |
| `NDdi` | Directness | 直接性 | 11 | verified |
| `NDld` | Authority | 权威 | 12 | verified |
| `NDin` | Interference | 干预/换人 | 14 | verified |
| `NDpt` | Patience | 耐心 | 17 | verified |
| `NDpr` | Line Of Engagement | 行的参与 | 18 | verified |
| `NDrs` | Resources | 资源/组队 | 19 | verified |
| `NDwy` | Working With Youngsters | 青训培养 | 20 | verified |
| `NDde` | Determination | 决心 | 21 | verified |
| `NDbp` | Buying Players | 引援 | 22 | verified |
| `NDmg` | Mind Games | 心理战 | 23 | verified |
| `NDmm` | People Management | 人物管理 | 38 | verified |
| `NDmo` | Motivating | 激励 | 39 | verified |
| `NDph` | Physiotherapy | 理疗 | 40 | verified |
| `NDtk` | Tactical Knowledge | 战术知识 | 41 | verified |
| `NDca` | Coaching Attacking | 进攻训练 | 42 | verified |
| `NDdf` | Coaching Defending | 防守训练 | 43 | verified |
| `NDfi` | Coaching Fitness | 体能训练 | 44 | verified |
| `NDmn` | Coaching Possession | 教练属性控球 | 45 | verified |
| `NDth` | Coaching Technical | 技术训练 | 46 | verified |
| `NDtc` | Coaching Tactical | 战术训练 | 47 | verified |
| `NDda` | Physicality Of Play | 身体对抗的比赛 | 48 | verified |
| `NDvr` | Versatility | 多面性 | 51 | verified |
| `NDjd` | Judging Player Data | 判断球员数据 | 52 | verified |
| `NDim` | Sports Science | 体育科学 | 55 | verified |
| `NDec` | Eccentricity | 古怪 | 56 | unknown |
| `NDjs` | Judging Staff Ability | 判断职员能力 | 58 | verified |
| `NDsp` | Coaching Set Pieces | 定位球训练 | 59 | verified |
| `NDfx` | Flexibility | 灵活性 | 29 | verified |
| `NDgs` | Coaching Goakeeping | 教练属性守门（原拼写错误） | 35 | verified |
| `NDht` | Hardness of Training | 训练强度 | 30 | verified |
| `NDja` | Judging Player Ability | 判断球员能力 | 36 | verified |
| `NDjp` | Judging Player Potential | 判断球员潜力 | 37 | verified |
| `NDdp` | Depth | 深度 | 27 | verified |
| `NDwd` | Width | 宽度 | 33 | verified |
| `NDto` | Tempo | 节奏 | 32 | verified |
| `NDsr` | Squad Rotation | 阵容轮换 | 31 | verified |

---

## 5. 34 项教练公开属性

| 4CC | 官方英文名 | 中文含义 | 内部孪生 | 状态 |
|---|---|---|---|---|
| `Ncha` | Coaching Attacking | 进攻训练 | NDca | verified |
| `Nchd` | Coaching Defending | 防守训练 | NDdf | verified |
| `Nchf` | Coaching Fitness | 体能训练 | NDfi | verified |
| `Nchm` | Coaching Mental | 精神训练 | NDmn | verified |
| `Ncte` | Coaching Technical | 技术训练 | NDth | verified |
| `Ncta` | Coaching Tactical | 战术训练 | NDtc | verified |
| `Ncsp` | Coaching Set Pieces | 定位球训练 | NDsp | verified |
| `Npgh` | GK Handling | 门将手控球 | — | get_only_set_held |
| `Npgd` | GK Distribution | 门将分球 | — | get_only_set_held |
| `Npgs` | GK Shot Stopping | 门将扑救 | NDgs | verified |
| `Npja` | Judging Player Ability | 判断球员能力 | NDja | verified |
| `Npjp` | Judging Player Potential | 判断球员潜力 | NDjp | verified |
| `Npmm` | Man Management | 人员管理 | NDmm | verified |
| `Npmo` | Motivating | 激励 | NDmo | verified |
| `Npph` | Physiotherapy | 理疗 | NDph | verified |
| `Nptk` | Tactical Knowledge | 战术知识 | NDtk | verified |
| `Npld` | Level of Discipline | 纪律管理 | NDld | verified |
| `Npwy` | Working With Youngsters | 青训培养 | NDwy | verified |
| `Npde` | Determination | 决心 | NDde | verified |
| `Natt` | Attacking | 进攻训练 | NDat | verified |
| `Ndir` | Directness | 直接性 | NDdi | verified |
| `Nint` | Interference / Use of Subs | 干预/使用替补 | NDin | verified |
| `Npat` | Patience / Tempo | 耐心/节奏 | NDpt | verified |
| `Npre` | Pressing | 逼抢 | NDpr | verified |
| `Nres` | Resources / Squad Building | 资源/组队 | NDrs | verified |
| `Nbpl` | Buying Players | 引援 | NDbp | verified |
| `Nmig` | Mind Games | 心理战 | NDmg | verified |
| `Ndep` | Depth | 深度 | NDdp | verified |
| `Nfla` | Flamboyancy | 华丽度 | — | get_only_set_held |
| `Nflx` | Flexibility | 灵活性 | NDfx | verified |
| `Nhat` | Hardness of Training | 训练强度 | NDht | verified |
| `Nrot` | Squad Rotation | 阵容轮换 | NDsr | verified |
| `Ntem` | Tempo | 节奏 | NDto | verified |
| `Nwid` | Width | 宽度 | NDwd | verified |

---

## 6. FM27 新增 schema 字段（74 / 22 / 18）

### 球员新增 74 项

| 4CC | 官方英文名 | 中文含义 | 状态 |
|---|---|---|---|
| `ORLS` | OOP Role Scores | 无球角色评分 | xml_named |
| `PCON` | Consistency | 稳定性 | xml_named |
| `PCRI` | Current Reputation | 当前声望 | xml_named |
| `PHRI` | Home Reputation | 国内声望 | xml_named |
| `PMdf` | Demands to Take Free Kicks | 要求主罚任意球 | xml_named |
| `PMdp` | Demands to Take Penalties | 要求主罚点球 | xml_named |
| `PRae` | Aerial Ability (Recommended Based On Height) | 制空能力（按身高推荐） | xml_named |
| `PRjm` | Jumping Reach (Recommended Based On Height) | 弹跳高度（按身高推荐） | xml_named |
| `PWRI` | World Reputation | 世界声望 | xml_named |
| `Paab` | Aerial Reach | 制空范围 | xml_named |
| `Pacc` | Acceleration | 加速 | xml_named |
| `Pagg` | Aggression | 侵略性 | xml_named |
| `Pagi` | Agility | 灵活 | xml_named |
| `Pant` | Anticipation | 预判 | xml_named |
| `Pbal` | Balance | 平衡 | xml_named |
| `Pbnd` | Number of Days | 号码的天数 | xml_named |
| `Pbng` | Number Matches | 号码比赛 | xml_named |
| `Pbra` | Bravery | 勇敢 | xml_named |
| `PbsT` | Ban Type | 禁赛类型 | xml_named |
| `Pbsc` | Competition | 赛事 | xml_named |
| `Pbsd` | Start Date | 开始日期 | xml_named |
| `Pbsn` | Nation | 国家 | xml_named |
| `Pbst` | Team Type | 球队类型 | xml_named |
| `Pcmp` | Composure | 冷静 | xml_named |
| `Pcnt` | Concentration | 专注 | xml_named |
| `Pcoa` | Command Of Area | 禁区指挥 | xml_named |
| `Pcom` | Communication | 沟通 | xml_named |
| `Pcon` | Overall Physical Condition | 总体身体状况 | xml_named |
| `Pcor` | Corners | 角球 | xml_named |
| `Pcre` | Vision | 视野 | xml_named |
| `Pcro` | Crossing | 传中 | xml_named |
| `Pdec` | Decisions | 决断 | xml_named |
| `Pdet` | Determination | 决心 | xml_named |
| `Pdir` | Dirtiness | 肮脏度 | xml_named |
| `Pdri` | Dribbling | 盘带 | xml_named |
| `Pecc` | Eccentricity | 古怪 | xml_named |
| `Pfin` | Finishing | 射门 | xml_named |
| `Pfit` | Match Sharpness | 比赛锐度 | xml_named |
| `Pfla` | Flair | 才华 | xml_named |
| `Pfrk` | Free Kicks | 自由踢球 | xml_named |
| `Pfrs` | First Touch | 停球 | xml_named |
| `Phan` | Handling | 手控球 | xml_named |
| `Phea` | Heading | 头球 | xml_named |
| `Phei` | Height | 高度 | xml_named |
| `Pibl` | Bans | 禁赛 | xml_named |
| `Pimp` | Important Matches | 重要比赛 | xml_named |
| `Pinf` | Leadership | 领导力 | xml_named |
| `Pipr` | Injury Proneness | 受伤倾向 | xml_named |
| `Pjad` | Fatigue | 疲劳 | xml_named |
| `Pjum` | Jumping Reach | 弹跳高度 | xml_named |
| `Pkic` | Kicking | 开球 | xml_named |
| `Plft` | Left Foot | 左脚 | xml_named |
| `Plsh` | Long Shots | 远射 | xml_named |
| `Plth` | Long Throws | 长距离界外球 | xml_named |
| `Pmar` | Marking | 盯人 | xml_named |
| `Pnft` | Natural Fitness | 天生体能 | xml_named |
| `Pooo` | One On Ones | 单刀 | xml_named |
| `Potb` | Off The Ball | 无球跑动 | xml_named |
| `Ppac` | Pace | 速度 | xml_named |
| `Ppas` | Passing | 传球 | xml_named |
| `Ppen` | Penalty Taking | 点球 | xml_named |
| `Ppsn` | Positioning | 位置感 | xml_named |
| `Pref` | Reflexes | 反应 | xml_named |
| `Prft` | Right Foot | 右脚 | xml_named |
| `Prou` | Rushing Out (Tendency) | 出击（倾向） | xml_named |
| `Psta` | Stamina | 耐力 | xml_named |
| `Pstr` | Strength | 强壮 | xml_named |
| `Ptac` | Tackling | 抢断 | xml_named |
| `Ptec` | Technique | 技术 | xml_named |
| `Pthr` | Throwing | 掷球 | xml_named |
| `Pttp` | Punching (Tendency) | 击球（倾向） | xml_named |
| `Ptwr` | Teamwork | 团队合作 | xml_named |
| `Pver` | Versatility | 多面性 | xml_named |
| `Pwkr` | Work Rate | 工作投入 | xml_named |

### 人物新增 22 项

| 4CC | 官方英文名 | 中文含义 | 状态 |
|---|---|---|---|
| `FNcn` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `FNid` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `FNin` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `LCTW` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `PINC` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `Pabl` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `Parr` | Active Relegation Release Clause | 生效的降级解约条款 | xml_named |
| `Pbdt` | Body Type | 体型 | xml_named |
| `PcRf` | Committee Assigned Minimum Fee Release Clause | 委员会设定的最低解约金 | xml_named |
| `Pcst` | Contract Status | 合同状态 | xml_named |
| `PeBi` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `Pnat` | Nationality | 国籍 | xml_named |
| `Pnpa` | Active Non Promotion Release Clause | 活动非升级解约条款 | xml_named |
| `Preg` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `Puop` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `Putp` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `Pwhj` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `SNcn` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `SNid` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `SNin` | — | （schema 新增但 FM27 XML 未给出英文名） | internal_no_xml_name |
| `abaw` | Award | 奖项 | xml_named |
| `abch` | Cash | 现金 | xml_named |

### 非球员新增 18 项

| 4CC | 官方英文名 | 中文含义 | 状态 |
|---|---|---|---|
| `Cipp` | Position (In Possession) | 位置（有球） | xml_named |
| `Cipr` | Role (In Possession) | 角色（有球） | xml_named |
| `Copp` | Position (Out of Possession) | 位置（无球） | xml_named |
| `Copr` | Role (Out of Possession) | 角色（无球） | xml_named |
| `N100` | Have experienced leaders in squad | 有有经验领导者在…中阵容 | xml_named |
| `NT97` | Use inside footed wingers | 使用内部惯用脚边锋 | xml_named |
| `NT98` | Use buyback clauses | 使用回购条款 | xml_named |
| `NT99` | Sign versatile players | 签约多面手球员 | xml_named |
| `NcrI` | Current Reputation | 当前声望 | xml_named |
| `NhmI` | Home Reputation | 国内声望 | xml_named |
| `NpCw` | Side of Game Currently Working In | 当前工作区域 | xml_named |
| `NpGw` | Side of Game Willing to Work | 愿意工作的区域 | xml_named |
| `NwrI` | World Reputation | 世界声望 | xml_named |
| `Opaf` | Attacking Formation (Out of Possession) | 进攻阵型(出的控球) | xml_named |
| `Opdf` | Defensive Formation (Out of Possession) | 防守阵型(出的控球) | xml_named |
| `Spdl` | Preferred Set Piece Defending Free Kicks | 偏好设置定位球防守自由踢球 | xml_named |
| `oopF` | Preferred Formation (Out of Possession) | 偏好阵型(出的控球) | xml_named |
| `oopS` | Second Preferred Formation (Out of Possession) | 第二偏好阵型(出的控球) | xml_named |

---

## 7. 15 个 FM27 硬枚举

| 代码 | 中文说明 | XML 状态 | FM24 值数 | 整数映射 | 判定 |
|---|---|---|---:|---:|---|
| `Posi` | 位置位掩码枚举 | missing | 15 | — | registered_runtime_loaded |
| `afms` | 阵型/风格（攻击） | missing | 38 | 2 | l3_int_mapping_extracted |
| `crrp` | 合同/角色相关枚举 | empty_placeholder | 20 | — | registered_runtime_loaded |
| `dfms` | 阵型/风格（防守） | missing | 19 | 3 | l3_int_mapping_extracted |
| `foms` | 阵型/风格（组织） | missing | 32 | 0 | l3_int_mapping_extracted |
| `mdbj` | 媒体/记者相关枚举 | empty_placeholder | 177 | — | registered_runtime_loaded |
| `mdjc` | 媒体/记者相关枚举 | empty_placeholder | 87 | — | registered_runtime_loaded |
| `mdjz` | 媒体/记者相关枚举 | empty_placeholder | 178 | — | registered_runtime_loaded |
| `mdnj` | 媒体/记者相关枚举 | empty_placeholder | 85 | — | registered_runtime_loaded |
| `mj+c` | 媒体/记者相关枚举 | empty_placeholder | 179 | — | registered_runtime_loaded |
| `nprl` | 非球员相关枚举 | missing | 44 | — | registered_runtime_loaded |
| `ovrl` | 总体评分枚举 | missing | 45 | — | registered_runtime_loaded |
| `pfms` | 阵型/风格（控球） | missing | 32 | 0 | l3_int_mapping_extracted |
| `sfms` | 阵型/风格（防守站位） | missing | 32 | 1 | l3_int_mapping_extracted |
| `subs` | 替补规则 | missing | 82 | — | registered_runtime_loaded |

已提取的 L3 整数映射：`afms`=2、`dfms`=3、`foms`=0、`pfms`=0、`sfms`=1。

---

## 8. 36 个内部持久化偏移

共 36 个偏移 / 432 次读取，
全部为 `internal_persisted_field`（编辑器无 4CC 命名，不臆造业务含义）：

> **口径说明**：早期设计稿曾写“31 个游戏内部持久化偏移”，但 ext3
> `goal2_wire_closure_v2` 实际关闭的是 **36 个 distinct table offsets**（对应 31 个 caller VAs）。
> 本词典以 ext3 实际 36 条 cluster 为准，同时关闭全部 432 条无 4CC 读取。

| 表 | 行类 | 偏移 | 读取数 | 语义标签 | 依据 |
|---|---|---:|---:|---|---|
| client/9 | NATIONAL_TEAM_CONTAINER | 0x880 | 12 | natc_byte_run_Nffm_Nfap_a | client/9 shares the server reader 0x140ad46f0; identical offset 0x880. u8 at a1+2176 inside the run Nffm(0x87f |
| client/9 | NATIONAL_TEAM_CONTAINER | 0x881 | 12 | natc_byte_run_Nffm_Nfap_b | client/9 shares the server reader 0x140ad46f0; identical offset 0x881. u8 at a1+2177; handler never touches it |
| client/9 | NATIONAL_TEAM_CONTAINER | 0x87b | 12 | natc_byte_pair_before_Ngim_a | client/9 shares the server reader 0x140ad46f0; identical offset 0x87b. u8 at a1+2171 immediately before Ngim(0 |
| client/9 | NATIONAL_TEAM_CONTAINER | 0x887 | 12 | natc_byte_run_Nfml_Natt_a | client/9 shares the server reader 0x140ad46f0; identical offset 0x887. u8 at a1+2183 between Nfml(0x886, Forei |
| client/9 | NATIONAL_TEAM_CONTAINER | 0x888 | 12 | natc_byte_run_Nfml_Natt_b | client/9 shares the server reader 0x140ad46f0; identical offset 0x888. u8 at a1+2184; the NTC handler case lis |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x880 | 12 | natc_byte_run_Nffm_Nfap_a | u8 at a1+2176 inside the run Nffm(0x87f)..Nfap(0x883); NTC handler 140adcea0.c writes 2175 (Nffm) but never 21 |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x881 | 12 | natc_byte_run_Nffm_Nfap_b | u8 at a1+2177; handler never touches it. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x87b | 12 | natc_byte_pair_before_Ngim_a | u8 at a1+2171 immediately before Ngim(0x87d, Game Importance). |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x887 | 12 | natc_byte_run_Nfml_Natt_a | u8 at a1+2183 between Nfml(0x886, Foreign Manager Likelihood) and Natt(0x889, Attacking); handler writes 2182  |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x888 | 12 | natc_byte_run_Nfml_Natt_b | u8 at a1+2184; the NTC handler case list jumps from 2182 (Nfml) to 2185 (Natt) - read by the wire reader only. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x820 | 12 | natc_ext_u32_block_0 | first of seven u32s read right after the named run Nfay/Nfdy/Nafy/NYRt (0x864-0x86c); whole >=0x7b6 region is  |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x824 | 12 | natc_ext_u32_block_1 | u32 block member; FM27-new region. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x828 | 12 | natc_ext_u32_block_2 | u32 block member; FM27-new region. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x82c | 12 | natc_ext_u32_block_3 | u32 block member; FM27-new region. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x830 | 12 | natc_ext_u32_block_4 | u32 block member; FM27-new region. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x834 | 12 | natc_ext_u32_block_5 | u32 block member; FM27-new region. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x838 | 12 | natc_ext_u32_block_6 | u32 block member; FM27-new region. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x83e | 12 | natc_ext_flag_byte_a | u8 at a1+2110 between the u16 tail and 0x83f. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x83c | 12 | natc_ext_u16_tail | u16 read at a1+2108 closing the a7 block before the heap-array list section (a1+424/432/440 pointers). |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x83f | 12 | natc_ext_flag_byte_b | u8 at a1+2111 ending the a7 fixed block. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x840 | 12 | natc_list_region_u32_a | u32 at a1+2112 read after the transfer-preference/agreement list region (PREF vectors); no handler 4CC anywher |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x844 | 12 | natc_list_region_u32_b | u32 at a1+2116, partner of 0x840 in the same read run. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x86a | 12 | natc_interleaved_u16_before_NYRt | u16 at a1+2154 sits between Nafy(0x868, Year Association Formed) and NYRt(0x86c, Youth Rating) in the same rea |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x87c | 12 | natc_byte_pair_before_Ngim_b | u8 at a1+2172, partner of 0x87b. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x882 | 12 | natc_byte_run_Nffm_Nfap_c | u8 at a1+2178; handler never touches it. |
| server/9 | NATIONAL_TEAM_CONTAINER | 0x86e | 12 | natc_interleaved_u16_after_NYRt | u16 read directly after NYRt(0x86c). |
| server/24 | NATIONAL_TEAM | 0xbc | 12 | nat_variant_u32_after_TCng | u32 slot between TCng(0xb8) and TCsn(0xc0) of the national prefix; same offset already present in FM24 wire (0 |
| server/24 | NATIONAL_TEAM | 0xd4 | 12 | nat_variant_u32_before_Cnat | u32 slot between TCln upper half (0xcc) and Cnat(0xd8); present and unnamed in FM24 wire too (0x141053830). |
| server/24 | NATIONAL_TEAM | 0xe5 | 12 | nat_variant_flag_byte_1 | flag byte block 0xe4..0xe7; FM24 wire has identical 0xe5 read (0x141053925); no editor 4CC in either version. |
| server/24 | NATIONAL_TEAM | 0xe6 | 12 | nat_variant_flag_byte_2 | flag byte block; FM24 same-offset read (0x141053944). |
| server/24 | NATIONAL_TEAM | 0xea | 12 | nat_variant_flag_byte_4 | byte after 0xe8(Cbni slot); FM24 used 0xe3 for this role; FM27 shifted the flag run by one. |
| server/24 | NATIONAL_TEAM | 0xe9 | 12 | nat_variant_compat_byte | version-compat byte: 'if < 0xE94: *(a1+233) = *(a1+234) else read' - a FM27 migration shim, inherently 4CC-les |
| server/24 | NATIONAL_TEAM | 0xeb | 12 | nat_variant_flag_byte_5 | FM27 flag byte (a1+235), extends FM24's e3..e7 run. |
| server/24 | NATIONAL_TEAM | 0xec | 12 | nat_variant_flag_byte_6 | FM27 flag byte (a1+236), extends FM24's e3..e7 run. |
| server/24 | NATIONAL_TEAM | 0xe7 | 12 | nat_variant_flag_byte_3 | flag byte block; FM24 same-offset read (0x141053963); FM27 reader reads it last in the byte run (a1+231). |
| server/24 | NATIONAL_TEAM | 0xdc | 12 | nat_variant_u32_version_gated | reader line 'if ( *(_WORD *)(a4 + 1824) >= 0xE93u )' guards the a1+220 read: a field added by the FM27 save bu |

---

## 9. 79 张编号表全量索引

| 表 | 类别 | 中文 | 行数 | wire 字段 | 具名 | 内部 | 不同 4CC |
|---|---|---|---:|---:|---:|---:|---:|
| `client/0` | AWARD | 奖项 | 3902 | 336 | 312 | 0 | 26 |
| `client/2` | CITY | 城市 | 58475 | 72 | 60 | 0 | 6 |
| `client/3` | CLUB | 俱乐部 | 100432 | 36 | 12 | 0 | 3 |
| `client/5` | CONTINENT | 大洲 | 7 | 56 | 56 | 0 | 3 |
| `client/6` | INJURY | 伤病 | 136 | 48 | 48 | 0 | 4 |
| `client/7` | MEDIA_SOURCE | 媒体来源 | 180 | 60 | 48 | 0 | 5 |
| `client/8` | LANGUAGE | 语言 | 126 | 96 | 72 | 0 | 7 |
| `client/9` | NATIONAL_TEAM_CONTAINER | 国家队容器 | 502 | 216 | 132 | 60 | 13 |
| `client/10` | NATION | 国家 | 251 | 204 | 180 | 0 | 7 |
| `client/18` | DERBY | 德比 | 1681 | 84 | 72 | 0 | 4 |
| `client/19` | REGION | 地区 | 28 | 204 | 204 | 0 | 4 |
| `client/21` | STADIUM | 球场 | 52406 | 84 | 72 | 0 | 7 |
| `client/22` | STADIUM_CHANGE | 球场变更 | 691 | 12 | 12 | 0 | 1 |
| `client/23` | STAGE_NAME | 阶段名称 | 288 | 24 | 12 | 0 | 2 |
| `client/25` | COMP | 赛事 | 8084 | 552 | 528 | 0 | 16 |
| `client/27` | WEATHER | 天气 | 398 | 1104 | 1092 | 0 | 90 |
| `client/35` | PLAYER_TYPE | 球员类型 | 924 | 36 | 0 | 0 | 2 |
| `client/41` | CURRENCY_RECORD | 货币 | 173 | 24 | 12 | 0 | 2 |
| `client/47` | LOCAL_REGION | 本地地区 | 2532 | 180 | 156 | 0 | 4 |
| `client/56` | AGREEMENT | 协议 | 6 | 6 | 0 | 0 | 1 |
| `server/0` | AWARD | 奖项 | 3902 | 336 | 312 | 0 | 26 |
| `server/2` | CITY | 城市 | 58475 | 72 | 60 | 0 | 6 |
| `server/3` | CLUB | 俱乐部 | 100432 | 84 | 24 | 0 | 6 |
| `server/5` | CONTINENT | 大洲 | 7 | 56 | 56 | 0 | 3 |
| `server/6` | INJURY | 伤病 | 136 | 300 | 288 | 0 | 21 |
| `server/7` | MEDIA_SOURCE | 媒体来源 | 180 | 96 | 84 | 0 | 8 |
| `server/8` | LANGUAGE | 语言 | 126 | 96 | 72 | 0 | 7 |
| `server/9` | NATIONAL_TEAM_CONTAINER | 国家队容器 | 502 | 1200 | 864 | 252 | 33 |
| `server/10` | NATION | 国家 | 251 | 492 | 252 | 0 | 10 |
| `server/12` | STARTING_AWARD_HISTORY | 初始奖项历史 | 33608 | 228 | 228 | 0 | 19 |
| `server/18` | DERBY | 德比 | 1681 | 84 | 72 | 0 | 4 |
| `server/19` | REGION | 地区 | 28 | 228 | 228 | 0 | 4 |
| `server/21` | STADIUM | 球场 | 52406 | 492 | 456 | 0 | 36 |
| `server/22` | STADIUM_CHANGE | 球场变更 | 691 | 216 | 216 | 0 | 18 |
| `server/23` | STAGE_NAME | 阶段名称 | 288 | 24 | 12 | 0 | 2 |
| `server/24` | TEAM | 球队 | 100930 | 432 | 156 | 120 | 24 |
| `server/25` | COMP | 赛事 | 8084 | 732 | 696 | 0 | 22 |
| `server/26` | COMP_HISTORY_RECORD | 赛事历史记录 | 111809 | 216 | 216 | 0 | 18 |
| `server/27` | WEATHER | 天气 | 398 | 1104 | 1092 | 0 | 90 |
| `server/29` | STARTING_LOAN | 初始租借 | 11796 | 252 | 192 | 0 | 16 |
| `server/30` | STARTING_INJURY | 初始伤病 | 104712 | 96 | 84 | 0 | 8 |
| `server/31` | STARTING_CONFIDENCE | 初始信心 | 27632 | 36 | 0 | 0 | 2 |
| `server/32` | STARTING_FUTURE_TRANSFER | 初始未来转会 | 144 | 156 | 120 | 0 | 11 |
| `server/33` | STARTING_CLUB_DEBT | 初始俱乐部债务 | 35522 | 228 | 168 | 0 | 19 |
| `server/34` | STARTING_TEAM_CUP_HISTORY | 初始球队杯赛历史 | 9097 | 72 | 72 | 0 | 5 |
| `server/35` | PLAYER_TYPE | 球员类型 | 924 | 36 | 0 | 0 | 2 |
| `server/36` | STARTING_MANAGER_HOF_RECORD | 初始主教练名人堂记录 | 8276 | 24 | 0 | 0 | 2 |
| `server/37` | STARTING_TEAM_LEAGUE_HISTORY | 初始球队联赛历史 | 558864 | 144 | 144 | 0 | 11 |
| `server/38` | STARTING_BAN | 初始禁赛 | 3577 | 96 | 84 | 0 | 8 |
| `server/39` | STARTING_AVERAGE_POINTS | 初始平均积分 | 127 | 24 | 24 | 0 | 2 |
| `server/41` | CURRENCY_RECORD | 货币 | 173 | 24 | 12 | 0 | 2 |
| `server/42` | STARTING_RETIREMENT | 初始退役 | 19641 | 48 | 48 | 0 | 4 |
| `server/43` | STARTING_MONTHLY_INSTALLMENT | 初始分期付款 | 1290 | 84 | 72 | 0 | 6 |
| `server/45` | STARTING_RECORD | 初始记录 | 99066 | 216 | 156 | 0 | 18 |
| `server/46` | STARTING_DRAFT_TRANSFER | 初始选秀转会 | 7 | 42 | 0 | 0 | 2 |
| `server/47` | LOCAL_REGION | 本地地区 | 2532 | 180 | 156 | 0 | 4 |
| `server/48` | STARTING_RECORD | 初始记录 | 5974 | 216 | 156 | 0 | 18 |
| `server/49` | STARTING_PERSON_HISTORY | 初始人物历史 | 1038650 | 48 | 48 | 0 | 4 |
| `server/50` | STARTING_MLS_TRADED_SLOT | 初始 MLS 交易席位 | 69 | 60 | 0 | 0 | 2 |
| `server/51` | STARTING_MLS_GENERAL_ALLOCATION_MONEY | 初始 MLS 常规分配资金 | 31 | 48 | 0 | 0 | 2 |
| `server/52` | STARTING_PLAYER_HAPPINESS | 初始球员满意度 | 0 | 0 | 0 | 0 | 0 |
| `server/56` | AGREEMENT | 协议 | 6 | 6 | 0 | 0 | 1 |
| `server/57` | FIXTURE_NAME | 赛程名称 | 0 | 0 | 0 | 0 | 0 |
| `server/58` | STARTING_WEEKLY_WAGE_CONTRIBUTION | 初始周薪分摊 | 6 | 36 | 36 | 0 | 4 |
| `server/59` | STARTING_MEDIA_EXPECTATIONS | 初始媒体预期 | 11226 | 24 | 0 | 0 | 2 |
| `server/60` | STARTING_MLS_TARGETED_ALLOCATION_MONEY | 初始 MLS 定向分配资金 | 61 | 48 | 24 | 0 | 4 |
| `server/61` | STARTING_ITALIAN_SERIE_A_CLUB_THAT_FREED_UP_NON_EU_SLOT | 释放非欧盟名额的意甲俱乐部 | 0 | 0 | 0 | 0 | 0 |
| `server/62` | STARTING_RESERVE_TEAM | 初始预备队 | 41414 | 108 | 96 | 0 | 9 |
| `server/63` | STARTING_ITALIAN_SERIE_A_CLUB_NON_EU_SLOTS_NUMBER | 意甲俱乐部非欧盟名额数 | 2 | 8 | 0 | 0 | 2 |
| `server/64` | STARTING_CLUB_STAFF_JOB_STATUS | 初始俱乐部职员职位状态 | 8728 | 48 | 0 | 0 | 2 |
| `server/65` | STARTING_NEWGEN_PARAMETER | 初始随机球员参数 | 2663 | 72 | 72 | 0 | 6 |
| `server/66` | STARTING_CLUB_TRANSFER_PREFERENCE | 初始俱乐部转会偏好 | 901 | 72 | 60 | 0 | 6 |
| `server/67` | STARTING_NEWGEN_PARAMETER | 初始随机球员参数 | 6767 | 72 | 72 | 0 | 6 |
| `server/68` | STARTING_NEWGEN_PARAMETER | 初始随机球员参数 | 253 | 72 | 72 | 0 | 6 |
| `server/69` | STARTING_NEWGEN_PARAMETER | 初始随机球员参数 | 788 | 72 | 72 | 0 | 6 |
| `server/70` | STARTING_VISION_OBJECTIVE | 初始愿景目标 | 13408 | 132 | 120 | 0 | 11 |
| `server/71` | STARTING_PAST_TRANSFER | 初始过往转会 | 581205 | 72 | 60 | 0 | 6 |
| `server/72` | STARTING_PAST_TRADE | 初始过往交易 | 459 | 36 | 24 | 0 | 3 |
| `server/73` | STARTING_ITALIAN_SERIE_A_NON_EU_PLAYER_SIGNED_FOR_RESTRICTED_SLOT | 受限名额签下的意甲非欧盟球员 | 0 | 0 | 0 | 0 | 0 |

---

## 10. CLI 检索用法

```powershell
# 构建 JSON + Markdown + DONE
py -V:3.12 -B scripts/w3_13_field_dictionary.py --build

# 按 4CC / 英文名 / 中文关键词检索
py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup TCrp
py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup Finishing
py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup 声望

# 列出整张编号表的具名字段
py -V:3.12 -B scripts/w3_13_field_dictionary.py table 3
py -V:3.12 -B scripts/w3_13_field_dictionary.py table CLUB

# 自检
py -V:3.12 -B scripts/w3_13_field_dictionary.py --selftest
```

---

机读版：`reports/fm27_field_dictionary.json`。

---

## 11. XML 有定义但 wire 未读取的字段

共 1,697 个。这些 4CC 在 FM27 官方编辑器 schema 中有正式英文名，
但 79 张编号表的 wire 读取链中不出现（由编辑器 UI 或其它子系统消费）。
它们**不是**未知字段，不能当内部偏移处理。

按 db entity 分布（前 20）：

| entity | 字段数 |
|---|---:|
| `pers` | 622 |
| `(no db entity)` | 451 |
| `club` | 382 |
| `comp` | 204 |
| `natc` | 136 |
| `nati` | 22 |
| `stad` | 22 |
| `team` | 17 |
| `awar` | 16 |
| `drbr` | 14 |
| `cont` | 13 |
| `mdso` | 13 |
| `city` | 12 |
| `inju` | 10 |
| `lcrg` | 9 |
| `stgn` | 9 |
| `agrm` | 7 |
| `dscr` | 7 |
| `lang` | 7 |
| `regi` | 6 |

<details><summary>展开全部字段</summary>

| 4CC | 官方英文名 | 中文含义 | XML | entity |
|---|---|---|---|---|
| `PDac` | Acceleration | 加速 | editor/format/database/player.xml | pers |
| `Pacc` | Acceleration | 加速 | editor/format/database/player.xml | pers |
| `Pacl` | Achievements | 成就 | editor/format/database/person.xml | pers |
| `Pnpa` | Active Non Promotion Release Clause | 活动非升级解约条款 | editor/format/database/person.xml | pers |
| `Parr` | Active Relegation Release Clause | 生效的降级解约条款 | editor/format/database/person.xml | pers |
| `Pada` | Adaptability | 适应力 | editor/format/database/person.xml | pers |
| `PElg` | Additional Languages | 附加语言 | editor/format/database/person.xml | pers |
| `AXML` | Advanced Rules | 高级规则 | editor/format/format.xml | comp, cont, natc, nati |
| `PDae` | Aerial Ability | 制空能力 | editor/format/database/player.xml | pers |
| `PRae` | Aerial Ability (Recommended Based On Height) | 制空能力（按身高推荐） | editor/format/database/player.xml | pers |
| `Paab` | Aerial Reach | 制空范围 | editor/format/database/player.xml | pers |
| `affl` | Affiliated Club | 关联的俱乐部 | editor/format/database/club.xml |  |
| `Csaf` | Affluence | 富裕度 | editor/format/database/club.xml | club |
| `Page` | Age | 年龄 | editor/format/database/person.xml | pers |
| `sage` | Age | 年龄 | editor/format/database/stadium.xml |  |
| `Pagt` | Agent | 经纪人 | editor/format/database/person.xml | pers |
| `Pahd` | Agent Hired Date | 经纪人聘用日期 | editor/format/database/person.xml | pers |
| `PDag` | Aggression | 侵略性 | editor/format/database/player.xml | pers |
| `Pagg` | Aggression | 侵略性 | editor/format/database/player.xml | pers |
| `PDal` | Agility | 灵活 | editor/format/database/player.xml | pers |
| `Pagi` | Agility | 灵活 | editor/format/database/player.xml | pers |
| `NGag` | Agreement | 协议 | editor/format/database/nation.xml |  |
| `database_record` | Agreement | 协议 | editor/format/database ui/db record.xml |  |
| `nfra` | Agreement | 协议 | editor/format/database/nation.xml |  |
| `agls` | Agreements | 协议 | editor/format/database ui/db record lists.xml |  |
| `NPAT` | All Attributes | 全部属性 | editor/format/database/non player.xml | pers |
| `PATL` | All Attributes | 全部属性 | editor/format/database/player.xml | pers |
| `alls` | Allocation Money Given | 分配金钱给定 | editor/format/database/club.xml |  |
| `allr` | Allocation Money Received | 分配金钱收到 | editor/format/database/club.xml |  |
| `Ibpg` | Allow To Play With Protective Equipment | 允许至比赛带保护性设备 | editor/format/database/injury.xml | inju |
| `NT75` | Allow creative freedom | 允许创造性自由 | editor/format/database/non player.xml | pers |
| `Oalf` | Allowing Flow | 允许流动性 | editor/format/database/official.xml | pers |
| `AdLe` | Alternative Division Levels | 替代级别等级 | editor/format/database/comp.xml | comp |
| `ktal` | Alternative Kit Number | 替代球衣号码 | editor/format/database/team kit.xml |  |
| `alnm` | Alternative Names | 替代名称 | editor/format/database/alternative names.xml | agrm, awar, city, comp, cont, drbr, dscr, lcrg, natc, nati, regi, stad, stgn |
| `Dasn` | Alternative Short Name | 替代简称名称 | editor/format/database/derby.xml | drbr |
| `Csna` | Alternative Stadium | 替代球场 | editor/format/database/club.xml | club |
| `Salt` | Alternative Stadium | 替代球场 | editor/format/database/club.xml |  |
| `Ca3n` | Alternative Three Letter Name | 替代三字母名称 | editor/format/database/club.xml | club |
| `Pamb` | Ambition | 雄心 | editor/format/database/person.xml | pers |
| `valu` | Amount | 金额 | editor/format/database/national team container.xml |  |
| `apps` | Amount Required | 金额必需 | editor/format/database/club.xml |  |
| `apfr` | Amount So Far | 金额如此远 | editor/format/database/club.xml |  |
| `PDan` | Anticipation | 预判 | editor/format/database/player.xml | pers |
| `Pant` | Anticipation | 预判 | editor/format/database/player.xml | pers |
| `PFap` | Appearance Fee | 出场费用 | editor/format/database/contract.xml | pers |
| `Pcap` | Appearance Fee | 出场费用 | editor/format/database/person.xml | pers |
| `CMAa` | Apps | 出场次数 | editor/format/database/club.xml | club, comp |
| `Ccgv` | Apps | 出场次数 | editor/format/database/person.xml |  |
| `NAgl` | Apps | 出场次数 | editor/format/database/national team container.xml | natc |
| `PLim` | Apps | 出场次数 | editor/format/database/contract.xml |  |
| `PMao` | Argues With Officials | 争执带官员 | editor/format/database/player.xml | pers |
| `PMaa` | Arrives Late In Opposition Area | 到来迟在…中对手区域 | editor/format/database/player.xml | pers |
| `PPwp` | Arrives Without WP | 到来无劳工证 | editor/format/database/person.xml |  |
| `PFab` | Assist Bonus | 助攻奖金 | editor/format/database/contract.xml | pers |
| `PcAb` | Assist Bonus | 助攻奖金 | editor/format/database/person.xml | pers |
| `Ccja` | Assistant Manager | 助理主教练 | editor/format/database/club.xml | club |
| `PPam` | Assistant Manager | 助理主教练 | editor/format/database/person.xml | pers |
| `Pcja` | Assistant Manager | 助理主教练 | editor/format/database/comp.xml | comp |
| `Ccas` | Assists | 助攻 | editor/format/database/person.xml |  |
| `PYgA` | Assists | 助攻 | editor/format/database/contract.xml |  |
| `NDat` | Attacking | 进攻训练 | editor/format/database/non player.xml | pers |
| `Cafo` | Attacking Formation | 进攻阵型 | editor/format/database/club.xml | club |
| `Nafm` | Attacking Formation | 进攻阵型 | editor/format/database/national team container.xml | natc |
| `Npaf` | Attacking Formation | 进攻阵型 | editor/format/database/non player.xml | pers |
| `Opaf` | Attacking Formation (Out of Possession) | 进攻阵型(出的控球) | editor/format/database/non player.xml | pers |
| `Pamc` | Attacking Midfielder Central | 中攻击型中场 | editor/format/database/player.xml | pers |
| `Paml` | Attacking Midfielder Left | 左攻击型中场 | editor/format/database/player.xml | pers |
| `Pamr` | Attacking Midfielder Right | 右攻击型中场 | editor/format/database/player.xml | pers |
| `PMok` | Attempts Overhead Kicks | 尝试过头球踢球 | editor/format/database/player.xml | pers |
| `C2at` | Attendance | 上座 | editor/format/database/club b team.xml | club |
| `C3at` | Attendance | 上座 | editor/format/database/club c team.xml | club |
| `C4at` | Attendance | 上座 | editor/format/database/club d team.xml | club |
| `NT55` | Attire: Casual | 着装:便装 | editor/format/database/non player.xml | pers |
| `NT53` | Attire: Suit | 着装:西装 | editor/format/database/non player.xml | pers |
| `NT54` | Attire: Tracksuit | 着装:运动服 | editor/format/database/non player.xml | pers |
| `author` | Author | 作者 | editor/format/format.xml |  |
| `NDld` | Authority | 权威 | editor/format/database/non player.xml | pers |
| `CAAa` | Average Attendance | 平均上座 | editor/format/database/club.xml | club, comp |
| `HCAa` | Average Attendance | 平均上座 | editor/format/database/comp.xml | comp |
| `LCAa` | Average Attendance | 平均上座 | editor/format/database/comp.xml | comp |
| `Cmtp` | Average Match Ticket Price | 平均比赛球票价格 | editor/format/database/club.xml | club |
| `csap` | Average Points | 平均积分 | editor/format/database/comp.xml | comp |
| `Casp` | Average Season Ticket Price | 平均赛季球票价格 | editor/format/database/club.xml | club |
| `PMaw` | Avoids Using Weaker Foot | 避免使用弱势脚 | editor/format/database/player.xml | pers |
| `abaw` | Award | 奖项 | editor/format/database/contract.xml |  |
| `AWty` | Award Type | 奖项类型 | editor/format/database/award.xml | awar |
| `awls` | Awards | 奖项 | editor/format/database ui/db record lists.xml |  |
| `bost` | Back Of Shirt Style | 后撤的球衣风格 | editor/format/database/team kit.xml |  |
| `ksbg` | Background | 背景 | editor/format/database/team kit.xml |  |
| `AWbc` | Background Colour | 背景颜色 | editor/format/database/award.xml | awar |
| `CTbc` | Background Colour | 背景颜色 | editor/format/database/continent.xml | cont |
| `cbcl` | Background Colour | 背景颜色 | editor/format/database/comp.xml | comp |
| `tbcl` | Background Colour | 背景颜色 | editor/format/database/club.xml | club, natc |
| `Ccba` | Balance | 平衡 | editor/format/database/club.xml | club, team |
| `PDbl` | Balance | 平衡 | editor/format/database/player.xml | pers |
| `Pbal` | Balance | 平衡 | editor/format/database/player.xml | pers |
| `NpBe` | Ban - End Date | 禁赛-结束日期 | editor/format/database/non player.xml | pers |
| `NpBs` | Ban - Start Date | 禁赛-开始日期 | editor/format/database/non player.xml | pers |
| `PbsT` | Ban Type | 禁赛类型 | editor/format/database/player.xml |  |
| `Pbnl` | Bans | 禁赛 | editor/format/database/player.xml | pers |
| `Pibl` | Bans | 禁赛 | editor/format/database/player.xml | pers |
| `Abnt` | Based Nation | 所属国家 | editor/format/database/agent.xml | pers |
| `Pbni` | Based Nation | 所属国家 | editor/format/database/person.xml | pers |
| `Pbrl` | Best Roles | 最佳角色 | editor/format/database/player.xml | pers |
| `0t21` | Between Age Of 0 And 21 Only | 之间年龄的0与21仅 | editor/format/database/person.xml |  |
| `bfat` | Between Age Of 15 And 21 Only | 之间年龄的15与21仅 | editor/format/database/person.xml |  |
| `etto` | Between Age Of 18 And 23 Only | 之间年龄的18与23仅 | editor/format/database/person.xml |  |
| `0t19` | Between Age Of [%number#1] And [%number#2] Only | 之间年龄的[%号码#1]与[%号码#2]仅 | editor/format/database/person.xml |  |
| `Cdri` | Board | 董事会 | editor/format/database/club.xml | club |
| `Nsbc` | Board Confidence | 董事会信心 | editor/format/database/non player.xml | pers |
| `Pbdt` | Body Type | 体型 | editor/format/database/person.xml | pers |
| `PDbr` | Bravery | 勇敢 | editor/format/database/player.xml | pers |
| `Pbra` | Bravery | 勇敢 | editor/format/database/player.xml | pers |
| `PMbb` | Bring Ball Out of Defence | 带来球出的防守 | editor/format/database/player.xml | pers |
| `Agre` | Business | 商业 | editor/format/database/agent.xml | pers |
| `NDbs` | Business | 商业 | editor/format/database/non player.xml | pers |
| `PFbb` | Buy Back Cash | 购买后撤现金 | editor/format/database/person.xml |  |
| `NbPi` | Buyer | 买方 | editor/format/database/nation.xml |  |
| `CHRb` | Buying Club | 购买俱乐部 | editor/format/database/club.xml | club |
| `NHPb` | Buying Club | 购买俱乐部 | editor/format/database/national team container.xml | natc |
| `NHRb` | Buying Club | 购买俱乐部 | editor/format/database/national team container.xml | natc |
| `NMEb` | Buying Club | 购买俱乐部 | editor/format/database/national team container.xml | natc |
| `NDbp` | Buying Players | 引援 | editor/format/database/non player.xml | pers |
| `Ibin` | By Injection | 按注资 | editor/format/database/injury.xml | inju |
| `Ibph` | By Physio | 按理疗师 | editor/format/database/injury.xml | inju |
| `Ibsp` | By Specialist | 按专家 | editor/format/database/injury.xml | inju |
| `PLbr` | Can Be Recalled | 可为召回 | editor/format/database/person.xml | pers |
| `cnst` | Can Name Stadium After Person | 可名称球场之后人物 | editor/format/database/club.xml |  |
| `rnsp` | Can Name Stadium After Person | 可名称球场之后人物 | editor/format/database/club.xml |  |
| `PLoc` | Can Play Against Parent Club | 可比赛对阵母队俱乐部 | editor/format/database/person.xml | pers |
| `PLmc` | Can Play For Parent Club | 可比赛用于母队俱乐部 | editor/format/database/person.xml | pers |
| `PLic` | Can Play In Cup | 可比赛在…中杯赛 | editor/format/database/person.xml | pers |
| `PLcr` | Can Play for Parent Club Reserve Team | 可比赛用于母队俱乐部预备队球队 | editor/format/database/person.xml | pers |
| `PLcm` | Can Play for Parent Club in Cup Matches | 可比赛用于母队俱乐部在…中杯赛比赛 | editor/format/database/person.xml | pers |
| `AWop` | Can Vote For Own Player | 可投票用于自己的球员 | editor/format/database/award.xml | awar |
| `cpsd` | Cannot Play In Same Division | 不可比赛在…中相同级别 | editor/format/database/club.xml |  |
| `csln` | Cannot Speak Language | 不可会说语言 | editor/format/database/person.xml |  |
| `capc` | Capacity | 容量 | editor/format/database/stadium.xml |  |
| `Scpc` | Capacity Changes | 容量变更 | editor/format/database/stadium.xml | stad |
| `capa` | Capped Amount | 上限金额 | editor/format/database/nation.xml |  |
| `Tcap` | Captain | 队长 | editor/format/database/club.xml | club, natc |
| `Pcpl` | Career Plans | 生涯计划 | editor/format/database/person.xml | pers |
| `Ccbv` | Cash | 现金 | editor/format/database/person.xml |  |
| `PWgC` | Cash | 现金 | editor/format/database/contract.xml |  |
| `PYgC` | Cash | 现金 | editor/format/database/contract.xml |  |
| `PZgC` | Cash | 现金 | editor/format/database/contract.xml |  |
| `abch` | Cash | 现金 | editor/format/database/contract.xml |  |
| `cbch` | Cash | 现金 | editor/format/database/contract.xml |  |
| `Ccri` | Chairperson | 主席 | editor/format/database/club.xml |  |
| `PPch` | Chairperson | 主席 | editor/format/database/person.xml | pers |
| `Chti` | Chairperson Title | 主席头衔 | editor/format/database/club.xml | club |
| `dbch` | Changes | 变更 | editor/format/database ui/database changes.xml |  |
| `Lcit` | Cities | 城市 | editor/format/database/local region.xml | lcrg |
| `cyls` | Cities | 城市 | editor/format/database ui/db record lists.xml |  |
| `Ccty` | City | 城市 | editor/format/database/club.xml | club, cont |
| `Mcyi` | City | 城市 | editor/format/database/media source.xml | mdso |
| `Octi` | City | 城市 | editor/format/database/official.xml | pers |
| `Scti` | City | 城市 | editor/format/database/stadium.xml | stad |
| `Pcbi` | City Of Birth | 城市的出生 | editor/format/database/person.xml | pers |
| `PFcb` | Clean Sheet Bonus | 零封场次奖金 | editor/format/database/contract.xml | pers |
| `Pccb` | Clean Sheet Bonus | 零封场次奖金 | editor/format/database/person.xml | pers |
| `CMCs` | Clean Sheets | 零封场次 | editor/format/database/club.xml | club, comp |
| `Acli` | Clients | 客户 | editor/format/database/agent.xml | pers |
| `CHGt` | Club | 俱乐部 | editor/format/database/comp.xml | comp |
| `CPcl` | Club | 俱乐部 | editor/format/database/person.xml |  |
| `Cclu` | Club | 俱乐部 | editor/format/database/comp.xml |  |
| `PFcl` | Club | 俱乐部 | editor/format/database/person.xml | pers |
| `PLcl` | Club | 俱乐部 | editor/format/database/person.xml | pers |
| `Pcti` | Club | 俱乐部 | editor/format/database/person.xml | pers |
| `clid` | Club | 俱乐部 | editor/format/database/club.xml |  |
| `CIcl` | Club Icons | 俱乐部偶像 | editor/format/database/club.xml | club |
| `Clgl` | Club Legends | 俱乐部传奇 | editor/format/database/club.xml | club |
| `clls` | Clubs | 俱乐部 | editor/format/database ui/db record lists.xml |  |
| `rcdt` | Clubs Don't Transfer Players | 俱乐部不转会球员 | editor/format/database/club.xml |  |
| `Ccjc` | Coach | 教练 | editor/format/database/club.xml | club |
| `PPco` | Coach | 教练 | editor/format/database/person.xml | pers |
| `Pcjc` | Coach | 教练 | editor/format/database/comp.xml | comp |
| `NDca` | Coaching Attacking | 进攻训练 | editor/format/database/non player.xml | pers |
| `NDdf` | Coaching Defending | 防守训练 | editor/format/database/non player.xml | pers |
| `NDfi` | Coaching Fitness | 体能训练 | editor/format/database/non player.xml | pers |
| `NDgs` | Coaching Goakeeping | 教练属性守门（原拼写错误） | editor/format/database/non player.xml | pers |
| `NDmn` | Coaching Possession | 教练属性控球 | editor/format/database/non player.xml | pers |
| `NDsp` | Coaching Set Pieces | 定位球训练 | editor/format/database/non player.xml | pers |
| `Npcs` | Coaching Style | 教练属性风格 | editor/format/database/non player.xml | pers |
| `NDtc` | Coaching Tactical | 战术训练 | editor/format/database/non player.xml | pers |
| `NDth` | Coaching Technical | 技术训练 | editor/format/database/non player.xml | pers |
| `Cchi` | Coaching and Performance | 教练属性与表现 | editor/format/database/club.xml | club |
| `C2g1` | Colours/Kits | 颜色/球衣 | editor/format/database/club b team.xml | club |
| `C2g2` | Colours/Kits | 颜色/球衣 | editor/format/database/club b team.xml | club |
| `C2g3` | Colours/Kits | 颜色/球衣 | editor/format/database/club b team.xml | club |
| `C2o1` | Colours/Kits | 颜色/球衣 | editor/format/database/club b team.xml | club |
| `C2o2` | Colours/Kits | 颜色/球衣 | editor/format/database/club b team.xml | club |
| `C2o3` | Colours/Kits | 颜色/球衣 | editor/format/database/club b team.xml | club |
| `C3g1` | Colours/Kits | 颜色/球衣 | editor/format/database/club c team.xml | club |
| `C3g2` | Colours/Kits | 颜色/球衣 | editor/format/database/club c team.xml | club |
| `C3g3` | Colours/Kits | 颜色/球衣 | editor/format/database/club c team.xml | club |
| `C3o1` | Colours/Kits | 颜色/球衣 | editor/format/database/club c team.xml | club |
| `C3o2` | Colours/Kits | 颜色/球衣 | editor/format/database/club c team.xml | club |
| `C3o3` | Colours/Kits | 颜色/球衣 | editor/format/database/club c team.xml | club |
| `C4g1` | Colours/Kits | 颜色/球衣 | editor/format/database/club d team.xml | club |
| `C4g2` | Colours/Kits | 颜色/球衣 | editor/format/database/club d team.xml | club |
| `C4g3` | Colours/Kits | 颜色/球衣 | editor/format/database/club d team.xml | club |
| `C4o1` | Colours/Kits | 颜色/球衣 | editor/format/database/club d team.xml | club |
| `C4o2` | Colours/Kits | 颜色/球衣 | editor/format/database/club d team.xml | club |
| `C4o3` | Colours/Kits | 颜色/球衣 | editor/format/database/club d team.xml | club |
| `Tkg1` | Colours/Kits | 颜色/球衣 | editor/format/database/club.xml | club, natc |
| `Tkg2` | Colours/Kits | 颜色/球衣 | editor/format/database/club.xml | club, natc |
| `Tkg3` | Colours/Kits | 颜色/球衣 | editor/format/database/club.xml | club, natc |
| `Tko1` | Colours/Kits | 颜色/球衣 | editor/format/database/club.xml | club, natc |
| `Tko2` | Colours/Kits | 颜色/球衣 | editor/format/database/club.xml | club, natc |
| `Tko3` | Colours/Kits | 颜色/球衣 | editor/format/database/club.xml | club, natc |
| `PMcd` | Comes Deep To Get Ball | 来到深度至获得球 | editor/format/database/player.xml | pers |
| `PDca` | Command Of Area | 禁区指挥 | editor/format/database/player.xml | pers |
| `Pcoa` | Command Of Area | 禁区指挥 | editor/format/database/player.xml | pers |
| `PcRf` | Committee Assigned Minimum Fee Release Clause | 委员会设定的最低解约金 | editor/format/database/person.xml | pers |
| `Pcna` | Common Name | 通用名称 | editor/format/database/person.xml | pers |
| `PDcm` | Communication | 沟通 | editor/format/database/player.xml | pers |
| `Pcom` | Communication | 沟通 | editor/format/database/player.xml | pers |
| `NbCn` | Company Name | 公司名称 | editor/format/database/nation.xml |  |
| `CBDc` | Competition | 赛事 | editor/format/database/club.xml | club, natc |
| `CBWc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `CFGm` | Competition | 赛事 | editor/format/database/club.xml | club, natc |
| `CGLc` | Competition | 赛事 | editor/format/database/club.xml | club |
| `CGMc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `CHAc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `CHGc` | Competition | 赛事 | editor/format/database/club.xml | club |
| `CHLc` | Competition | 赛事 | editor/format/database/club.xml | club |
| `CHSc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `CLAc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `COPc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `COSc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `CPcm` | Competition | 赛事 | editor/format/database/person.xml |  |
| `CYPc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `CYSc` | Competition | 赛事 | editor/format/database/club.xml | club, comp, natc |
| `Pbsc` | Competition | 赛事 | editor/format/database/player.xml |  |
| `cbcp` | Competition | 赛事 | editor/format/database/contract.xml |  |
| `cmid` | Competition | 赛事 | editor/format/database/club.xml |  |
| `competition` | Competition | 赛事 | editor/format/database/national team container.xml |  |
| `stco` | Competition | 赛事 | editor/format/database/club.xml |  |
| `tchc` | Competition | 赛事 | editor/format/database/club.xml |  |
| `FTbl` | Competition Bonuses | 赛事奖金 | editor/format/database/contract.xml |  |
| `Pcbl` | Competition Bonuses | 赛事奖金 | editor/format/database/person.xml | pers |
| `aLdL` | Competition Level | 赛事等级 | editor/format/database/comp.xml |  |
| `cquf` | Competition Qualified For | 赛事合格用于 | editor/format/database/club.xml |  |
| `NCro` | Competition Reputation Overrides | 赛事声望覆盖 | editor/format/database/national team container.xml | natc |
| `Mcmi` | Competitions | 赛事 | editor/format/database/media source.xml | mdso |
| `cmls` | Competitions | 赛事 | editor/format/database ui/db record lists.xml |  |
| `Ocaa` | Competitions As Assistant | 赛事作为助理 | editor/format/database/official.xml | pers |
| `Ocar` | Competitions As Referee | 赛事作为裁判 | editor/format/database/official.xml | pers |
| `PDcp` | Composure | 冷静 | editor/format/database/player.xml | pers |
| `Pcmp` | Composure | 冷静 | editor/format/database/player.xml | pers |
| `PDcc` | Concentration | 专注 | editor/format/database/player.xml | pers |
| `Pcnt` | Concentration | 专注 | editor/format/database/player.xml | pers |
| `PcPc` | Condition | 状况 | editor/format/database/person.xml |  |
| `Camc` | Conditional Fees | 有条件费用 | editor/format/database/club.xml | club |
| `cnre` | Conditional Repayment | 有条件偿还 | editor/format/database/club.xml |  |
| `PCON` | Consistency | 稳定性 | editor/format/database/player.xml | pers |
| `PDcy` | Consistency | 稳定性 | editor/format/database/player.xml | pers |
| `CPco` | Continent | 大洲 | editor/format/database/person.xml |  |
| `Ccti` | Continent | 大洲 | editor/format/database/team.xml | team |
| `Mcti` | Continent | 大洲 | editor/format/database/media source.xml | mdso |
| `Ncti` | Continent | 大洲 | editor/format/database/nation.xml | nati |
| `ccti` | Continent | 大洲 | editor/format/database/comp.xml | comp |
| `cont` | Continent | 大洲 | editor/format/database/national team container.xml |  |
| `continent_rule_group` | Continent | 大洲 | editor/format/format.xml |  |
| `nfrc` | Continent | 大洲 | editor/format/database/nation.xml |  |
| `Nctp` | Continent Transfer Preferences | 大洲转会偏好 | editor/format/database/national team container.xml | natc |
| `Cccn` | Continental Cup Nation | 洲际杯赛国家 | editor/format/database/club.xml | club |
| `Ocno` | Continental Official | 洲际官员 | editor/format/database/official.xml | pers |
| `cnls` | Continents | 大洲 | editor/format/database ui/db record lists.xml |  |
| `Pcex` | Contract Expires | 合同到期 | editor/format/database/person.xml | pers |
| `Pnex` | Contract Expires | 合同到期 | editor/format/database/person.xml | pers |
| `ctem` | Contract Expiry Month | 合同到期月 | editor/format/database/national team container.xml | natc |
| `PFxP` | Contract Extension After Promotion | 合同续约之后升级 | editor/format/database/contract.xml | pers |
| `Pacp` | Contract Extension After Promotion | 合同续约之后升级 | editor/format/database/person.xml | pers |
| `Pcst` | Contract Status | 合同状态 | editor/format/database/person.xml | pers |
| `Pces` | Contract Type | 合同类型 | editor/format/database/person.xml | pers |
| `PPcn` | Contracts At [%string#PPto] | 合同在[%字符串#占位符（%string#PPto）] | editor/format/database/person.xml |  |
| `cond` | Controlled Attribute Difference | 受控属性差异 | editor/format/database/non player.xml |  |
| `Pcvy` | Controversy | 争议 | editor/format/database/person.xml | pers |
| `PDcs` | Corners | 角球 | editor/format/database/player.xml | pers |
| `Pcor` | Corners | 角球 | editor/format/database/player.xml | pers |
| `CcfE` | Corporate Facilities | 企业设施 | editor/format/database/club.xml | club |
| `PMce` | Crosses Early | 传中早期 | editor/format/database/player.xml | pers |
| `PDcr` | Crossing | 传中 | editor/format/database/player.xml | pers |
| `Pcro` | Crossing | 传中 | editor/format/database/player.xml | pers |
| `Jccn` | Cunning | 狡猾 | editor/format/database/journalist.xml | pers |
| `Jcur` | Curiosity | 好奇心 | editor/format/database/journalist.xml | pers |
| `PMcb` | Curls Ball | 弧线球 | editor/format/database/player.xml | pers |
| `crls` | Currencies | 货币 | editor/format/database ui/db record lists.xml |  |
| `Ncur` | Currency | 货币 | editor/format/database/nation.xml | nati |
| `Ncra` | Current Ability | 当前能力 | editor/format/database/non player.xml | pers |
| `Ocra` | Current Ability | 当前能力 | editor/format/database/official.xml | pers |
| `PCAB` | Current Ability | 当前能力 | editor/format/database/player.xml | pers |
| `Cafl` | Current Affiliations | 当前关联关系 | editor/format/database/club.xml | club |
| `Jcem` | Current Employer | 当前雇主 | editor/format/database/journalist.xml | pers |
| `Cect` | Current Number of Terms | 当前号码的条款 | editor/format/database/club.xml | club |
| `NcrI` | Current Reputation | 当前声望 | editor/format/database/non player.xml | pers |
| `Ncrr` | Current Reputation | 当前声望 | editor/format/database/non player.xml | pers |
| `PCRI` | Current Reputation | 当前声望 | editor/format/database/player.xml | pers |
| `PCRP` | Current Reputation | 当前声望 | editor/format/database/player.xml | pers |
| `Sold` | Current Training Stadium | 当前训练球场 | editor/format/database/club.xml |  |
| `PMci` | Cuts Inside From Both Wings | 切入内部来自两者边路 | editor/format/database/player.xml | pers |
| `PMcl` | Cuts Inside From Left Wing | 切入内部来自离开边路 | editor/format/database/player.xml | pers |
| `PMcr` | Cuts Inside From Right Wing | 切入内部来自右边路 | editor/format/database/player.xml | pers |
| `Ccda` | Data Analyst | 数据分析师 | editor/format/database/club.xml | club |
| `Pcda` | Data Analyst | 数据分析师 | editor/format/database/comp.xml | comp |
| `dbls` | Database | 数据库 | editor/format/format.xml |  |
| `db_changes` | Database Changes | 数据库变更 | editor/format/format.xml |  |
| `database_table_type` | Database Table | 数据库表 | editor/format/format.xml |  |
| `svvs` | Database Version On Last Save | 数据库版本…上最后的扑救 | editor/format/format.xml |  |
| `CBDd` | Date | 日期 | editor/format/database/club.xml | club, natc |
| `CBWd` | Date | 日期 | editor/format/database/club.xml | club, comp, natc |
| `CHAd` | Date | 日期 | editor/format/database/club.xml | club, comp, natc |
| `CHFd` | Date | 日期 | editor/format/database/club.xml | club |
| `CHLd` | Date | 日期 | editor/format/database/club.xml | club |
| `CHRd` | Date | 日期 | editor/format/database/club.xml | club |
| `CHSd` | Date | 日期 | editor/format/database/club.xml | club, comp, natc |
| `CLAd` | Date | 日期 | editor/format/database/club.xml | club, comp, natc |
| `NHPd` | Date | 日期 | editor/format/database/national team container.xml | natc |
| `NHRd` | Date | 日期 | editor/format/database/national team container.xml | natc |
| `NMEd` | Date | 日期 | editor/format/database/national team container.xml | natc |
| `PPdt` | Date | 日期 | editor/format/database/person.xml |  |
| `PtLy` | Date | 日期 | editor/format/database/club.xml |  |
| `PPde` | Date Is Estimate | 日期为估算 | editor/format/database/person.xml |  |
| `Pcjd` | Date Joined | 日期加入 | editor/format/database/person.xml | pers |
| `Pnjd` | Date Joined | 日期加入 | editor/format/database/person.xml | pers |
| `join` | Date Joined | 日期加入 | editor/format/database/person.xml |  |
| `Pcsd` | Date Last Contract Signed | 日期最后的合同已签约 | editor/format/database/person.xml | pers |
| `Pnsd` | Date Last Contract Signed | 日期最后的合同已签约 | editor/format/database/person.xml | pers |
| `leav` | Date Left | 日期离开 | editor/format/database/person.xml |  |
| `left` | Date Left | 日期离开 | editor/format/database/person.xml |  |
| `COPd` | Date Of Birth | 出生日期 | editor/format/database/club.xml | club, comp, natc |
| `COSd` | Date Of Birth | 出生日期 | editor/format/database/club.xml | club, comp, natc |
| `CYPd` | Date Of Birth | 出生日期 | editor/format/database/club.xml | club, comp, natc |
| `CYSd` | Date Of Birth | 出生日期 | editor/format/database/club.xml | club, comp, natc |
| `NbPd` | Date Of Birth | 出生日期 | editor/format/database/nation.xml |  |
| `Pdob` | Date Of Birth | 出生日期 | editor/format/database/person.xml | pers |
| `Pigd` | Date Of First International Goal | 日期的第一国际进球 | editor/format/database/person.xml | pers |
| `Splr` | Date Pitch Last Relaid | 日期草皮最后的重铺 | editor/format/database/stadium.xml | stad |
| `PCNj` | Date When Moved To Based Nation | 日期当…时已移动至基于国家 | editor/format/database/person.xml | pers |
| `day_of_week` | Day Of Week | 日的周 | editor/format/database/national team container.xml |  |
| `days` | Days | 天数 | editor/format/database/person.xml |  |
| `Pdcn` | Days At Club/In Nation | 天数在俱乐部/在…中国家 | editor/format/database/person.xml | pers |
| `d021` | Days Contracted Between Age Of 0 And 21 Only | 天数已签约之间年龄的0与21仅 | editor/format/database/person.xml |  |
| `d152` | Days Contracted Between Age Of 15 And 21 Only | 天数已签约之间年龄的15与21仅 | editor/format/database/person.xml |  |
| `Cfln` | Debt and Loans | 债务与租借 | editor/format/database/club.xml | club |
| `Cdbt` | Debts | 债务 | editor/format/database/club.xml | club |
| `PDdc` | Decisions | 决断 | editor/format/database/player.xml | pers |
| `Pdec` | Decisions | 决断 | editor/format/database/player.xml | pers |
| `Pdfn` | Declared For Nation | 已申报代表国家 | editor/format/database/person.xml | pers |
| `dfln` | Default Language | 默认语言 | editor/format/database/person.xml | pers |
| `Pdce` | Defender Central | 中后卫 | editor/format/database/player.xml | pers |
| `Pdls` | Defender Left | 左后卫 | editor/format/database/player.xml | pers |
| `Pdrs` | Defender Right | 右后卫 | editor/format/database/player.xml | pers |
| `Cdfo` | Defensive Formation | 防守阵型 | editor/format/database/club.xml | club |
| `Ndfm` | Defensive Formation | 防守阵型 | editor/format/database/national team container.xml | natc |
| `Npdf` | Defensive Formation | 防守阵型 | editor/format/database/non player.xml | pers |
| `Opdf` | Defensive Formation (Out of Possession) | 防守阵型(出的控球) | editor/format/database/non player.xml | pers |
| `Pdmc` | Defensive Midfielder | 防守型中场 | editor/format/database/player.xml | pers |
| `NT96` | Delegates to a Set Piece Coach | 委派至一设置定位球教练 | editor/format/database/non player.xml | pers |
| `PMdf` | Demands to Take Free Kicks | 要求主罚任意球 | editor/format/database/player.xml | pers |
| `PMdp` | Demands to Take Penalties | 要求主罚点球 | editor/format/database/player.xml | pers |
| `NDdp` | Depth | 深度 | editor/format/database/non player.xml | pers |
| `drls` | Derbies | 德比 | editor/format/database ui/db record lists.xml |  |
| `DBDS` | Description | 描述 | editor/format/format.xml |  |
| `desc` | Description | 描述 | editor/format/database/national team container.xml |  |
| `description` | Description | 描述 | editor/format/format.xml |  |
| `text` | Description | 描述 | editor/format/database/national team container.xml |  |
| `dsls` | Descriptions | 描述 | editor/format/database ui/db record lists.xml |  |
| `NDde` | Determination | 决心 | editor/format/database/non player.xml | pers |
| `PDde` | Determination | 决心 | editor/format/database/player.xml | pers |
| `Pdet` | Determination | 决心 | editor/format/database/player.xml | pers |
| `PMdi` | Dictates Tempo | 掌控节奏 | editor/format/database/player.xml | pers |
| `cdnf` | Did Not Finish | 是否非射门 | editor/format/database/comp.xml |  |
| `NDdi` | Directness | 直接性 | editor/format/database/non player.xml | pers |
| `Cdof` | Director Of Football | 总监的足球 | editor/format/database/club.xml | club |
| `Ccjd` | Director of Football | 总监的足球 | editor/format/database/club.xml | club |
| `PPdf` | Director of Football | 总监的足球 | editor/format/database/person.xml | pers |
| `Pcdf` | Director of Football | 总监的足球 | editor/format/database/comp.xml | comp |
| `PDdt` | Dirtiness | 肮脏度 | editor/format/database/player.xml | pers |
| `Pdir` | Dirtiness | 肮脏度 | editor/format/database/player.xml | pers |
| `C2ds` | Disabled | 已禁用 | editor/format/database/club b team.xml | club |
| `C3ds` | Disabled | 已禁用 | editor/format/database/club c team.xml | club |
| `C4ds` | Disabled | 已禁用 | editor/format/database/club d team.xml | club |
| `Odis` | Discipline | 纪律 | editor/format/database/official.xml | pers |
| `Jcdh` | Dishonest | 不诚实 | editor/format/database/journalist.xml | pers |
| `Pdsc` | Disliked Clubs | 厌恶俱乐部 | editor/format/database/person.xml | pers |
| `Cdsp` | Disliked People | 厌恶人物 | editor/format/database/club.xml | club |
| `Pdsp` | Disliked People | 厌恶人物 | editor/format/database/person.xml | pers |
| `PMdt` | Dives Into Tackles | 扑救进入抢断 | editor/format/database/player.xml | pers |
| `C2dv` | Division | 联赛级别 | editor/format/database/club b team.xml | club |
| `C3dv` | Division | 联赛级别 | editor/format/database/club c team.xml | club |
| `C4dv` | Division | 联赛级别 | editor/format/database/club d team.xml | club |
| `Cdvi` | Division | 联赛级别 | editor/format/database/club.xml | club |
| `Pdvi` | Division | 联赛级别 | editor/format/database/person.xml | pers |
| `Tdvi` | Division | 联赛级别 | editor/format/database/club.xml | team |
| `divi` | Division | 联赛级别 | editor/format/database/club.xml |  |
| `Todo` | Division Entered In | 级别已进入在…中 | editor/format/database/comp.xml | team |
| `Ccdr` | Doctor | 队医 | editor/format/database/club.xml | club |
| `Pcdr` | Doctor | 队医 | editor/format/database/comp.xml | comp |
| `PMnd` | Does Not Dive Into Tackles | 是否非扑救进入抢断 | editor/format/database/player.xml | pers |
| `NT69` | Doesn't use Data Analysts | 不使用数据分析师 | editor/format/database/non player.xml | pers |
| `NT22` | Domestic Player Bias for National Team | 国内球员偏向用于国家的球队 | editor/format/database/non player.xml | pers |
| `PPda` | Draft Allocations | 选秀分配 | editor/format/database/person.xml | pers |
| `dral` | Draft Allocations Incoming | 选秀分配收入 | editor/format/database/club.xml |  |
| `edal` | Draft Allocations Outgoing | 选秀分配支出 | editor/format/database/club.xml |  |
| `PDdr` | Dribbling | 盘带 | editor/format/database/player.xml | pers |
| `Pdri` | Dribbling | 盘带 | editor/format/database/player.xml | pers |
| `Jcdl` | Dull | 沉闷 | editor/format/database/journalist.xml | pers |
| `duty` | Duty | 职责 | editor/format/database/player.xml |  |
| `PMdb` | Dwells On Ball | 粘球…上球 | editor/format/database/player.xml | pers |
| `ceas` | East Boundary (Regional Division) | 东边界(地区性级别) | editor/format/database/comp.xml | comp |
| `NDec` | Eccentricity | 古怪 | editor/format/database/non player.xml | pers |
| `PDec` | Eccentricity | 古怪 | editor/format/database/player.xml | pers |
| `Pecc` | Eccentricity | 古怪 | editor/format/database/player.xml | pers |
| `Cebd` | Election Date | 选举日期 | editor/format/database/club.xml | club |
| `Offo` | Elite List Official | 精英列表官员 | editor/format/database/official.xml | pers |
| `VARf` | Enable VAR Database Settings | 启用VAR（视频助理裁判）数据库设置 | editor/format/database/comp.xml | comp |
| `CHGe` | End Date | 结束日期 | editor/format/database/comp.xml | comp |
| `CLRe` | End Date | 结束日期 | editor/format/database/club.xml | club, comp |
| `CWCe` | End Date | 结束日期 | editor/format/database/club.xml | club, comp |
| `CWLe` | End Date | 结束日期 | editor/format/database/club.xml | club, comp |
| `CWRe` | End Date | 结束日期 | editor/format/database/club.xml | club, comp |
| `CWSe` | End Date | 结束日期 | editor/format/database/club.xml | club, comp |
| `CWWe` | End Date | 结束日期 | editor/format/database/club.xml | club, comp |
| `EDed` | End Date | 结束日期 | editor/format/database/national team container.xml | natc |
| `Eled` | End Date | 结束日期 | editor/format/database/person.xml | pers |
| `NGed` | End Date | 结束日期 | editor/format/database/nation.xml |  |
| `dLeY` | End Year | 结束年份 | editor/format/database/comp.xml |  |
| `Peth` | Ethnicity | 族裔 | editor/format/database/person name.xml | pers, prnm |
| `OfUC` | European Category | 欧洲类别 | editor/format/database/official.xml | pers |
| `fren` | Excluded Nation | 已排除国家 | editor/format/database/nation.xml |  |
| `Cspe` | Expectations | 期望 | editor/format/database/club.xml | club |
| `PUnJ` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ00` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ01` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ02` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ03` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ04` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ05` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ06` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ07` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ08` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ09` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ10` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ11` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ12` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ13` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ14` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ15` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ16` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ17` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ18` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ19` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ20` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ21` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ22` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ23` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ24` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ25` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ26` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ27` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ28` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ29` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ30` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ31` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ32` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ33` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ34` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ35` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ36` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ37` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ38` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ39` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ40` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ41` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ42` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ43` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ44` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ45` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ46` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ47` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ48` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `RJ64` | Expected Job | 期望职位 | editor/format/database/club.xml |  |
| `Jcex` | Experienced | 有经验 | editor/format/database/journalist.xml | pers |
| `expi` | Expiry Date | 到期日期 | editor/format/database/club.xml |  |
| `Cext` | Extinct | 已消亡 | editor/format/database/club.xml | club |
| `Sext` | Extinct | 已消亡 | editor/format/database/stadium.xml | stad |
| `Cedp` | Extra Designated Player slot (MLS clubs only) | 额外指定球员槽位(美国大联盟俱乐部仅) | editor/format/database/club.xml | club |
| `hsfl` | Extras | 额外 | editor/format/database/person.xml |  |
| `Nsfc` | Fan Confidence | 球迷信心 | editor/format/database/non player.xml | pers |
| `Pjad` | Fatigue | 疲劳 | editor/format/database/player.xml | pers |
| `NbFt` | Favourite Club Name | 喜爱俱乐部名称 | editor/format/database/nation.xml |  |
| `Pfvc` | Favourite Clubs | 喜爱俱乐部 | editor/format/database/person.xml | pers |
| `Cfvp` | Favourite People | 喜爱人物 | editor/format/database/club.xml | club |
| `Pfvp` | Favourite People | 喜爱人物 | editor/format/database/person.xml | pers |
| `Cfdn` | Federation Name | 足协名称 | editor/format/database/continent.xml | cont |
| `CHFf` | Fee | 费用 | editor/format/database/club.xml | club |
| `CHRf` | Fee | 费用 | editor/format/database/club.xml | club |
| `NHPf` | Fee | 费用 | editor/format/database/national team container.xml | natc |
| `NHRf` | Fee | 费用 | editor/format/database/national team container.xml | natc |
| `NMEf` | Fee | 费用 | editor/format/database/national team container.xml | natc |
| `PFic` | Fee After International Appearances - Cash | 费用之后国际出场-现金 | editor/format/database/person.xml |  |
| `PFim` | Fee After International Appearances - Number Of Matches | 费用之后国际出场-号码的比赛 | editor/format/database/person.xml |  |
| `PFlc` | Fee After League Appearances - Cash | 费用之后联赛出场-现金 | editor/format/database/person.xml |  |
| `PFlm` | Fee After League Appearances - Number Of Matches | 费用之后联赛出场-号码的比赛 | editor/format/database/person.xml |  |
| `PFgc` | Fee After League Goals - Cash | 费用之后联赛进球-现金 | editor/format/database/person.xml |  |
| `PFgn` | Fee After League Goals - Number Of Goals | 费用之后联赛进球-号码的进球 | editor/format/database/person.xml |  |
| `PFpc` | Fee Per League Appearances - Cash | 费用每联赛出场-现金 | editor/format/database/person.xml |  |
| `PFpm` | Fee Per League Appearances - Max Matches | 费用每联赛出场-最大比赛 | editor/format/database/person.xml |  |
| `Nftc` | Female National Team | 女性国家的球队 | editor/format/database/nation.xml | nati |
| `prty` | Field | 字段 | editor/format/format.xml |  |
| `EDfb` | Filter By ID/Name | 筛选按标识/名称 | editor/format/format.xml |  |
| `Cffp` | Financial Fair Play Records | 财务公平比赛记录 | editor/format/database/club.xml | club |
| `fnhl` | Financial Help | 财务帮助 | editor/format/database/club.xml |  |
| `PDfn` | Finishing | 射门 | editor/format/database/player.xml | pers |
| `Pfin` | Finishing | 射门 | editor/format/database/player.xml | pers |
| `PFTa` | First Full-Time Contract Age | 第一全职合同年龄 | editor/format/database/person.xml | pers |
| `PIGo` | First International Goal Against | 第一国际进球对阵 | editor/format/database/person.xml | pers |
| `NAfn` | First Name | 名 | editor/format/database/national team container.xml | natc |
| `NGfn` | First Name | 名 | editor/format/database/national team container.xml | natc |
| `NpFn` | First Name | 名 | editor/format/database/nation.xml |  |
| `Pfna` | First Name | 名 | editor/format/database/person.xml | pers |
| `fotb` | First Option To Buy | 第一选项至购买 | editor/format/database/club.xml |  |
| `AH1p` | First Placed | 第一名次 | editor/format/database/award.xml |  |
| `AH1n` | First Placed Name | 第一名次名称 | editor/format/database/award.xml |  |
| `AH1c` | First Placed Nation | 第一名次国家 | editor/format/database/award.xml |  |
| `PDft` | First Touch | 停球 | editor/format/database/player.xml | pers |
| `Pfrs` | First Touch | 停球 | editor/format/database/player.xml | pers |
| `Ccji` | Fitness Coach | 体能教练 | editor/format/database/club.xml | club |
| `PPfc` | Fitness Coach | 体能教练 | editor/format/database/person.xml | pers |
| `Pcji` | Fitness Coach | 体能教练 | editor/format/database/comp.xml | comp |
| `Cffy` | Five Year Total | 五年总计 | editor/format/database/club.xml | club |
| `fxin` | Fixed Value | 固定数值 | editor/format/database/club.xml |  |
| `EDfx` | Fixture Dates | 赛程日期 | editor/format/database/national team container.xml | natc |
| `PDfl` | Flair | 才华 | editor/format/database/player.xml | pers |
| `Pfla` | Flair | 才华 | editor/format/database/player.xml | pers |
| `NDfx` | Flexibility | 灵活性 | editor/format/database/non player.xml | pers |
| `PFCS` | Forced Date For Initial Contract | 强制日期用于初始合同 | editor/format/database/person.xml | pers |
| `ksfg` | Foreground | 前景 | editor/format/database/team kit.xml |  |
| `AWfc` | Foreground Colour | 前景颜色 | editor/format/database/award.xml | awar |
| `CTfc` | Foreground Colour | 前景颜色 | editor/format/database/continent.xml | cont |
| `cfcl` | Foreground Colour | 前景颜色 | editor/format/database/comp.xml | comp |
| `ttcl` | Foreground Colour | 前景颜色 | editor/format/database/club.xml | club, natc |
| `PDfk` | Free Kicks | 自由踢球 | editor/format/database/player.xml | pers |
| `Pfrk` | Free Kicks | 自由踢球 | editor/format/database/player.xml | pers |
| `Pfq0` | Frequency | 频率 | editor/format/database/comp.xml | comp |
| `Pfq1` | Frequency | 频率 | editor/format/database/comp.xml | comp |
| `Pfq2` | Frequency | 频率 | editor/format/database/comp.xml |  |
| `Pfq3` | Frequency | 频率 | editor/format/database/comp.xml |  |
| `Pfq4` | Frequency | 频率 | editor/format/database/comp.xml |  |
| `Pfq5` | Frequency | 频率 | editor/format/database/comp.xml |  |
| `Ccsb` | Fringe Player | 边缘球员 | editor/format/database/club.xml | club |
| `Pcsb` | Fringe Player | 边缘球员 | editor/format/database/comp.xml | comp |
| `PPfr` | From | 来自 | editor/format/database/person.xml |  |
| `Pfln` | Full Name | 全名 | editor/format/database/person.xml | pers |
| `PnRV` | Full Name | 全名 | editor/format/database/person.xml | pers |
| `Nftb` | Future Board Takeover Regens | 未来董事会收购随机生成球员 | editor/format/database/nation.xml | nati |
| `NSCR` | Game Reputations (Scaled Up To 10000) | 比赛声望(按比例上至10000) | editor/format/database/non player.xml | pers |
| `PSCR` | Game Reputations (Scaled Up To 10000) | 比赛声望(按比例上至10000) | editor/format/database/player.xml | pers |
| `CLRg` | Games | 比赛 | editor/format/database/club.xml | club, comp |
| `CWCg` | Games | 比赛 | editor/format/database/club.xml | club, comp |
| `CWLg` | Games | 比赛 | editor/format/database/club.xml | club, comp |
| `CWRg` | Games | 比赛 | editor/format/database/club.xml | club, comp |
| `CWSg` | Games | 比赛 | editor/format/database/club.xml | club, comp |
| `CWWg` | Games | 比赛 | editor/format/database/club.xml | club, comp |
| `Pife` | Gender | 性别 | editor/format/database/person name.xml | pers, prnm |
| `NT49` | Gesture: Argues With Officials | 姿态:争执带官员 | editor/format/database/non player.xml | pers |
| `NT48` | Gesture: Gets Crowd Going | 姿态:获得观众前往 | editor/format/database/non player.xml | pers |
| `NT51` | Gesture: Roams Technical Area | 姿态:游走技术区域 | editor/format/database/non player.xml | pers |
| `NT52` | Gesture: Sits In Stands | 姿态:坐镇在…中看台 | editor/format/database/non player.xml | pers |
| `NT50` | Gesture: Sits Quietly | 姿态:坐镇低调 | editor/format/database/non player.xml | pers |
| `PMGc` | Gets Crowd Going | 获得观众前往 | editor/format/database/player.xml | pers |
| `PMgf` | Gets Forward Whenever Possible | 获得前锋每当可能 | editor/format/database/player.xml | pers |
| `PMoa` | Gets Into Opposition Area | 获得进入对手区域 | editor/format/database/player.xml | pers |
| `PFgb` | Goal Bonus | 进球奖金 | editor/format/database/contract.xml | pers |
| `Pcgb` | Goal Bonus | 进球奖金 | editor/format/database/person.xml | pers |
| `Pgoa` | Goalkeeper | 门将 | editor/format/database/player.xml | pers |
| `Ccjg` | Goalkeeping Coach | 守门教练 | editor/format/database/club.xml | club |
| `PPgk` | Goalkeeping Coach | 守门教练 | editor/format/database/person.xml | pers |
| `Pcjg` | Goalkeeping Coach | 守门教练 | editor/format/database/comp.xml | comp |
| `CGLg` | Goals | 进球 | editor/format/database/club.xml | club |
| `CGMg` | Goals | 进球 | editor/format/database/club.xml | club, comp, natc |
| `CHGg` | Goals | 进球 | editor/format/database/club.xml | club, comp |
| `CMGg` | Goals | 进球 | editor/format/database/club.xml | club, comp |
| `CMOg` | Goals | 进球 | editor/format/database/club.xml | club |
| `Ccgl` | Goals | 进球 | editor/format/database/person.xml |  |
| `NGgl` | Goals | 进球 | editor/format/database/national team container.xml | natc |
| `PWgG` | Goals | 进球 | editor/format/database/contract.xml |  |
| `Ccga` | Goals + Assists | 进球+助攻 | editor/format/database/person.xml |  |
| `PZgG` | Goals + Assists | 进球+助攻 | editor/format/database/contract.xml |  |
| `Phcl` | Hair Colour | 头发颜色 | editor/format/database/person.xml | pers |
| `Phce` | Hair Colour Example | 头发颜色示例 | editor/format/database/person.xml | pers |
| `Phln` | Hair Length | 头发长度 | editor/format/database/person.xml | pers |
| `PDhn` | Handling | 手控球 | editor/format/database/player.xml | pers |
| `Phan` | Handling | 手控球 | editor/format/database/player.xml | pers |
| `NDht` | Hardness of Training | 训练强度 | editor/format/database/non player.xml | pers |
| `NT06` | Has A Large Senior Squad | 有一大成年阵容 | editor/format/database/non player.xml | pers |
| `ChAf` | Has Affiliated Club | 有关联的俱乐部 | editor/format/database/club.xml | club |
| `Phbn` | Has Ban | 有禁赛 | editor/format/database/person.xml | pers |
| `Shbl` | Has Bottom Left Stand | 有底部离开看台 | editor/format/database/stadium.xml |  |
| `Shbr` | Has Bottom Right Stand | 有底部右看台 | editor/format/database/stadium.xml |  |
| `Shbs` | Has Bottom Stand | 有底部看台 | editor/format/database/stadium.xml |  |
| `Shcc` | Has Capacity Changes | 有容量变更 | editor/format/database/stadium.xml | stad |
| `PcHC` | Has Contract | 有合同 | editor/format/database/person.xml | pers |
| `Chdb` | Has Debts | 有债务 | editor/format/database/club.xml | club |
| `Phij` | Has Injury | 有伤病 | editor/format/database/person.xml | pers |
| `Shls` | Has Left Stand | 有离开看台 | editor/format/database/stadium.xml |  |
| `Pnhs` | Has Non-Playing History At Club | 有非球员历史在俱乐部 | editor/format/database/person.xml | pers |
| `Chrd` | Has Regional Division | 有地区性级别 | editor/format/database/club.xml | club |
| `Shrs` | Has Right Stand | 有右看台 | editor/format/database/stadium.xml |  |
| `CrcS` | Has Rival Club | 有死敌俱乐部 | editor/format/database/club.xml | club |
| `roof` | Has Roof | 有顶棚 | editor/format/database/stadium.xml |  |
| `rofs` | Has Roof Support | 有顶棚支持 | editor/format/database/stadium.xml |  |
| `Shtl` | Has Top Left Stand | 有顶级离开看台 | editor/format/database/stadium.xml |  |
| `Shtr` | Has Top Right Stand | 有顶级右看台 | editor/format/database/stadium.xml |  |
| `Shts` | Has Top Stand | 有顶级看台 | editor/format/database/stadium.xml |  |
| `tunn` | Has Tunnel | 有通道 | editor/format/database/stadium.xml |  |
| `Sush` | Has Undersoil Heating | 有地下供暖 | editor/format/database/club.xml | club, natc, stad |
| `Phnp` | Has Work Permit | 有工作许可 | editor/format/database/player.xml | pers |
| `TCht` | Hashtag | 话题标签 | editor/format/database/club.xml | club, natc |
| `NT62` | Have a willingness to work in the lower leagues | 有一意愿至工作在…中（冠词）下限联赛 | editor/format/database/non player.xml | pers |
| `N100` | Have experienced leaders in squad | 有有经验领导者在…中阵容 | editor/format/database/non player.xml | pers |
| `PPhy` | Head of Youth Development | 头球的青年发展 | editor/format/database/person.xml | pers |
| `PDhd` | Heading | 头球 | editor/format/database/player.xml | pers |
| `Phea` | Heading | 头球 | editor/format/database/player.xml | pers |
| `Phei` | Height | 高度 | editor/format/database/player.xml | pers |
| `Phes` | Height | 高度 | editor/format/database/person.xml | pers |
| `heig` | Height | 高度 | editor/format/database/national team container.xml |  |
| `hlwf` | Help With Facilities | 帮助带设施 | editor/format/database/club.xml |  |
| `CHAa` | Highest Attendance | 最高上座 | editor/format/database/club.xml | club, comp, natc |
| `highest_division_level` | Highest Division Level | 最高级别等级 | editor/format/database/national team container.xml |  |
| `NT30` | Hires Attacking Managers | 聘用进攻主教练 | editor/format/database/non player.xml | pers |
| `NT39` | Hires Director of Football for First Team | 聘用总监的足球用于第一球队 | editor/format/database/non player.xml | pers |
| `NT40` | Hires Director of Football for Youth Team | 聘用总监的足球用于青年球队 | editor/format/database/non player.xml | pers |
| `NT27` | Hires Experienced Managers | 聘用有经验主教练 | editor/format/database/non player.xml | pers |
| `NT35` | Hires Former Players as Managers | 聘用前任球员作为主教练 | editor/format/database/non player.xml | pers |
| `NT33` | Hires Manager from Within Club | 聘用主教练来自在…之内俱乐部 | editor/format/database/non player.xml | pers |
| `NT37` | Hires Managers from same Nation as Chairman | 聘用主教练来自相同国家作为主席 | editor/format/database/non player.xml | pers |
| `NT36` | Hires Managers from same Nation as Club | 聘用主教练来自相同国家作为俱乐部 | editor/format/database/non player.xml | pers |
| `NT34` | Hires Young Managers | 聘用年轻主教练 | editor/format/database/non player.xml | pers |
| `AWsh` | History | 历史 | editor/format/database/award.xml | awar |
| `chst` | History | 历史 | editor/format/database/comp.xml | comp |
| `PMfp` | Hits Free Kicks With Power | 击球自由踢球带权力 | editor/format/database/player.xml | pers |
| `NhmI` | Home Reputation | 国内声望 | editor/format/database/non player.xml | pers |
| `Nhmr` | Home Reputation | 国内声望 | editor/format/database/non player.xml | pers |
| `PHRI` | Home Reputation | 国内声望 | editor/format/database/player.xml | pers |
| `Jhon` | Honesty | 诚实 | editor/format/database/journalist.xml | pers |
| `hst2` | Host Nation | 主办国家 | editor/format/database/comp.xml |  |
| `Ccsh` | Hot Prospect | 炎热新星 | editor/format/database/club.xml | club |
| `Pcsh` | Hot Prospect | 炎热新星 | editor/format/database/comp.xml | comp |
| `PMhl` | Hugs Line | 拥抱行 | editor/format/database/player.xml | pers |
| `PRLS` | IP Role Scores | 有球角色评分 | editor/format/database/player.xml | pers |
| `Jcit` | Ill Tempered | 坏脾气 | editor/format/database/journalist.xml | pers |
| `Oimm` | Important Matches | 重要比赛 | editor/format/database/official.xml | pers |
| `PDim` | Important Matches | 重要比赛 | editor/format/database/player.xml | pers |
| `Pimp` | Important Matches | 重要比赛 | editor/format/database/player.xml | pers |
| `Ccsk` | Important Player | 重要球员 | editor/format/database/club.xml | club |
| `Pcsk` | Important Player | 重要球员 | editor/format/database/comp.xml | comp |
| `Cadm` | In Administration | 在…中托管 | editor/format/database/club.xml | club |
| `wgps` | In Penalty Shootout? | 在…中点球点球决胜? | editor/format/database/person.xml |  |
| `iuse` | In Use | 在…中使用 | editor/format/database/stadium.xml |  |
| `iffp` | Include In FPP Calculations | 包含在…中财政公平计算 | editor/format/database/club.xml |  |
| `NT94` | Influenced by supporters | 受影响按支持者 | editor/format/database/non player.xml | pers |
| `Cinh` | Inhabitants Range | 居民范围 | editor/format/database/city.xml | city |
| `Pijl` | Injuries | 伤病 | editor/format/database/player.xml | pers |
| `inls` | Injuries | 伤病 | editor/format/database ui/db record lists.xml |  |
| `inju` | Injury | 伤病 | editor/format/database/player.xml |  |
| `PDij` | Injury Proneness | 受伤倾向 | editor/format/database/player.xml | pers |
| `Pipr` | Injury Proneness | 受伤倾向 | editor/format/database/player.xml | pers |
| `PFir` | Injury Release Clause | 伤病解约条款 | editor/format/database/contract.xml |  |
| `Picr` | Injury Release Clause | 伤病解约条款 | editor/format/database/person.xml | pers |
| `Cmti` | Instalments | 分期付款 | editor/format/database/club.xml | club |
| `iopy` | Interest-only payment. | 只付息付款. | editor/format/database/club.xml |  |
| `NDin` | Interference | 干预/换人 | editor/format/database/non player.xml | pers |
| `international_rule_group` | International | 国际 | editor/format/format.xml |  |
| `Cciv` | International Apps | 国际出场次数 | editor/format/database/person.xml |  |
| `PWim` | International Apps | 国际出场次数 | editor/format/database/contract.xml |  |
| `Piap` | International Apps | 国际出场次数 | editor/format/database/person.xml | pers |
| `caps` | International Apps | 国际出场次数 | editor/format/database/person.xml |  |
| `PFib` | International Cap Bonus | 国际上限奖金 | editor/format/database/contract.xml | pers |
| `Picb` | International Cap Bonus | 国际上限奖金 | editor/format/database/person.xml | pers |
| `PIDo` | International Debut Against | 国际首秀对阵 | editor/format/database/person.xml | pers |
| `Pidd` | International Debut Date | 国际首秀日期 | editor/format/database/person.xml | pers |
| `Pigl` | International Goals | 国际进球 | editor/format/database/person.xml | pers |
| `goal` | International Goals | 国际进球 | editor/format/database/person.xml |  |
| `Prid` | International Retirement | 国际退役 | editor/format/database/person.xml | pers |
| `Pird` | International Retirement Date | 国际退役日期 | editor/format/database/person.xml | pers |
| `PPis` | International Slots | 国际槽位 | editor/format/database/person.xml |  |
| `insl` | International Slots Incoming | 国际槽位收入 | editor/format/database/club.xml |  |
| `exis` | International Slots Outgoing | 国际槽位支出 | editor/format/database/club.xml |  |
| `CASt` | Is All-Star Club | 为全明星俱乐部 | editor/format/database/club.xml | club |
| `Scov` | Is Covered | 为被覆盖 | editor/format/database/club.xml | club, natc, stad |
| `cext` | Is Extinct | 为已消亡 | editor/format/database/comp.xml | comp |
| `NT64` | Is Frugal with Transfer Budget | 为节俭带转会预算 | editor/format/database/non player.xml | pers |
| `CIns` | Is Institute | 为机构 | editor/format/database/club.xml | club |
| `Cmls` | Is MLS Club | 为美国大联盟俱乐部 | editor/format/database/club.xml | club |
| `ismc` | Is Main Club | 为主要俱乐部 | editor/format/database/club.xml |  |
| `Tisn` | Is National Team | 为国家的球队 | editor/format/database/team.xml | team |
| `PPpx` | Is Part Exchange | 为部分兑换 | editor/format/database/person.xml |  |
| `reno` | Is Renovation | 为翻新 | editor/format/database/stadium.xml |  |
| `Sitg` | Is Training Ground | 为训练球场 | editor/format/database/stadium.xml | stad |
| `PCJO` | Job | 职位 | editor/format/database/person.xml | pers |
| `PNJO` | Job | 职位 | editor/format/database/person.xml | pers |
| `PcPj` | Job | 职位 | editor/format/database/person.xml |  |
| `ajob` | Job | 职位 | editor/format/database/person.xml |  |
| `tjob` | Job | 职位 | editor/format/database/person.xml |  |
| `NDja` | Judging Player Ability | 判断球员能力 | editor/format/database/non player.xml | pers |
| `NDjd` | Judging Player Data | 判断球员数据 | editor/format/database/non player.xml | pers |
| `NDjp` | Judging Player Potential | 判断球员潜力 | editor/format/database/non player.xml | pers |
| `NDjs` | Judging Staff Ability | 判断职员能力 | editor/format/database/non player.xml | pers |
| `PDjm` | Jumping Reach | 弹跳高度 | editor/format/database/player.xml | pers |
| `Pjum` | Jumping Reach | 弹跳高度 | editor/format/database/player.xml | pers |
| `PRjm` | Jumping Reach (Recommended Based On Height) | 弹跳高度（按身高推荐） | editor/format/database/player.xml | pers |
| `PDkc` | Kicking | 开球 | editor/format/database/player.xml | pers |
| `Pkic` | Kicking | 开球 | editor/format/database/player.xml | pers |
| `kits` | Kit Style | 球衣风格 | editor/format/database/team kit.xml |  |
| `PMpo` | Knocks Ball Past Opponent | 撞球球过去对手 | editor/format/database/player.xml | pers |
| `Clgi` | Language | 语言 | editor/format/database/city.xml | city |
| `Llgl` | Language | 语言 | editor/format/database/local region.xml |  |
| `db_current_language` | Language | 语言 | editor/format/format.xml |  |
| `lang` | Language | 语言 | editor/format/database/nation.xml |  |
| `Lfam` | Language Family | 语言语系 | editor/format/database/language.xml | lang |
| `Nlns` | Languages | 语言 | editor/format/database/nation.xml | nati |
| `lnls` | Languages | 语言 | editor/format/database ui/db record lists.xml |  |
| `C2ld` | Last Division | 上一级别 | editor/format/database/club b team.xml | club |
| `C3ld` | Last Division | 上一级别 | editor/format/database/club c team.xml | club |
| `C4ld` | Last Division | 上一级别 | editor/format/database/club d team.xml | club |
| `Cldi` | Last Division | 上一级别 | editor/format/database/club.xml | club |
| `C2lp` | Last Position | 最后的位置 | editor/format/database/club b team.xml | club |
| `C3lp` | Last Position | 最后的位置 | editor/format/database/club c team.xml | club |
| `C4lp` | Last Position | 最后的位置 | editor/format/database/club d team.xml | club |
| `Clps` | Last Position | 最后的位置 | editor/format/database/club.xml | club |
| `Clpn` | Last Position For Next Division | 最后的位置用于下一个级别 | editor/format/database/club.xml | club |
| `Clpo` | Last Position For Next Secondary Division | 最后的位置用于下一个次级级别 | editor/format/database/club.xml | club |
| `mstn` | Last Stage | 最后的阶段 | editor/format/database/club.xml |  |
| `slsn` | Last Stage | 最后的阶段 | editor/format/database/club.xml |  |
| `sstn` | Last Sub-Stage | 最后的子阶段 | editor/format/database/club.xml |  |
| `CLat` | Latitude | 纬度 | editor/format/database/club.xml | club |
| `PDld` | Leadership | 领导力 | editor/format/database/player.xml | pers |
| `Pinf` | Leadership | 领导力 | editor/format/database/player.xml | pers |
| `C2lt` | League Table Name | 联赛积分表名称 | editor/format/database/club b team.xml | club |
| `C3lt` | League Table Name | 联赛积分表名称 | editor/format/database/club c team.xml | club |
| `C4lt` | League Table Name | 联赛积分表名称 | editor/format/database/club d team.xml | club |
| `CLTn` | League Table Name | 联赛积分表名称 | editor/format/database/club.xml | club |
| `Csld` | Leave Date | 离开日期 | editor/format/database/club.xml | club |
| `PDlf` | Left Foot | 左脚 | editor/format/database/player.xml | pers |
| `Plft` | Left Foot | 左脚 | editor/format/database/player.xml | pers |
| `leve` | Level | 等级 | editor/format/database/club.xml |  |
| `RsL0` | Level 1 Reserve Teams | 等级1预备队球队 | editor/format/database/comp.xml | comp |
| `RsL1` | Level 2 Reserve Teams | 等级2预备队球队 | editor/format/database/comp.xml | comp |
| `RsL2` | Level 3 Reserve Teams | 等级3预备队球队 | editor/format/database/comp.xml | comp |
| `RsL3` | Level 4 Reserve Teams | 等级4预备队球队 | editor/format/database/comp.xml | comp |
| `RsL4` | Level 5 Reserve Teams | 等级5预备队球队 | editor/format/database/comp.xml | comp |
| `RsL5` | Level 6 Reserve Teams | 等级6预备队球队 | editor/format/database/comp.xml | comp |
| `PMb2` | Likes Ball Played Into Feet | 喜好球出场进入脚 | editor/format/database/player.xml | pers |
| `PMBM` | Likes To Beat Opponent Repeatedly | 喜好至击败对手反复 | editor/format/database/player.xml | pers |
| `PMlk` | Likes To Lob Keeper | 喜好至挑射门将 | editor/format/database/player.xml | pers |
| `PMrk` | Likes To Round Keeper | 喜好至轮次门将 | editor/format/database/player.xml | pers |
| `PMof` | Likes To Switch Ball To Wide Areas | 喜好至切换球至宽度区域 | editor/format/database/player.xml | pers |
| `PMot` | Likes To Try To Break Offside Trap | 喜好至尝试至打破越位陷阱 | editor/format/database/player.xml | pers |
| `NDpr` | Line Of Engagement | 行的参与 | editor/format/database/non player.xml | pers |
| `rsrv` | Link used to showcase reserve players | 关联已使用至展示预备队球员 | editor/format/database/club.xml |  |
| `Mlnm` | Linked Media | 已关联媒体 | editor/format/database/media source.xml | mdso |
| `files` | List | 列表 | editor/format/format.xml |  |
| `Ccjh` | Loan Manager | 租借主教练 | editor/format/database/club.xml | club |
| `PPpd` | Loan Manager | 租借主教练 | editor/format/database/person.xml | pers |
| `Pchd` | Loan Manager | 租借主教练 | editor/format/database/comp.xml | comp |
| `lpfs` | Loan Players from Sub Team | 租借球员来自替补球队 | editor/format/database/club.xml |  |
| `PLct` | Loan cannot be terminated | 租借不可为已终止 | editor/format/database/person.xml | pers |
| `NT67` | Loans Out Hot Prospects | 租借出炎热新星 | editor/format/database/non player.xml | pers |
| `AWrg` | Local Region | 本地地区 | editor/format/database/award.xml | awar |
| `Clri` | Local Region | 本地地区 | editor/format/database/city.xml | city, club, team |
| `Mrgi` | Local Region | 本地地区 | editor/format/database/media source.xml | mdso |
| `lrls` | Local Regions | 本地地区 | editor/format/database ui/db record lists.xml |  |
| `PDls` | Long Shots | 远射 | editor/format/database/player.xml | pers |
| `Plsh` | Long Shots | 远射 | editor/format/database/player.xml | pers |
| `PDlt` | Long Throws | 长距离界外球 | editor/format/database/player.xml | pers |
| `Plth` | Long Throws | 长距离界外球 | editor/format/database/player.xml | pers |
| `CLon` | Longitude | 经度 | editor/format/database/club.xml | club |
| `Clon` | Longitude | 经度 | editor/format/database/city.xml | city |
| `PMlp` | Looks For Pass Rather Than Attempting To Score | 外观用于传球宁可比尝试至得分 | editor/format/database/player.xml | pers |
| `lowa` | Lower Amount | 下限金额 | editor/format/database/nation.xml |  |
| `CLAa` | Lowest Attendance | 最低上座 | editor/format/database/club.xml | club, comp, natc |
| `lowest_division_level` | Lowest Division Level | 最低级别等级 | editor/format/database/national team container.xml |  |
| `Csly` | Loyalty | 忠诚 | editor/format/database/club.xml | club |
| `Ploy` | Loyalty | 忠诚 | editor/format/database/person.xml | pers |
| `Pmgp` | MLS Guaranteed Contract | 美国大联盟保证合同 | editor/format/database/person.xml | pers |
| `Pmlc` | MLS Last Draft Club | 美国大联盟最后的选秀俱乐部 | editor/format/database/person.xml | pers |
| `Pmlp` | MLS Last Draft Pick | 美国大联盟最后的选秀顺位 | editor/format/database/person.xml | pers |
| `Pmlr` | MLS Last Draft Round | 美国大联盟最后的选秀轮次 | editor/format/database/person.xml | pers |
| `Pmly` | MLS Last Draft Year | 美国大联盟最后的选秀年 | editor/format/database/person.xml | pers |
| `Pmrg` | MLS Rights Club | 美国大联盟权利俱乐部 | editor/format/database/person.xml | pers |
| `Pmrd` | MLS Rights Expiry Date | 美国大联盟权利到期日期 | editor/format/database/person.xml | pers |
| `Tmtd` | Main Team Division | 主要球队级别 | editor/format/database/team.xml | team |
| `Nmtc` | Male National Team | 男性国家的球队 | editor/format/database/nation.xml | nati |
| `C2mn` | Manager | 主教练 | editor/format/database/club b team.xml | club |
| `C3mn` | Manager | 主教练 | editor/format/database/club c team.xml | club |
| `C4mn` | Manager | 主教练 | editor/format/database/club d team.xml | club |
| `Ccjm` | Manager | 主教练 | editor/format/database/club.xml | club |
| `Cmni` | Manager | 主教练 | editor/format/database/club.xml | club |
| `Nmni` | Manager | 主教练 | editor/format/database/national team container.xml | natc |
| `PPmn` | Manager | 主教练 | editor/format/database/person.xml | pers |
| `Pcjm` | Manager | 主教练 | editor/format/database/comp.xml | comp |
| `Pat0` | Manager Only | 主教练仅 | editor/format/database/comp.xml | comp |
| `Pat1` | Manager Only | 主教练仅 | editor/format/database/comp.xml | comp |
| `Pat2` | Manager Only | 主教练仅 | editor/format/database/comp.xml |  |
| `Pat3` | Manager Only | 主教练仅 | editor/format/database/comp.xml |  |
| `Pat4` | Manager Only | 主教练仅 | editor/format/database/comp.xml |  |
| `Pat5` | Manager Only | 主教练仅 | editor/format/database/comp.xml |  |
| `mrrl` | Marketing Relations | 营销关系 | editor/format/database/club.xml |  |
| `PDmr` | Marking | 盯人 | editor/format/database/player.xml | pers |
| `Pmar` | Marking | 盯人 | editor/format/database/player.xml | pers |
| `PMmt` | Marks Opponent Tightly | 评分对手紧密 | editor/format/database/player.xml | pers |
| `CFGd` | Match Date | 比赛日期 | editor/format/database/club.xml | club, comp, natc |
| `CGLd` | Match Date | 比赛日期 | editor/format/database/club.xml | club |
| `CGMd` | Match Date | 比赛日期 | editor/format/database/club.xml | club, comp, natc |
| `COPm` | Match Date | 比赛日期 | editor/format/database/club.xml | club, comp, natc |
| `COSm` | Match Date | 比赛日期 | editor/format/database/club.xml | club, comp, natc |
| `CYPm` | Match Date | 比赛日期 | editor/format/database/club.xml | club, comp, natc |
| `CYSm` | Match Date | 比赛日期 | editor/format/database/club.xml | club, comp, natc |
| `PFmh` | Match Highest Earner Clause | 比赛最高收入者条款 | editor/format/database/contract.xml | pers |
| `Pmhe` | Match Highest Earner Clause | 比赛最高收入者条款 | editor/format/database/person.xml | pers |
| `Pfit` | Match Sharpness | 比赛锐度 | editor/format/database/player.xml | pers |
| `mxag` | Max Age Between Age Of 18 And 23 Only | 最大年龄之间年龄的18与23仅 | editor/format/database/person.xml |  |
| `Cetl` | Max Length of Term | 最大长度的条款 | editor/format/database/club.xml | club |
| `Cmtm` | Max Number of Terms | 最大号码的条款 | editor/format/database/club.xml | club |
| `sfCx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `sfMx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `sfSx` | Max Wage | 最高工资 | editor/format/database/comp.xml |  |
| `ssCx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `ssMx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `syCx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `syMx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `sySx` | Max Wage | 最高工资 | editor/format/database/comp.xml | comp |
| `Cmag` | Maximum Age | 最高年龄 | editor/format/database/club.xml | club |
| `C2xa` | Maximum Attendance | 最高上座 | editor/format/database/club b team.xml | club |
| `C3xa` | Maximum Attendance | 最高上座 | editor/format/database/club c team.xml | club |
| `C4xa` | Maximum Attendance | 最高上座 | editor/format/database/club d team.xml | club |
| `msls` | Maximum No. Players Loaned | 最大无.球员外租 | editor/format/database/club.xml |  |
| `Pmx0` | Maximum Questions | 最大问题 | editor/format/database/comp.xml | comp |
| `Pmx1` | Maximum Questions | 最大问题 | editor/format/database/comp.xml | comp |
| `Pmx2` | Maximum Questions | 最大问题 | editor/format/database/comp.xml |  |
| `Pmx3` | Maximum Questions | 最大问题 | editor/format/database/comp.xml |  |
| `Pmx4` | Maximum Questions | 最大问题 | editor/format/database/comp.xml |  |
| `Pmx5` | Maximum Questions | 最大问题 | editor/format/database/comp.xml |  |
| `Cemx` | Maximum Turnout | 最大到场人数 | editor/format/database/club.xml | club |
| `Msid` | Media Source | 媒体来源 | editor/format/database/club.xml |  |
| `Cphi` | Medical Team | 医疗球队 | editor/format/database/club.xml | club |
| `Nphi` | Medical Team | 医疗球队 | editor/format/database/national team container.xml | natc |
| `Pmce` | Midfielder Central | 中中场 | editor/format/database/player.xml | pers |
| `Pmls` | Midfielder Left | 左中场 | editor/format/database/player.xml | pers |
| `Pmrs` | Midfielder Right | 右中场 | editor/format/database/player.xml | pers |
| `mnag` | Min Age Between Age Of 18 And 23 Only | 最小年龄之间年龄的18与23仅 | editor/format/database/person.xml |  |
| `sfCi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `sfMi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `sfSi` | Min Wage | 最低工资 | editor/format/database/comp.xml |  |
| `ssCi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `ssMi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `syCi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `syMi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `sySi` | Min Wage | 最低工资 | editor/format/database/comp.xml | comp |
| `NDmg` | Mind Games | 心理战 | editor/format/database/non player.xml | pers |
| `C2na` | Minimum Attendance | 最低上座 | editor/format/database/club b team.xml | club |
| `C3na` | Minimum Attendance | 最低上座 | editor/format/database/club c team.xml | club |
| `C4na` | Minimum Attendance | 最低上座 | editor/format/database/club d team.xml | club |
| `PFfr` | Minimum Fee Release Clause | 最小费用解约条款 | editor/format/database/contract.xml | pers |
| `Pmfr` | Minimum Fee Release Clause | 最小费用解约条款 | editor/format/database/person.xml | pers |
| `PFfC` | Minimum Fee Release Clause (Clubs in a Continental Competition) | 最小费用解约条款(俱乐部在…中一洲际赛事) | editor/format/database/contract.xml | pers |
| `Pccc` | Minimum Fee Release Clause (Clubs in a Continental Competition) | 最小费用解约条款(俱乐部在…中一洲际赛事) | editor/format/database/person.xml | pers |
| `PFCd` | Minimum Fee Release Clause (Clubs in a Continental Competition) - Expiry Date | 最小费用解约条款(俱乐部在…中一洲际赛事) -到期日期 | editor/format/database/contract.xml |  |
| `Pcae` | Minimum Fee Release Clause (Clubs in a Continental Competition) - Expiry Date | 最小费用解约条款(俱乐部在…中一洲际赛事) -到期日期 | editor/format/database/person.xml | pers |
| `Pccr` | Minimum Fee Release Clause (Clubs in a Major Continental Competition) | 最小费用解约条款(俱乐部在…中一主要洲际赛事) | editor/format/database/person.xml | pers |
| `Pcce` | Minimum Fee Release Clause (Clubs in a Major Continental Competition) - Expiry Date | 最小费用解约条款(俱乐部在…中一主要洲际赛事) -到期日期 | editor/format/database/person.xml | pers |
| `PFfH` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) | 最小费用解约条款(国内俱乐部在…中更高级别) | editor/format/database/contract.xml | pers |
| `Phdr` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) | 最小费用解约条款(国内俱乐部在…中更高级别) | editor/format/database/person.xml | pers |
| `PFHd` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) - Expiry Date | 最小费用解约条款(国内俱乐部在…中更高级别) -到期日期 | editor/format/database/contract.xml |  |
| `Phde` | Minimum Fee Release Clause (Domestic Clubs in Higher Division) - Expiry Date | 最小费用解约条款(国内俱乐部在…中更高级别) -到期日期 | editor/format/database/person.xml | pers |
| `PFfD` | Minimum Fee Release Clause (Domestic Clubs) | 最小费用解约条款(国内俱乐部) | editor/format/database/contract.xml | pers |
| `Pdcf` | Minimum Fee Release Clause (Domestic Clubs) | 最小费用解约条款(国内俱乐部) | editor/format/database/person.xml | pers |
| `PFDd` | Minimum Fee Release Clause (Domestic Clubs) - Expiry Date | 最小费用解约条款(国内俱乐部) -到期日期 | editor/format/database/contract.xml |  |
| `Pdex` | Minimum Fee Release Clause (Domestic Clubs) - Expiry Date | 最小费用解约条款(国内俱乐部) -到期日期 | editor/format/database/person.xml | pers |
| `PFfF` | Minimum Fee Release Clause (Foreign Clubs) | 最小费用解约条款(外籍俱乐部) | editor/format/database/contract.xml | pers |
| `Pfcf` | Minimum Fee Release Clause (Foreign Clubs) | 最小费用解约条款(外籍俱乐部) | editor/format/database/person.xml | pers |
| `PFfd` | Minimum Fee Release Clause (Foreign Clubs) - Expiry Date | 最小费用解约条款(外籍俱乐部) -到期日期 | editor/format/database/contract.xml |  |
| `Pfce` | Minimum Fee Release Clause (Foreign Clubs) - Expiry Date | 最小费用解约条款(外籍俱乐部) -到期日期 | editor/format/database/person.xml | pers |
| `PFfe` | Minimum Fee Release Clause - Expiry Date | 最小费用解约条款-到期日期 | editor/format/database/contract.xml |  |
| `Pmfe` | Minimum Fee Release Clause - Expiry Date | 最小费用解约条款-到期日期 | editor/format/database/person.xml | pers |
| `Pmn0` | Minimum Questions | 最小问题 | editor/format/database/comp.xml | comp |
| `Pmn1` | Minimum Questions | 最小问题 | editor/format/database/comp.xml | comp |
| `Pmn2` | Minimum Questions | 最小问题 | editor/format/database/comp.xml |  |
| `Pmn3` | Minimum Questions | 最小问题 | editor/format/database/comp.xml |  |
| `Pmn4` | Minimum Questions | 最小问题 | editor/format/database/comp.xml |  |
| `Pmn5` | Minimum Questions | 最小问题 | editor/format/database/comp.xml |  |
| `Cemn` | Minimum Turnout | 最小到场人数 | editor/format/database/club.xml | club |
| `PFmc` | Monthly Instalments - Cash | 每月分期付款-现金 | editor/format/database/person.xml |  |
| `PFmm` | Monthly Instalments - Number Of Months | 每月分期付款-号码的月数 | editor/format/database/person.xml |  |
| `mire` | Monthly Interest Repayment | 每月利息偿还 | editor/format/database/club.xml |  |
| `mrep` | Monthly Repayment | 每月偿还 | editor/format/database/club.xml |  |
| `Cmle` | Morale | 士气 | editor/format/database/club.xml | club |
| `NDmo` | Motivating | 激励 | editor/format/database/non player.xml | pers |
| `Csjd` | Move In Date | 移动在…中日期 | editor/format/database/club.xml | club |
| `PDmv` | Movement | 移动 | editor/format/database/player.xml | pers |
| `PMML` | Moves Ball To Left Foot Before Dribble Attempt | 移动球至离开脚之前盘带尝试 | editor/format/database/player.xml | pers |
| `PMMR` | Moves Ball To Right Foot Before Dribble Attempt | 移动球至右脚之前盘带尝试 | editor/format/database/player.xml | pers |
| `PMmc` | Moves Into Channels | 移动进入肋部 | editor/format/database/player.xml | pers |
| `AGna` | Name | 名称 | editor/format/database/agreement.xml | agrm |
| `AWna` | Name | 名称 | editor/format/database/award.xml | awar |
| `C2nm` | Name | 名称 | editor/format/database/club b team.xml | club |
| `C3nm` | Name | 名称 | editor/format/database/club c team.xml | club |
| `C4nm` | Name | 名称 | editor/format/database/club d team.xml | club |
| `Dnam` | Name | 名称 | editor/format/database/derby.xml | drbr |
| `Inam` | Name | 名称 | editor/format/database/injury.xml | inju |
| `Mnam` | Name | 名称 | editor/format/database/media source.xml | mdso |
| `Nnam` | Name | 名称 | editor/format/database/nation.xml | natc, nati |
| `PTna` | Name | 名称 | editor/format/database/description.xml | dscr |
| `SNna` | Name | 名称 | editor/format/database/stage name.xml | stgn |
| `Tlna` | Name | 名称 | editor/format/database/team.xml |  |
| `cnam` | Name | 名称 | editor/format/database/comp.xml | comp |
| `dAPw` | Name | 名称 | editor/format/database/award.xml | awar, club, comp, team |
| `dbnm` | Name | 名称 | editor/format/format.xml | agrm, awar, city, club, comp, cont, curr, drbr, dscr, inju, lang, lcrg, mdso, natc, nati, pers, prnm, regi, stad, stgn, team, weat |
| `name` | Name | 名称 | editor/format/database/alternative names.xml |  |
| `AWni` | Nation | 国家 | editor/format/database/award.xml | awar |
| `CPnt` | Nation | 国家 | editor/format/database/person.xml |  |
| `Cnti` | Nation | 国家 | editor/format/database/city.xml | city, club, team |
| `Lnat` | Nation | 国家 | editor/format/database/language.xml | lang, lcrg |
| `NTCn` | Nation | 国家 | editor/format/database/national team container.xml | natc |
| `NbPn` | Nation | 国家 | editor/format/database/nation.xml |  |
| `Pbsn` | Nation | 国家 | editor/format/database/player.xml |  |
| `Pnai` | Nation | 国家 | editor/format/database/person.xml | pers |
| `Pnaj` | Nation | 国家 | editor/format/database/person.xml | pers |
| `Pnti` | Nation | 国家 | editor/format/database/person name.xml | pers, prnm |
| `Snti` | Nation | 国家 | editor/format/database/stadium.xml | stad |
| `cnti` | Nation | 国家 | editor/format/database/comp.xml | comp |
| `nfrn` | Nation | 国家 | editor/format/database/nation.xml |  |
| `rule_group` | Nation | 国家 | editor/format/format.xml |  |
| `Pndf` | Nation Declared For | 国家已申报用于 | editor/format/database/person.xml | pers |
| `Pdny` | Nation Declared For At Youth Level | 国家已申报用于在青年等级 | editor/format/database/person.xml | pers |
| `Pndy` | Nation Declared For At Youth Level | 国家已申报用于在青年等级 | editor/format/database/person.xml | pers |
| `CNse` | Nation Newgen Specifications | 国家随机生成球员规格 | editor/format/database/club.xml | club |
| `Pnbi` | Nation Of Birth | 国家的出生 | editor/format/database/person.xml | pers |
| `CNtp` | Nation Transfer Preferences | 国家转会偏好 | editor/format/database/club.xml | club |
| `Nntp` | Nation Transfer Preferences | 国家转会偏好 | editor/format/database/national team container.xml | natc |
| `Pnts` | National Service Status | 国家的服务状态 | editor/format/database/player.xml | pers |
| `Nnsi` | National Stadium | 国家的球场 | editor/format/database/nation.xml | nati |
| `tcls` | National Teams | 国家的球队 | editor/format/database ui/db record lists.xml |  |
| `Pnat` | Nationality | 国籍 | editor/format/database/person.xml | pers |
| `PnrI` | Nationality Info | 国籍信息 | editor/format/database/person.xml | pers |
| `ntin` | Nationality Info | 国籍信息 | editor/format/database/person.xml |  |
| `Nnty` | Nationality Name | 国籍名称 | editor/format/database/nation.xml | nati |
| `Mnti` | Nations | 国家 | editor/format/database/media source.xml | mdso |
| `ntls` | Nations | 国家 | editor/format/database ui/db record lists.xml |  |
| `Nefr` | Nations Treated as EU | 国家对待作为欧盟 | editor/format/database/nation.xml | nati |
| `Nnfr` | Nations Treated as Non-Foreign | 国家对待作为非外籍 | editor/format/database/nation.xml | nati |
| `PDnf` | Natural Fitness | 天生体能 | editor/format/database/player.xml | pers |
| `Pnft` | Natural Fitness | 天生体能 | editor/format/database/player.xml | pers |
| `Snbs` | Nearby Stadium | 附近球场 | editor/format/database/stadium.xml | stad |
| `NNeg` | Negotiating | 谈判 | editor/format/database/non player.xml | pers |
| `tmnv` | Never Used | 从不已使用 | editor/format/database/club.xml |  |
| `Cncl` | New Club | 新俱乐部 | editor/format/database/club.xml | club |
| `Cnec` | New Club Link | 新俱乐部关联 | editor/format/database/club.xml | club |
| `Csmn` | New Stadium | 新球场 | editor/format/database/club.xml | club |
| `Snew` | New Stadium | 新球场 | editor/format/database/club.xml |  |
| `C2nd` | Next Division | 下一级别 | editor/format/database/club b team.xml | club |
| `C3nd` | Next Division | 下一级别 | editor/format/database/club c team.xml | club |
| `C4nd` | Next Division | 下一级别 | editor/format/database/club d team.xml | club |
| `Cndi` | Next Division | 下一级别 | editor/format/database/club.xml | club |
| `Tndi` | Next Division | 下一级别 | editor/format/database/team.xml | team |
| `Tnod` | Next Other Division | 下一个其他级别 | editor/format/database/team.xml | team |
| `PFns` | Next Sale Percentage | 下一个出售百分比 | editor/format/database/person.xml | pers |
| `Cnod` | Next Secondary Division | 下一个次级级别 | editor/format/database/club.xml | club |
| `Jcnc` | Nice | 友善 | editor/format/database/journalist.xml | pers |
| `TCnn` | Nickname | 绰号 | editor/format/database/club.xml | club, natc |
| `cnod` | No Data For Year | 无数据用于年 | editor/format/database/comp.xml |  |
| `PnCV` | No Personal Objectives | 无个人目标 | editor/format/database/person.xml | pers |
| `CnCV` | No Supporter Objectives | 无支持者目标 | editor/format/database/club.xml | club |
| `stnm` | No. Matches | 无.比赛 | editor/format/database/club.xml |  |
| `Pnph` | Non Playing History | 非出场历史 | editor/format/database/person.xml | pers |
| `PFpr` | Non Promotion Release Clause | 非升级解约条款 | editor/format/database/contract.xml | pers |
| `Pnpr` | Non Promotion Release Clause | 非升级解约条款 | editor/format/database/person.xml | pers |
| `Pmcr` | Non-Playing Job Offer Release Clause | 非球员职位报价解约条款 | editor/format/database/person.xml | pers |
| `cnor` | North Boundary (Regional Division) | 北边界(地区性级别) | editor/format/database/comp.xml | comp |
| `numb` | Number | 号码 | editor/format/database/alternative names.xml |  |
| `nmcl` | Number Colour | 号码颜色 | editor/format/database/team kit.xml |  |
| `Pbng` | Number Matches | 号码比赛 | editor/format/database/player.xml |  |
| `NDBC` | Number Of Changes | 号码的变更 | editor/format/format.xml | agrm, awar, city, club, comp, cont, curr, drbr, dscr, inju, lang, lcrg, mdso, natc, nati, pers, regi, stad, stgn, team, weat |
| `FDBC` | Number Of Failed Changes | 号码的失败变更 | editor/format/format.xml | agrm, awar, city, club, comp, cont, curr, drbr, dscr, inju, lang, lcrg, mdso, natc, nati, pers, regi, stad, stgn, team, weat |
| `Csth` | Number Of Season Ticket Holders | 号码的赛季球票持有者 | editor/format/database/club.xml | club |
| `nmoc` | Number Outline Colour | 号码轮廓颜色 | editor/format/database/team kit.xml |  |
| `Pbnd` | Number of Days | 号码的天数 | editor/format/database/player.xml |  |
| `ORLS` | OOP Role Scores | 无球角色评分 | editor/format/database/player.xml | pers |
| `Pob0` | Obligatory | 强制 | editor/format/database/comp.xml | comp |
| `Pob1` | Obligatory | 强制 | editor/format/database/comp.xml | comp |
| `Pob2` | Obligatory | 强制 | editor/format/database/comp.xml |  |
| `Pob3` | Obligatory | 强制 | editor/format/database/comp.xml |  |
| `Pob4` | Obligatory | 强制 | editor/format/database/comp.xml |  |
| `Pob5` | Obligatory | 强制 | editor/format/database/comp.xml |  |
| `Potb` | Off The Ball | 无球跑动 | editor/format/database/player.xml | pers |
| `NT60` | Offer high Promotion wage percentage increases | 报价高升级工资百分比增加 | editor/format/database/non player.xml | pers |
| `NT61` | Offer high Relegation wage percentage decreases | 报价高降级工资百分比减少 | editor/format/database/non player.xml | pers |
| `Pion` | On Loan | …上租借 | editor/format/database/person.xml | pers |
| `onln` | On Loan | …上租借 | editor/format/database/person.xml |  |
| `Pirc` | On Rolling Contract | …上滚动合同 | editor/format/database/person.xml | pers |
| `PDoo` | One On Ones | 单刀 | editor/format/database/player.xml | pers |
| `Pooo` | One On Ones | 单刀 | editor/format/database/player.xml | pers |
| `PF1A` | One-Year Extension After League Games (Avoid Relegation Final Season) | 一年续约之后联赛比赛(避免降级决赛赛季) | editor/format/database/contract.xml | pers |
| `Pyar` | One-Year Extension After League Games (Avoid Relegation Final Season) | 一年续约之后联赛比赛(避免降级决赛赛季) | editor/format/database/person.xml | pers |
| `PFLG` | One-Year Extension After League Games (Final Season) | 一年续约之后联赛比赛(决赛赛季) | editor/format/database/contract.xml |  |
| `Pcxl` | One-Year Extension After League Games (Final Season) | 一年续约之后联赛比赛(决赛赛季) | editor/format/database/person.xml | pers |
| `PF1P` | One-Year Extension After League Games (Promoted Final Season) | 一年续约之后联赛比赛(已升级决赛赛季) | editor/format/database/contract.xml | pers |
| `Pypr` | One-Year Extension After League Games (Promoted Final Season) | 一年续约之后联赛比赛(已升级决赛赛季) | editor/format/database/person.xml | pers |
| `NT57` | Operate without an Assistant Manager | 运作无一助理主教练 | editor/format/database/non player.xml | pers |
| `CBDo` | Opposition | 对手 | editor/format/database/club.xml | club, natc |
| `CBWo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CFGo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CGLo` | Opposition | 对手 | editor/format/database/club.xml | club |
| `CGMo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CHAo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CHLo` | Opposition | 对手 | editor/format/database/club.xml | club |
| `CHSo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CLAo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `COPo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `COSo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CYPo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `CYSo` | Opposition | 对手 | editor/format/database/club.xml | club, comp, natc |
| `tcop` | Opposition | 对手 | editor/format/database/club.xml |  |
| `CBDa` | Opposition Goals | 对手进球 | editor/format/database/club.xml | club, natc |
| `CBWa` | Opposition Goals | 对手进球 | editor/format/database/club.xml | club, comp, natc |
| `CHLa` | Opposition Goals | 对手进球 | editor/format/database/club.xml | club |
| `CHSa` | Opposition Goals | 对手进球 | editor/format/database/club.xml | club, comp, natc |
| `PFCX` | Optional Contract Extension By Club | 可选合同续约按俱乐部 | editor/format/database/contract.xml | pers |
| `Paco` | Optional Contract Extension By Club | 可选合同续约按俱乐部 | editor/format/database/person.xml | pers |
| `dbor` | Order | 顺序 | editor/format/format.xml |  |
| `orvs` | Original Database Version | 原始数据库版本 | editor/format/format.xml |  |
| `amot` | Original Debt | 原始债务 | editor/format/database/club.xml |  |
| `Prls` | Other | 其他 | editor/format/database/person.xml | pers |
| `Coin` | Other Income | 其他收入 | editor/format/database/club.xml | club |
| `Ponc` | Other Nation Caps | 其他国家国家队出场 | editor/format/database/person.xml | pers |
| `Pony` | Other Nation Youth Caps | 其他国家青年国家队出场 | editor/format/database/person.xml | pers |
| `ottm` | Other Team | 其他球队 | editor/format/database/club.xml |  |
| `ksou` | Outline | 轮廓 | editor/format/database/team kit.xml |  |
| `Pcon` | Overall Physical Condition | 总体身体状况 | editor/format/database/player.xml | pers |
| `Sowi` | Owner | 所有者 | editor/format/database/stadium.xml | stad |
| `Cown` | Ownership Type | 所有权类型 | editor/format/database/club.xml | club |
| `PDpc` | Pace | 速度 | editor/format/database/player.xml | pers |
| `Ppac` | Pace | 速度 | editor/format/database/player.xml | pers |
| `cpcm` | Parent Competition | 母队赛事 | editor/format/database/comp.xml | comp |
| `PDps` | Passing | 传球 | editor/format/database/player.xml | pers |
| `Ppas` | Passing | 传球 | editor/format/database/player.xml | pers |
| `Csps` | Passion | 激情 | editor/format/database/club.xml | club |
| `PPsT` | Past Transfers | 过去转会 | editor/format/database/person.xml | pers |
| `Apat` | Patience | 耐心 | editor/format/database/agent.xml | pers |
| `Cspt` | Patience | 耐心 | editor/format/database/club.xml | club |
| `NDpt` | Patience | 耐心 | editor/format/database/non player.xml | pers |
| `NT58` | Pay fees upfront | 支付费用前锋位置 | editor/format/database/non player.xml | pers |
| `PkCA` | Peak Current Ability | 巅峰当前能力 | editor/format/database/player.xml | pers |
| `PkPA` | Peak Potential Ability | 巅峰潜力能力 | editor/format/database/player.xml | pers |
| `PMbp` | Penalty Box Player | 点球禁区球员 | editor/format/database/player.xml | pers |
| `PDpn` | Penalty Taking | 点球 | editor/format/database/player.xml | pers |
| `Ppen` | Penalty Taking | 点球 | editor/format/database/player.xml | pers |
| `prls` | People | 人物 | editor/format/database ui/db record lists.xml |  |
| `NDmm` | People Management | 人物管理 | editor/format/database/non player.xml | pers |
| `Llgp` | Percentage | 百分比 | editor/format/database/local region.xml |  |
| `fri%` | Percentage Chance Of Friendly Each Year | 百分比机会的友谊赛每个年 | editor/format/database/club.xml |  |
| `CPCL` | Percentage Of Club Compensation Required For Managerial Role | 百分比的俱乐部补偿金必需用于主教练的角色 | editor/format/database/contract.xml |  |
| `PFCm` | Percentage Of Club Compensation Required For Managerial Role | 百分比的俱乐部补偿金必需用于主教练的角色 | editor/format/database/person.xml | pers |
| `Ppcl` | Percentage Of Club Compensation Required For Managerial Role | 百分比的俱乐部补偿金必需用于主教练的角色 | editor/format/database/person.xml | pers |
| `PFGR` | Percentage of Gate Receipts paid to Player | 百分比的门票收入收入已支付至球员 | editor/format/database/person.xml | pers |
| `PFSp` | Percentage of Wages paid by Sponsor | 百分比的工资已支付按赞助商 | editor/format/database/person.xml | pers |
| `pwgp` | Percentage of loan player wage paid by parent club | 百分比的租借球员工资已支付按母队俱乐部 | editor/format/database/club.xml |  |
| `PUnP` | Person | 人物 | editor/format/database/club.xml |  |
| `RP00` | Person | 人物 | editor/format/database/club.xml |  |
| `RP01` | Person | 人物 | editor/format/database/club.xml |  |
| `RP02` | Person | 人物 | editor/format/database/club.xml |  |
| `RP03` | Person | 人物 | editor/format/database/club.xml |  |
| `RP04` | Person | 人物 | editor/format/database/club.xml |  |
| `RP05` | Person | 人物 | editor/format/database/club.xml |  |
| `RP06` | Person | 人物 | editor/format/database/club.xml |  |
| `RP07` | Person | 人物 | editor/format/database/club.xml |  |
| `RP08` | Person | 人物 | editor/format/database/club.xml |  |
| `RP09` | Person | 人物 | editor/format/database/club.xml |  |
| `RP10` | Person | 人物 | editor/format/database/club.xml |  |
| `RP11` | Person | 人物 | editor/format/database/club.xml |  |
| `RP12` | Person | 人物 | editor/format/database/club.xml |  |
| `RP13` | Person | 人物 | editor/format/database/club.xml |  |
| `RP14` | Person | 人物 | editor/format/database/club.xml |  |
| `RP15` | Person | 人物 | editor/format/database/club.xml |  |
| `RP16` | Person | 人物 | editor/format/database/club.xml |  |
| `RP17` | Person | 人物 | editor/format/database/club.xml |  |
| `RP18` | Person | 人物 | editor/format/database/club.xml |  |
| `RP19` | Person | 人物 | editor/format/database/club.xml |  |
| `RP20` | Person | 人物 | editor/format/database/club.xml |  |
| `RP21` | Person | 人物 | editor/format/database/club.xml |  |
| `RP22` | Person | 人物 | editor/format/database/club.xml |  |
| `RP23` | Person | 人物 | editor/format/database/club.xml |  |
| `RP24` | Person | 人物 | editor/format/database/club.xml |  |
| `RP25` | Person | 人物 | editor/format/database/club.xml |  |
| `RP26` | Person | 人物 | editor/format/database/club.xml |  |
| `RP27` | Person | 人物 | editor/format/database/club.xml |  |
| `RP28` | Person | 人物 | editor/format/database/club.xml |  |
| `RP29` | Person | 人物 | editor/format/database/club.xml |  |
| `RP30` | Person | 人物 | editor/format/database/club.xml |  |
| `RP31` | Person | 人物 | editor/format/database/club.xml |  |
| `RP32` | Person | 人物 | editor/format/database/club.xml |  |
| `RP33` | Person | 人物 | editor/format/database/club.xml |  |
| `RP34` | Person | 人物 | editor/format/database/club.xml |  |
| `RP35` | Person | 人物 | editor/format/database/club.xml |  |
| `RP36` | Person | 人物 | editor/format/database/club.xml |  |
| `RP37` | Person | 人物 | editor/format/database/club.xml |  |
| `RP38` | Person | 人物 | editor/format/database/club.xml |  |
| `RP39` | Person | 人物 | editor/format/database/club.xml |  |
| `RP40` | Person | 人物 | editor/format/database/club.xml |  |
| `RP41` | Person | 人物 | editor/format/database/club.xml |  |
| `RP42` | Person | 人物 | editor/format/database/club.xml |  |
| `RP43` | Person | 人物 | editor/format/database/club.xml |  |
| `RP44` | Person | 人物 | editor/format/database/club.xml |  |
| `RP45` | Person | 人物 | editor/format/database/club.xml |  |
| `RP46` | Person | 人物 | editor/format/database/club.xml |  |
| `RP47` | Person | 人物 | editor/format/database/club.xml |  |
| `RP48` | Person | 人物 | editor/format/database/club.xml |  |
| `RP64` | Person | 人物 | editor/format/database/club.xml |  |
| `pers` | Person | 人物 | editor/format/database/club.xml |  |
| `Ptyp` | Person Type | 人物类型 | editor/format/database/person.xml | pers |
| `ppty` | Person Type | 人物类型 | editor/format/database/nation.xml |  |
| `NDda` | Physicality Of Play | 身体对抗的比赛 | editor/format/database/non player.xml | pers |
| `Ccjp` | Physio | 理疗师 | editor/format/database/club.xml | club |
| `PPph` | Physio | 理疗师 | editor/format/database/person.xml | pers |
| `Pcjp` | Physio | 理疗师 | editor/format/database/comp.xml | comp |
| `NDph` | Physiotherapy | 理疗 | editor/format/database/non player.xml | pers |
| `pick` | Pick | 顺位 | editor/format/database/club.xml |  |
| `Spln` | Pitch Length | 草皮长度 | editor/format/database/stadium.xml | stad |
| `Spty` | Pitch Type | 草皮类型 | editor/format/database/club.xml | club, stad |
| `PMps` | Places Shots | 名次射门 | editor/format/database/player.xml | pers |
| `plfr` | Play Friendlies | 比赛友谊赛 | editor/format/database/club.xml |  |
| `CFGp` | Player | 球员 | editor/format/database/club.xml | club, comp, natc |
| `CGLp` | Player | 球员 | editor/format/database/club.xml | club |
| `CGMp` | Player | 球员 | editor/format/database/club.xml | club, comp, natc |
| `CHFp` | Player | 球员 | editor/format/database/club.xml | club |
| `CHGp` | Player | 球员 | editor/format/database/club.xml | club, comp |
| `CHRp` | Player | 球员 | editor/format/database/club.xml | club |
| `CMAp` | Player | 球员 | editor/format/database/club.xml | club, comp |
| `CMCp` | Player | 球员 | editor/format/database/club.xml | club, comp |
| `CMGp` | Player | 球员 | editor/format/database/club.xml | club, comp |
| `CMOp` | Player | 球员 | editor/format/database/club.xml | club |
| `COPp` | Player | 球员 | editor/format/database/club.xml | club, comp, natc |
| `COSp` | Player | 球员 | editor/format/database/club.xml | club, comp, natc |
| `CYPp` | Player | 球员 | editor/format/database/club.xml | club, comp, natc |
| `CYSp` | Player | 球员 | editor/format/database/club.xml | club, comp, natc |
| `NApe` | Player | 球员 | editor/format/database/national team container.xml | natc |
| `NGpe` | Player | 球员 | editor/format/database/national team container.xml | natc |
| `NHPp` | Player | 球员 | editor/format/database/national team container.xml | natc |
| `NHRp` | Player | 球员 | editor/format/database/national team container.xml | natc |
| `NMEp` | Player | 球员 | editor/format/database/national team container.xml | natc |
| `PtPl` | Player | 球员 | editor/format/database/club.xml |  |
| `rsnp` | Player | 球员 | editor/format/database/club.xml |  |
| `per1` | Player 1 | 球员1 | editor/format/database/club.xml |  |
| `per2` | Player 2 | 球员2 | editor/format/database/club.xml |  |
| `Cbbl` | Player Buy Back Clauses | 球员购买后撤条款 | editor/format/database/club.xml | club |
| `CFGn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp, natc |
| `CGLn` | Player Name | 球员名称 | editor/format/database/club.xml | club |
| `CGMn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp, natc |
| `CHFn` | Player Name | 球员名称 | editor/format/database/club.xml | club |
| `CHGn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp |
| `CHRn` | Player Name | 球员名称 | editor/format/database/club.xml | club |
| `CMAn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp |
| `CMCn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp |
| `CMGn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp |
| `CMOn` | Player Name | 球员名称 | editor/format/database/club.xml | club |
| `COPn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp, natc |
| `COSn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp, natc |
| `CYPn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp, natc |
| `CYSn` | Player Name | 球员名称 | editor/format/database/club.xml | club, comp, natc |
| `NHPn` | Player Name | 球员名称 | editor/format/database/national team container.xml | natc |
| `NHRn` | Player Name | 球员名称 | editor/format/database/national team container.xml | natc |
| `NMEn` | Player Name | 球员名称 | editor/format/database/national team container.xml | natc |
| `CPsL` | Player Partnerships | 球员合作关系 | editor/format/database/club.xml | club |
| `plrl` | Player Rights Lost | 球员权利负 | editor/format/database/club.xml |  |
| `plrr` | Player Rights Received | 球员权利收到 | editor/format/database/club.xml |  |
| `pcpt` | Player Testimonial List | 球员纪念赛列表 | editor/format/database/club.xml | club |
| `C1sq` | Players | 球员 | editor/format/database/club.xml | club |
| `C2sq` | Players | 球员 | editor/format/database/club b team.xml | club |
| `C3sq` | Players | 球员 | editor/format/database/club c team.xml | club |
| `C4sq` | Players | 球员 | editor/format/database/club d team.xml | club |
| `plar` | Players Arriving | 球员到来 | editor/format/database/club.xml |  |
| `Calo` | Players Away On Loan | 球员客场…上租借 | editor/format/database/club.xml | club |
| `plde` | Players Departing | 球员离开 | editor/format/database/club.xml |  |
| `golo` | Players Go On Loan | 球员前往…上租借 | editor/format/database/club.xml |  |
| `frly` | Players Move Freely | 球员移动自由 | editor/format/database/club.xml |  |
| `Clnp` | Players On Loan | 球员…上租借 | editor/format/database/club.xml | club |
| `bttr` | Players with the B Team train alongside players from the main club | 球员带（冠词）占位符球队训练并列球员来自（冠词）主要俱乐部 | editor/format/database/club.xml |  |
| `Plhs` | Playing History | 出场历史 | editor/format/database/person.xml | pers |
| `PMpf` | Plays Ball With Feet | 出场球带脚 | editor/format/database/player.xml | pers |
| `PMnt` | Plays No Through Balls | 出场无通过球 | editor/format/database/player.xml | pers |
| `PM12` | Plays One-Twos | 出场二过一 | editor/format/database/player.xml | pers |
| `PMss` | Plays Short Simple Passes | 出场简称简单传球 | editor/format/database/player.xml | pers |
| `PMbg` | Plays With Back To Goal | 出场带后撤至进球 | editor/format/database/player.xml | pers |
| `SNpn` | Plural Name | 复数名称 | editor/format/database/stage name.xml | stgn |
| `pnts` | Points | 积分 | editor/format/database/comp.xml |  |
| `Ppos` | Position | 位置 | editor/format/database/player.xml | pers |
| `Ppsr` | Position | 位置 | editor/format/database/player.xml | pers |
| `Cipp` | Position (In Possession) | 位置（有球） | editor/format/database/non player.xml |  |
| `Copp` | Position (Out of Possession) | 位置（无球） | editor/format/database/non player.xml |  |
| `PRSS` | Position Scores | 位置得分 | editor/format/database/player.xml | pers |
| `PDpt` | Positioning | 位置感 | editor/format/database/player.xml | pers |
| `Ppsn` | Positioning | 位置感 | editor/format/database/player.xml | pers |
| `PMlf` | Possesses Long Flat Throw | 拥有长扁平掷球 | editor/format/database/player.xml | pers |
| `Npta` | Potential Ability | 潜力能力 | editor/format/database/non player.xml | pers |
| `Opta` | Potential Ability | 潜力能力 | editor/format/database/official.xml | pers |
| `PPAB` | Potential Ability | 潜力能力 | editor/format/database/player.xml | pers |
| `PPMX` | Potential Ability | 潜力能力 | editor/format/database/player.xml |  |
| `PPAR` | Potential Ability Range | 潜力能力范围 | editor/format/database/player.xml | pers |
| `Melf` | Predicted League Finish | 预测联赛射门 | editor/format/database/club.xml |  |
| `Plcp` | Preferred Central Position | 偏好中路位置 | editor/format/database/player.xml | pers |
| `Cpfr` | Preferred Formation | 偏好阵型 | editor/format/database/club.xml | club |
| `Nppf` | Preferred Formation | 偏好阵型 | editor/format/database/non player.xml | pers |
| `Nprf` | Preferred Formation | 偏好阵型 | editor/format/database/national team container.xml | natc |
| `oopF` | Preferred Formation (Out of Possession) | 偏好阵型(出的控球) | editor/format/database/non player.xml | pers |
| `SPan` | Preferred Set Piece Attacking Numbers | 偏好设置定位球进攻数量 | editor/format/database/non player.xml | pers |
| `Spdl` | Preferred Set Piece Defending Free Kicks | 偏好设置定位球防守自由踢球 | editor/format/database/non player.xml | pers |
| `SPDm` | Preferred Set Piece Defensive Marking | 偏好设置定位球防守盯人 | editor/format/database/non player.xml | pers |
| `SPdn` | Preferred Set Piece Defensive Numbers | 偏好设置定位球防守数量 | editor/format/database/non player.xml | pers |
| `SPaf` | Preferred Set Piece Delivery Target | 偏好设置定位球传中方式目标 | editor/format/database/non player.xml | pers |
| `SPdt` | Preferred Set Piece Delivery Type | 偏好设置定位球传中方式类型 | editor/format/database/non player.xml | pers |
| `SPpd` | Preferred Set Piece Post Defence | 偏好设置定位球职位防守 | editor/format/database/non player.xml | pers |
| `Ppsq` | Preferred Squad Number | 首选球衣号码 | editor/format/database/person.xml | pers |
| `Oprs` | Pressure | 抗压 | editor/format/database/official.xml | pers |
| `Ppre` | Pressure | 抗压 | editor/format/database/person.xml | pers |
| `Ppro` | Professionalism | 职业素养 | editor/format/database/person.xml | pers |
| `prof` | Proficiency | 熟练度 | editor/format/database/person.xml |  |
| `proe` | Proficiency Description | 熟练度描述 | editor/format/database/person.xml |  |
| `Cepr` | Promises | 承诺 | editor/format/database/club.xml | club |
| `PFpi` | Promotion Wage Rise | 升级涨薪 | editor/format/database/contract.xml | pers |
| `Pcpi` | Promotion Wage Rise | 升级涨薪 | editor/format/database/person.xml | pers |
| `Pttp` | Punching (Tendency) | 击球（倾向） | editor/format/database/player.xml | pers |
| `C2ri` | Random ID | 随机标识 | editor/format/database/club b team.xml | club |
| `C3ri` | Random ID | 随机标识 | editor/format/database/club c team.xml | club |
| `C4ri` | Random ID | 随机标识 | editor/format/database/club d team.xml | club |
| `rdui` | Random ID | 随机标识 | editor/format/database/agreement.xml | agrm, awar, city, club, comp, cont, curr, drbr, dscr, inju, lang, lcrg, mdso, natc, nati, pers, regi, stad, stgn, weat |
| `cbrl` | Ranking | 排名 | editor/format/database/contract.xml |  |
| `rtng` | Rating | 评分 | editor/format/database/national team container.xml |  |
| `reas` | Reason | 原因 | editor/format/database/comp.xml |  |
| `ERCA` | Recommended Current Ability | 推荐当前能力 | editor/format/database/player.xml | pers |
| `ERCL` | Recommended Current Ability | 推荐当前能力 | editor/format/database/player.xml | pers |
| `NRCA` | Recommended Current Ability | 推荐当前能力 | editor/format/database/non player.xml | pers |
| `scor` | Recommended Current Ability | 推荐当前能力 | editor/format/database/non player.xml |  |
| `NRCJ` | Recommended Current Ability - Job Role | 推荐当前能力-职位角色 | editor/format/database/non player.xml | pers |
| `Oref` | Refereeing | 裁判 | editor/format/database/official.xml | pers |
| `PDrf` | Reflexes | 反应 | editor/format/database/player.xml | pers |
| `Pref` | Reflexes | 反应 | editor/format/database/player.xml | pers |
| `PMrf` | Refrains From Taking Long Shots | 避免来自采取长射门 | editor/format/database/player.xml | pers |
| `Nrgi` | Region | 地区 | editor/format/database/nation.xml | nati |
| `nfrr` | Region | 地区 | editor/format/database/nation.xml |  |
| `regi` | Region | 地区 | editor/format/database/national team container.xml |  |
| `Prbi` | Region Of Birth | 地区的出生 | editor/format/database/person.xml | pers |
| `Nrtp` | Region Transfer Preferences | 地区转会偏好 | editor/format/database/national team container.xml | natc |
| `Crdl` | Regional Divisions | 地区性级别 | editor/format/database/club.xml | club |
| `Ccsf` | Regular Starter | 常规首发 | editor/format/database/club.xml | club |
| `Pcsf` | Regular Starter | 常规首发 | editor/format/database/comp.xml | comp |
| `PFrf` | Relegation Release Clause | 降级解约条款 | editor/format/database/contract.xml | pers |
| `Prrf` | Relegation Release Clause | 降级解约条款 | editor/format/database/person.xml | pers |
| `PFrd` | Relegation Wage Drop | 降级降薪 | editor/format/database/contract.xml | pers |
| `Pcrd` | Relegation Wage Drop | 降级降薪 | editor/format/database/person.xml | pers |
| `rnin` | Renew Income | 续约收入 | editor/format/database/club.xml |  |
| `C2rp` | Reputation | 声望 | editor/format/database/club b team.xml | club |
| `C3rp` | Reputation | 声望 | editor/format/database/club c team.xml | club |
| `C4rp` | Reputation | 声望 | editor/format/database/club d team.xml | club |
| `Crep` | Reputation | 声望 | editor/format/database/club.xml | club |
| `Nrep` | Reputation | 声望 | editor/format/database/national team container.xml | natc |
| `Orep` | Reputation | 声望 | editor/format/database/official.xml | pers |
| `repu` | Reputation Range | 声望范围 | editor/format/database/national team container.xml |  |
| `CRTM` | Reserve Teams | 预备队球队 | editor/format/database/comp.xml | comp |
| `CRtm` | Reserve Teams | 预备队球队 | editor/format/database/comp.xml | comp |
| `Crty` | Reserve Teams | 预备队球队 | editor/format/database/club.xml | club |
| `CSrs` | Reserve Teams To Create | 预备队球队至创建 | editor/format/database/club.xml | club |
| `NDrs` | Resources | 资源/组队 | editor/format/database/non player.xml | pers |
| `TCrs` | Responsibilities | 职责 | editor/format/database/club.xml | club, natc |
| `PUnI` | Responsibility | 职责 | editor/format/database/club.xml |  |
| `PErt` | Retirements | 退役 | editor/format/database/person.xml | pers |
| `Pslr` | Retiring After Spell At Current Club | 退役之后时段在当前俱乐部 | editor/format/database/person.xml | pers |
| `Srrf` | Retractable Roof | 可开合顶棚 | editor/format/database/stadium.xml | stad |
| `Chsd` | Rich Benefactor | 富有资助人 | editor/format/database/club.xml | club |
| `Chaf` | Rich Benefactor Increases Starting Finances | 富有资助人增加初始财务 | editor/format/database/club.xml | club |
| `PDri` | Right Foot | 右脚 | editor/format/database/player.xml | pers |
| `Prft` | Right Foot | 右脚 | editor/format/database/player.xml | pers |
| `Crvc` | Rival Clubs | 死敌俱乐部 | editor/format/database/club.xml | club |
| `Nrvn` | Rival Nations | 死敌国家 | editor/format/database/national team container.xml | natc |
| `jobr` | Role | 角色 | editor/format/database/non player.xml |  |
| `role` | Role | 角色 | editor/format/database/player.xml |  |
| `Cipr` | Role (In Possession) | 角色（有球） | editor/format/database/non player.xml |  |
| `Copr` | Role (Out of Possession) | 角色（无球） | editor/format/database/non player.xml |  |
| `NRLS` | Role Scores | 角色得分 | editor/format/database/non player.xml | pers |
| `Porl` | Role Used To Fill Empty Attributes | 角色已使用至填补空属性 | editor/format/database/player.xml | pers |
| `roun` | Round | 轮次 | editor/format/database/club.xml |  |
| `Orun` | Running Line | 运营行 | editor/format/database/official.xml | pers |
| `PMrl` | Runs With Ball Down Left | 跑动带球下离开 | editor/format/database/player.xml | pers |
| `PMrr` | Runs With Ball Down Right | 跑动带球下右 | editor/format/database/player.xml | pers |
| `PMro` | Runs With Ball Often | 跑动带球经常 | editor/format/database/player.xml | pers |
| `PMbr` | Runs With Ball Rarely | 跑动带球很少 | editor/format/database/player.xml | pers |
| `PMrc` | Runs With Ball Through The Centre | 跑动带球通过（冠词）中心 | editor/format/database/player.xml | pers |
| `PDro` | Rushing Out (Tendency) | 出击（倾向） | editor/format/database/player.xml | pers |
| `Prou` | Rushing Out (Tendency) | 出击（倾向） | editor/format/database/player.xml | pers |
| `smbo` | Same Board | 相同董事会 | editor/format/database/club.xml |  |
| `EDsc` | Schedule | 日程 | editor/format/database/national team container.xml | comp, natc |
| `Ascp` | Scope | 范围 | editor/format/database/agent.xml | pers |
| `PcPs` | Scope | 范围 | editor/format/database/person.xml |  |
| `Ccjs` | Scout | 球探 | editor/format/database/club.xml | club |
| `PPsc` | Scout | 球探 | editor/format/database/person.xml | pers |
| `Pcjs` | Scout | 球探 | editor/format/database/comp.xml | comp |
| `CSbR` | Scouting Budget | 球探预算 | editor/format/database/club.xml | club |
| `sckn` | Scouting Knowledge | 球探知识 | editor/format/database/national team container.xml |  |
| `scks` | Scouting Knowledge Shared | 球探知识共用 | editor/format/database/club.xml |  |
| `CScP` | Scouting Package | 球探方案 | editor/format/database/club.xml | club |
| `Csci` | Scouting Team | 球探球队 | editor/format/database/club.xml | club |
| `CAAd` | Season Date | 赛季日期 | editor/format/database/club.xml | club, comp |
| `CMCd` | Season Date | 赛季日期 | editor/format/database/club.xml | club, comp |
| `HCAd` | Season Date | 赛季日期 | editor/format/database/comp.xml | comp |
| `LCAd` | Season Date | 赛季日期 | editor/format/database/comp.xml | comp |
| `Cscm` | Season Ticket Cup Matches | 赛季球票杯赛比赛 | editor/format/database/club.xml | club |
| `PABF` | Seasonal Landmark Assist Bonus | 赛季性里程碑助攻奖金 | editor/format/database/person.xml | pers |
| `PYgB` | Seasonal Landmark Assist Bonus | 赛季性里程碑助攻奖金 | editor/format/database/contract.xml | pers |
| `peba` | Seasonal Landmark Assist Bonus | 赛季性里程碑助攻奖金 | editor/format/database/person.xml | pers |
| `PABA` | Seasonal Landmark Assist Bonus - Number Of Assists | 赛季性里程碑助攻奖金-号码的助攻 | editor/format/database/person.xml | pers |
| `PXBF` | Seasonal Landmark Combined Goal and Assist Bonus | 赛季性里程碑综合进球与助攻奖金 | editor/format/database/person.xml | pers |
| `PZgB` | Seasonal Landmark Combined Goal and Assist Bonus | 赛季性里程碑综合进球与助攻奖金 | editor/format/database/contract.xml | pers |
| `pebx` | Seasonal Landmark Combined Goal and Assist Bonus | 赛季性里程碑综合进球与助攻奖金 | editor/format/database/person.xml | pers |
| `PXBG` | Seasonal Landmark Combined Goal and Assist Bonus - Number Of Combined Goals and Assists | 赛季性里程碑综合进球与助攻奖金-号码的综合进球与助攻 | editor/format/database/person.xml | pers |
| `PWgB` | Seasonal Landmark Goal Bonus | 赛季性里程碑进球奖金 | editor/format/database/contract.xml | pers |
| `Pfag` | Seasonal Landmark Goal Bonus | 赛季性里程碑进球奖金 | editor/format/database/person.xml | pers |
| `pebg` | Seasonal Landmark Goal Bonus | 赛季性里程碑进球奖金 | editor/format/database/person.xml | pers |
| `Pfgg` | Seasonal Landmark Goal Bonus - Number Of Goals | 赛季性里程碑进球奖金-号码的进球 | editor/format/database/person.xml | pers |
| `Sscl` | Seat Colour | 座位颜色 | editor/format/database/club.xml | club, stad |
| `seat` | Seated | 座席 | editor/format/database/stadium.xml |  |
| `NAsn` | Second Name | 姓 | editor/format/database/national team container.xml | natc |
| `NGsn` | Second Name | 姓 | editor/format/database/national team container.xml | natc |
| `NpSn` | Second Name | 姓 | editor/format/database/nation.xml |  |
| `Psna` | Second Name | 姓 | editor/format/database/person.xml | pers |
| `P2ni` | Second Nations | 第二国家 | editor/format/database/person.xml | pers |
| `PNRs` | Second Nations | 第二国家 | editor/format/database/person.xml | pers |
| `AH2p` | Second Placed | 第二名次 | editor/format/database/award.xml |  |
| `AH2n` | Second Placed Name | 第二名次名称 | editor/format/database/award.xml |  |
| `AH2c` | Second Placed Nation | 第二名次国家 | editor/format/database/award.xml |  |
| `C2pf` | Second Preferred Formation | 第二偏好阵型 | editor/format/database/club.xml | club |
| `Npsf` | Second Preferred Formation | 第二偏好阵型 | editor/format/database/non player.xml | pers |
| `Nspf` | Second Preferred Formation | 第二偏好阵型 | editor/format/database/national team container.xml | natc |
| `oopS` | Second Preferred Formation (Out of Possession) | 第二偏好阵型(出的控球) | editor/format/database/non player.xml | pers |
| `C2od` | Secondary Division | 次级联赛级别 | editor/format/database/club b team.xml | club |
| `C3od` | Secondary Division | 次级联赛级别 | editor/format/database/club c team.xml | club |
| `C4od` | Secondary Division | 次级联赛级别 | editor/format/database/club d team.xml | club |
| `Codi` | Secondary Division | 次级联赛级别 | editor/format/database/club.xml | club |
| `PSJO` | Secondary Job | 次级职位 | editor/format/database/person.xml | pers |
| `CFGs` | Seconds | 秒 | editor/format/database/club.xml | club, comp, natc |
| `NT16` | Select a substitute Goalkeeper | 选择一替补门将 | editor/format/database/non player.xml | pers |
| `Csoc` | Sell On Clauses | 出售…上条款 | editor/format/database/club.xml | club |
| `PFSF` | Sell On Fee Percentage | 二次转会分成比例 | editor/format/database/person.xml | pers |
| `PSOF` | Sell On Fee Percentage | 二次转会分成比例 | editor/format/database/contract.xml |  |
| `Psof` | Sell On Fee Percentage | 二次转会分成比例 | editor/format/database/person.xml | pers |
| `PSPP` | Sell On Fee Profit Percentage | 二次转会利润分成比例 | editor/format/database/contract.xml |  |
| `Psfp` | Sell On Fee Profit Percentage | 二次转会利润分成比例 | editor/format/database/person.xml | pers |
| `PSPC` | Sell On Fee Profit Percentage - Original Transfer Fee | 出售…上费用利润百分比-原始转会费用 | editor/format/database/contract.xml |  |
| `Psfc` | Sell On Fee Profit Percentage - Original Transfer Fee | 出售…上费用利润百分比-原始转会费用 | editor/format/database/person.xml | pers |
| `CHFs` | Selling Club | 出售俱乐部 | editor/format/database/club.xml | club |
| `NHPs` | Selling Club | 出售俱乐部 | editor/format/database/national team container.xml | natc |
| `NHRs` | Selling Club | 出售俱乐部 | editor/format/database/national team container.xml | natc |
| `NMEs` | Selling Club | 出售俱乐部 | editor/format/database/national team container.xml | natc |
| `pfpr` | Sends first team players to aid affiliate club with promotion | 派出第一球队球员至援助关联俱乐部带升级 | editor/format/database/club.xml |  |
| `yout` | Sends youth players to gain experience | 派出青年球员至获得经验 | editor/format/database/club.xml |  |
| `Ccpc` | Set Piece Coach | 设置定位球教练 | editor/format/database/club.xml | club |
| `PPpc` | Set Piece Coach | 设置定位球教练 | editor/format/database/person.xml | pers |
| `Pcsc` | Set Piece Coach | 设置定位球教练 | editor/format/database/comp.xml | comp |
| `1sbc` | Shirt Background Colour 1 | 球衣背景颜色1 | editor/format/database/club.xml | club |
| `2sbc` | Shirt Background Colour 2 | 球衣背景颜色2 | editor/format/database/club.xml | club |
| `3sbc` | Shirt Background Colour 3 | 球衣背景颜色3 | editor/format/database/club.xml | club |
| `1scl` | Shirt Foreground Colour 1 | 球衣前景颜色1 | editor/format/database/club.xml | club |
| `2scl` | Shirt Foreground Colour 2 | 球衣前景颜色2 | editor/format/database/club.xml | club |
| `3scl` | Shirt Foreground Colour 3 | 球衣前景颜色3 | editor/format/database/club.xml | club |
| `PShN` | Shirt Name | 球衣名称 | editor/format/database/person.xml | pers |
| `PMsl` | Shoots From Distance | 射门来自距离 | editor/format/database/player.xml | pers |
| `PMsp` | Shoots With Power | 射门带权力 | editor/format/database/player.xml | pers |
| `C2sn` | Short Name | 简称 | editor/format/database/club b team.xml | club |
| `C3sn` | Short Name | 简称 | editor/format/database/club c team.xml | club |
| `C4sn` | Short Name | 简称 | editor/format/database/club d team.xml | club |
| `Csnm` | Short Name | 简称 | editor/format/database/club.xml | club |
| `Dsnm` | Short Name | 简称 | editor/format/database/derby.xml | drbr |
| `Nsnm` | Short Name | 简称 | editor/format/database/nation.xml | nati |
| `SNsn` | Short Name | 简称 | editor/format/database/stage name.xml | stgn |
| `Tsna` | Short Name | 简称 | editor/format/database/team.xml | team |
| `csnm` | Short Name | 简称 | editor/format/database/comp.xml | comp |
| `EDal` | Show All Dates | 显示全部日期 | editor/format/database/national team container.xml | natc |
| `EDcc` | Show Club Continental Dates | 显示俱乐部洲际日期 | editor/format/database/national team container.xml | natc |
| `EDdo` | Show Domestic Dates | 显示国内日期 | editor/format/database/national team container.xml | natc |
| `EDin` | Show International Dates | 显示国际日期 | editor/format/database/national team container.xml | natc |
| `EDif` | Show International Finals Dates | 显示国际决赛日期 | editor/format/database/national team container.xml | natc |
| `EDsr` | Show Stadiums | 显示球场 | editor/format/database/national team container.xml | comp, natc |
| `indx` | Side | 边 | editor/format/database/stadium.xml |  |
| `NpCw` | Side of Game Currently Working In | 当前工作区域 | editor/format/database/non player.xml | pers |
| `NpGw` | Side of Game Willing to Work | 愿意工作的区域 | editor/format/database/non player.xml | pers |
| `NT99` | Sign versatile players | 签约多面手球员 | editor/format/database/non player.xml | pers |
| `rsnr` | Significant Squad Number Reason | 重要阵容号码原因 | editor/format/database/club.xml |  |
| `Cren` | Significant Squad Numbers | 重要阵容数量 | editor/format/database/club.xml | club |
| `NT03` | Signs A Lot Of Youth Players | 签约一大量的青年球员 | editor/format/database/non player.xml | pers |
| `NT01` | Signs Domestic Based Players | 签约国内基于球员 | editor/format/database/non player.xml | pers |
| `NT24` | Signs Lower League Players | 签约下限联赛球员 | editor/format/database/non player.xml | pers |
| `NT66` | Signs Players For Second Team | 签约球员用于第二球队 | editor/format/database/non player.xml | pers |
| `NT93` | Signs U22 Players For The First Team | 签约占位符（%number）22球员用于（冠词）第一球队 | editor/format/database/non player.xml | pers |
| `NT04` | Signs U24 Players For The First Team | 签约占位符（%number）24球员用于（冠词）第一球队 | editor/format/database/non player.xml | pers |
| `C2sx` | Six Letter Name | 六字母简称 | editor/format/database/club b team.xml | club |
| `C3sx` | Six Letter Name | 六字母简称 | editor/format/database/club c team.xml | club |
| `C4sx` | Six Letter Name | 六字母简称 | editor/format/database/club d team.xml | club |
| `Csxn` | Six Letter Name | 六字母简称 | editor/format/database/club.xml | club |
| `Asoa` | Size Of Agency | 大小的经纪公司 | editor/format/database/agent.xml | pers |
| `Pskt` | Skin Tone | 肤色语气 | editor/format/database/person.xml | pers |
| `Pske` | Skin Tone Example | 肤色语气示例 | editor/format/database/person.xml | pers |
| `csou` | South Boundary (Regional Division) | 南边界(地区性级别) | editor/format/database/comp.xml | comp |
| `CssP` | Special Season Ticket Price | 特殊赛季球票价格 | editor/format/database/club.xml | club |
| `CssE` | Special Season Tickets End Date | 特殊赛季球票结束日期 | editor/format/database/club.xml | club |
| `CssT` | Special Season Tickets Sold | 特殊赛季球票已出售 | editor/format/database/club.xml | club |
| `CssS` | Special Season Tickets Start Datee | 特殊赛季球票开始日期（原拼写错误） | editor/format/database/club.xml | club |
| `NT02` | Spends A Lot On Youth Signings | 花费一大量…上青年引援 | editor/format/database/non player.xml | pers |
| `NSps` | Sponsorship | 赞助 | editor/format/database/national team container.xml | natc |
| `NDim` | Sports Science | 体育科学 | editor/format/database/non player.xml | pers |
| `Ccss` | Sports Scientist | 体育科学家 | editor/format/database/club.xml | club |
| `PPss` | Sports Scientist | 体育科学家 | editor/format/database/person.xml | pers |
| `Pcss` | Sports Scientist | 体育科学家 | editor/format/database/comp.xml | comp |
| `Pspo` | Sportsmanship | 体育精神 | editor/format/database/person.xml | pers |
| `Psnu` | Squad Number | 球衣号码 | editor/format/database/person.xml | pers |
| `rsnn` | Squad Number | 球衣号码 | editor/format/database/club.xml |  |
| `Ccsr` | Squad Player | 阵容球员 | editor/format/database/club.xml | club |
| `Pcsr` | Squad Player | 阵容球员 | editor/format/database/comp.xml | comp |
| `NDsr` | Squad Rotation | 阵容轮换 | editor/format/database/non player.xml | pers |
| `PFms` | Squad Status | 阵容定位 | editor/format/database/contract.xml |  |
| `C2si` | Stadium | 球场 | editor/format/database/club b team.xml | club |
| `C3si` | Stadium | 球场 | editor/format/database/club c team.xml | club |
| `C4si` | Stadium | 球场 | editor/format/database/club d team.xml | club |
| `Csti` | Stadium | 球场 | editor/format/database/club.xml | club |
| `Tsti` | Stadium | 球场 | editor/format/database/club.xml | team |
| `stadium_rules` | Stadium | 球场 | editor/format/database/national team container.xml |  |
| `Cstc` | Stadium Change | 球场变更 | editor/format/database/club.xml | club |
| `Ssds` | Stadium Sides | 球场边 | editor/format/database/stadium.xml | stad |
| `stls` | Stadiums | 球场 | editor/format/database ui/db record lists.xml |  |
| `cbms` | Stage Name | 阶段名称 | editor/format/database/contract.xml |  |
| `snls` | Stage Names | 阶段名称 | editor/format/database ui/db record lists.xml |  |
| `cate` | Stage Type | 阶段类型 | editor/format/database/club.xml |  |
| `PDsm` | Stamina | 耐力 | editor/format/database/player.xml | pers |
| `Psta` | Stamina | 耐力 | editor/format/database/player.xml | pers |
| `Ccsp` | Star Player | 明星球员 | editor/format/database/club.xml | club |
| `Pcsp` | Star Player | 明星球员 | editor/format/database/comp.xml |  |
| `CHGs` | Start Date | 开始日期 | editor/format/database/comp.xml | comp |
| `CLRs` | Start Date | 开始日期 | editor/format/database/club.xml | club, comp |
| `CWCs` | Start Date | 开始日期 | editor/format/database/club.xml | club, comp |
| `CWLs` | Start Date | 开始日期 | editor/format/database/club.xml | club, comp |
| `CWRs` | Start Date | 开始日期 | editor/format/database/club.xml | club, comp |
| `CWSs` | Start Date | 开始日期 | editor/format/database/club.xml | club, comp |
| `CWWs` | Start Date | 开始日期 | editor/format/database/club.xml | club, comp |
| `EDsd` | Start Date | 开始日期 | editor/format/database/national team container.xml | natc |
| `Elsd` | Start Date | 开始日期 | editor/format/database/person.xml | pers |
| `NGsd` | Start Date | 开始日期 | editor/format/database/nation.xml |  |
| `Pbsd` | Start Date | 开始日期 | editor/format/database/player.xml |  |
| `bbsd` | Start Date | 开始日期 | editor/format/database/club.xml |  |
| `strt` | Start Date | 开始日期 | editor/format/database/club.xml |  |
| `dLsY` | Start Year | 起始年份 | editor/format/database/comp.xml |  |
| `CsGA` | Starting General Allocation Money (MLS clubs only) | 初始一般分配金钱(美国大联盟俱乐部仅) | editor/format/database/club.xml | club |
| `Csme` | Starting Media Expectations | 初始媒体期望 | editor/format/database/club.xml | club |
| `CsTA` | Starting Target Allocation Money (MLS clubs only) | 初始目标分配金钱(美国大联盟俱乐部仅) | editor/format/database/club.xml | club |
| `PMsb` | Stays Back At All Times | 保持后撤在全部次 | editor/format/database/player.xml | pers |
| `Csot` | Stop Outside Takeovers | 停止外部收购 | editor/format/database/club.xml | club |
| `PMst` | Stops Play | 停止比赛 | editor/format/database/player.xml | pers |
| `PDst` | Strength | 强壮 | editor/format/database/player.xml | pers |
| `Pstr` | Strength | 强壮 | editor/format/database/player.xml | pers |
| `Pace` | Striker | 前锋 | editor/format/database/player.xml | pers |
| `Jsow` | Style Of Writing | 风格的书写 | editor/format/database/journalist.xml | pers |
| `cbss` | Sub-Stage Name | 子阶段名称 | editor/format/database/contract.xml |  |
| `SUCC` | Success | 成功 | editor/format/format.xml |  |
| `Cspb` | Supporter Bans | 支持者禁赛 | editor/format/database/club.xml | club |
| `CAmb` | Supporter Objectives | 支持者目标 | editor/format/database/club.xml | club |
| `PDtk` | Tackling | 抢断 | editor/format/database/player.xml | pers |
| `Ptac` | Tackling | 抢断 | editor/format/database/player.xml | pers |
| `NDtk` | Tactical Knowledge | 战术知识 | editor/format/database/non player.xml | pers |
| `EDpr` | Tactical Roles | 战术角色 | editor/format/database/non player.xml | pers |
| `NT59` | Target high-profile signings | 目标高知名度引援 | editor/format/database/non player.xml | pers |
| `Ntxr` | Tax Rules | 税规则 | editor/format/database/nation.xml | nati |
| `CAAc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CFGc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CLRc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CMCc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CWCc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CWLc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CWRc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CWSc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `CWWc` | Team | 球队 | editor/format/database/comp.xml | comp |
| `Ttea` | Team | 球队 | editor/format/database/comp.xml |  |
| `Dtm1` | Team 1 | 球队1 | editor/format/database/derby.xml | drbr |
| `D1td` | Team 1 Total Games Drawn | 球队1总计比赛平局 | editor/format/database/derby.xml | drbr |
| `D1tl` | Team 1 Total Games Lost | 球队1总计比赛负 | editor/format/database/derby.xml | drbr |
| `D1tw` | Team 1 Total Games Won | 球队1总计比赛胜 | editor/format/database/derby.xml | drbr |
| `Dtm2` | Team 2 | 球队2 | editor/format/database/derby.xml | drbr |
| `Tchl` | Team Cup History | 球队杯赛历史 | editor/format/database/club.xml | club, natc |
| `CBDf` | Team Goals | 球队进球 | editor/format/database/club.xml | club, natc |
| `CBWf` | Team Goals | 球队进球 | editor/format/database/club.xml | club, comp, natc |
| `CHLf` | Team Goals | 球队进球 | editor/format/database/club.xml | club |
| `CHSf` | Team Goals | 球队进球 | editor/format/database/club.xml | club, comp, natc |
| `Clhs` | Team League History | 球队联赛历史 | editor/format/database/club.xml | club |
| `PFTY` | Team Of The Year Bonus (Division) | 球队的（冠词）年奖金(级别) | editor/format/database/contract.xml | pers |
| `C2ty` | Team Type | 球队类型 | editor/format/database/club b team.xml | club |
| `C3ty` | Team Type | 球队类型 | editor/format/database/club c team.xml | club |
| `C4ty` | Team Type | 球队类型 | editor/format/database/club d team.xml | club |
| `PUnT` | Team Type | 球队类型 | editor/format/database/club.xml |  |
| `Pbst` | Team Type | 球队类型 | editor/format/database/player.xml |  |
| `PDtm` | Team Work | 球队工作 | editor/format/database/player.xml | pers |
| `CTMS` | Teams | 球队 | editor/format/database/comp.xml | comp |
| `ctms` | Teams | 球队 | editor/format/database/comp.xml | comp |
| `nytc` | Teams (Next Year) | 球队(下一个年) | editor/format/database/comp.xml | comp |
| `OTMS` | Teams (Secondary Division) | 球队(次级级别) | editor/format/database/comp.xml | comp |
| `otms` | Teams (Secondary Division) | 球队(次级级别) | editor/format/database/comp.xml | comp |
| `cmtc` | Teams (This Year) | 球队(此年) | editor/format/database/comp.xml | comp |
| `CNTM` | Teams For Next Season | 球队用于下一个赛季 | editor/format/database/comp.xml | comp |
| `cntm` | Teams For Next Season | 球队用于下一个赛季 | editor/format/database/comp.xml | comp |
| `NSOD` | Teams For Next Season (Secondary Division) | 球队用于下一个赛季(次级级别) | editor/format/database/comp.xml | comp |
| `nsod` | Teams For Next Season (Secondary Division) | 球队用于下一个赛季(次级级别) | editor/format/database/comp.xml | comp |
| `rgts` | Teams In Region | 球队在…中地区 | editor/format/database/comp.xml | comp |
| `Ptwr` | Teamwork | 团队合作 | editor/format/database/player.xml | pers |
| `Ccjt` | Technical Director | 技术总监 | editor/format/database/club.xml | club |
| `PPtd` | Technical Director | 技术总监 | editor/format/database/person.xml | pers |
| `Pctd` | Technical Director | 技术总监 | editor/format/database/comp.xml | comp |
| `PDtc` | Technique | 技术 | editor/format/database/player.xml | pers |
| `Ptec` | Technique | 技术 | editor/format/database/player.xml | pers |
| `Cste` | Temperament | 气质 | editor/format/database/club.xml | club |
| `Ptem` | Temperament | 气质 | editor/format/database/person.xml | pers |
| `NDto` | Tempo | 节奏 | editor/format/database/non player.xml | pers |
| `tclo` | Temporarily Closed | 临时关闭 | editor/format/database/stadium.xml |  |
| `Cfty` | Ten Year Total | 十年总计 | editor/format/database/club.xml | club |
| `PDtp` | Tendency To Punch | 击球倾向 | editor/format/database/player.xml | pers |
| `NT38` | Tendency to rely on Set Pieces | 倾向至依赖…上设置定位球 | editor/format/database/non player.xml | pers |
| `NT25` | Tendency to use Loan Market | 倾向至使用租借市场 | editor/format/database/non player.xml | pers |
| `AH3p` | Third Placed | 第三名次 | editor/format/database/award.xml |  |
| `AH3n` | Third Placed Name | 第三名次名称 | editor/format/database/award.xml |  |
| `AH3c` | Third Placed Nation | 第三名次国家 | editor/format/database/award.xml |  |
| `C3ln` | Three Letter Name | 三字母名称 | editor/format/database/continent.xml | cont |
| `Cl3n` | Three Letter Name | 三字母名称 | editor/format/database/club.xml | club |
| `N3ln` | Three Letter Name | 三字母名称 | editor/format/database/nation.xml | nati |
| `PDth` | Throwing | 掷球 | editor/format/database/player.xml | pers |
| `Pthr` | Throwing | 掷球 | editor/format/database/player.xml | pers |
| `time` | Time | 时间 | editor/format/database/national team container.xml |  |
| `fram` | Time Frame (Years) | 时间帧(年数) | editor/format/database/nation.xml |  |
| `Otkp` | Time Keeping | 时间守门 | editor/format/database/official.xml | pers |
| `2tbc` | Title Background Colour 2 | 头衔背景颜色2 | editor/format/database/club.xml | club |
| `3tbc` | Title Background Colour 3 | 头衔背景颜色3 | editor/format/database/club.xml | club |
| `2tcl` | Title Foreground Colour 2 | 头衔前景颜色2 | editor/format/database/club.xml | club |
| `3tcl` | Title Foreground Colour 3 | 头衔前景颜色3 | editor/format/database/club.xml | club |
| `PPto` | To | 至 | editor/format/database/person.xml |  |
| `acro` | Took Place Across Years | 采用名次跨年数 | editor/format/database/comp.xml |  |
| `sing` | Took Place In Single Year | 采用名次在…中单年 | editor/format/database/comp.xml |  |
| `Ptpi` | Top Division Promotion Wage Rise | 顶级级别升级工资上调 | editor/format/database/person.xml | pers |
| `Ptrd` | Top Division Relegation Wage Drop | 顶级级别降级工资下调 | editor/format/database/person.xml | pers |
| `PFTG` | Top Goalscorer Bonus (Division) | 顶级射手奖金(级别) | editor/format/database/contract.xml | pers |
| `Apim` | Touting Clients | 兜售客户 | editor/format/database/agent.xml | pers |
| `CpTI` | Trades | 交易 | editor/format/database/club.xml | club |
| `Phgc` | Trained at club | 受训在俱乐部 | editor/format/database/player.xml | pers |
| `Phgn` | Trained in nation | 受训在…中国家 | editor/format/database/player.xml | pers |
| `Ctlv` | Training | 训练 | editor/format/database/club.xml | club |
| `Ctsi` | Training Ground | 训练球场 | editor/format/database/club.xml | club |
| `Ctfc` | Transfer Budget | 转会预算 | editor/format/database/club.xml | club |
| `CteA` | Transfer Embargo Age Restriction | 转会转会禁令年龄限制 | editor/format/database/club.xml | club |
| `Cead` | Transfer Embargo Appeal Date (Must Be Before Start) | 转会转会禁令申诉日期(必须为之前开始) | editor/format/database/club.xml | club |
| `Ceed` | Transfer Embargo End Date | 转会转会禁令结束日期 | editor/format/database/club.xml | club |
| `Cesd` | Transfer Embargo Start Date | 转会转会禁令开始日期 | editor/format/database/club.xml | club |
| `Cpfa` | Transfer Embargo Type | 转会转会禁令类型 | editor/format/database/club.xml | club |
| `PbvE` | Transfer Value | 转会数值 | editor/format/database/player.xml | pers |
| `NTRv` | Transfer Values | 转会数值 | editor/format/database/national team container.xml | natc |
| `NEUI` | Treated As Non-EU In Italy | 对待作为非欧盟在…中意大利 | editor/format/database/player.xml | pers |
| `PPtf` | Tribunal Fee | 仲裁费 | editor/format/database/person.xml |  |
| `trib` | Tribunal Fee | 仲裁费 | editor/format/database/person.xml |  |
| `PMft` | Tries First Time Shots | 尝试第一时间射门 | editor/format/database/player.xml | pers |
| `PMkb` | Tries Killer Balls Often | 尝试杀手球经常 | editor/format/database/player.xml | pers |
| `PMlr` | Tries Long Range Free Kicks | 尝试长范围自由踢球 | editor/format/database/player.xml | pers |
| `PMrp` | Tries Long Range Passes | 尝试长范围传球 | editor/format/database/player.xml | pers |
| `PMpw` | Tries To Play Way Out Of Trouble | 尝试至比赛方式出的麻烦 | editor/format/database/player.xml | pers |
| `PMtt` | Tries Tricks | 尝试花活 | editor/format/database/player.xml | pers |
| `AWtc` | Trim Colour | 镶边颜色 | editor/format/database/award.xml | awar |
| `CTtc` | Trim Colour | 镶边颜色 | editor/format/database/continent.xml | cont |
| `ctcl` | Trim Colour | 镶边颜色 | editor/format/database/comp.xml | comp |
| `hgty` | Type | 类型 | editor/format/database/player.xml |  |
| `ktpr` | Type | 类型 | editor/format/database/team kit.xml |  |
| `plac` | Type | 类型 | editor/format/database/person.xml |  |
| `txty` | Type | 类型 | editor/format/database/nation.xml |  |
| `Mtyp` | Types | 类型 | editor/format/database/media source.xml | mdso |
| `Puia` | U21 International Apps | 占位符（%number）21国际出场次数 | editor/format/database/person.xml | pers |
| `Puig` | U21 International Goals | 占位符（%number）21国际进球 | editor/format/database/person.xml | pers |
| `C2un` | Unique ID | 唯一标识 | editor/format/database/club b team.xml | club |
| `C3un` | Unique ID | 唯一标识 | editor/format/database/club c team.xml | club |
| `C4un` | Unique ID | 唯一标识 | editor/format/database/club d team.xml | club |
| `db_unique_id` | Unique ID | 唯一标识 | editor/format/format.xml |  |
| `duni` | Unique ID | 唯一标识 | editor/format/database/agreement.xml | agrm, awar, city, club, comp, cont, curr, drbr, dscr, inju, lang, lcrg, mdso, natc, nati, pers, regi, stad, stgn, team, weat |
| `Pusb` | Unused Substitute Fee | 未使用替补费用 | editor/format/database/person.xml | pers |
| `uppa` | Upper Amount | 上限金额 | editor/format/database/nation.xml |  |
| `NT98` | Use buyback clauses | 使用回购条款 | editor/format/database/non player.xml | pers |
| `NT97` | Use inside footed wingers | 使用内部惯用脚边锋 | editor/format/database/non player.xml | pers |
| `ualf` | Uses All Parent Club Facilities | 使用全部母队俱乐部设施 | editor/format/database/club.xml |  |
| `NT05` | Uses Budget On One Player | 使用预算…上一球员 | editor/format/database/non player.xml | pers |
| `HKEt` | Uses Goal-line Technology | 使用门线技术 | editor/format/database/comp.xml | comp |
| `HKEd` | Uses Goal-line Technology - From Date | 使用门线技术-来自日期 | editor/format/database/comp.xml | comp |
| `HKEm` | Uses Goal-line Technology - From Stage Onwards (Main Stage Name) | 使用门线技术-来自阶段起(主要阶段名称) | editor/format/database/comp.xml | comp |
| `HKEs` | Uses Goal-line Technology - From Stage Onwards (Sub Stage Name) | 使用门线技术-来自阶段起(替补阶段名称) | editor/format/database/comp.xml | comp |
| `HKEv` | Uses Goal-line Technology - TV Matches Only | 使用门线技术-电视比赛仅 | editor/format/database/comp.xml | comp |
| `PMul` | Uses Long Throw To Start Counter Attacks | 使用长掷球至开始反击进攻 | editor/format/database/player.xml | pers |
| `NT65` | Uses Non First Team Keeper for Continental Cup Games | 使用非第一球队门将用于洲际杯赛比赛 | editor/format/database/non player.xml | pers |
| `NT63` | Uses Non First Team Keeper for Domestic Cup Games | 使用非第一球队门将用于国内杯赛比赛 | editor/format/database/non player.xml | pers |
| `PMoo` | Uses Outside Of Foot | 使用外部的脚 | editor/format/database/player.xml | pers |
| `UsSK` | Uses Same Kit | 使用相同球衣 | editor/format/database/club.xml |  |
| `cusn` | Uses Squad Numbers (Used for inactive competitions only) | 使用阵容数量(已使用用于非活动赛事仅) | editor/format/database/comp.xml | comp |
| `ustf` | Uses Sub Team Training Facilities | 使用替补球队训练设施 | editor/format/database/club.xml |  |
| `culn` | Uses Team Long Names | 使用球队长名称 | editor/format/database/comp.xml | comp |
| `VARd` | VAR - From Date | VAR（视频助理裁判）-来自日期 | editor/format/database/comp.xml | comp |
| `VARm` | VAR - From Stage Onwards (Main Stage Name) | VAR（视频助理裁判）-来自阶段起(主要阶段名称) | editor/format/database/comp.xml | comp |
| `VARv` | VAR - TV Matches Only | VAR（视频助理裁判）-电视比赛仅 | editor/format/database/comp.xml | comp |
| `Cvfl` | Validated Current Affiliations | 已验证当前关联关系 | editor/format/database/club.xml | club |
| `clfr` | Validated? | 已验证? | editor/format/database/club.xml |  |
| `venu` | Venue | 场地 | editor/format/database/club.xml |  |
| `NDvr` | Versatility | 多面性 | editor/format/database/non player.xml | pers |
| `PDvt` | Versatility | 多面性 | editor/format/database/player.xml | pers |
| `Pver` | Versatility | 多面性 | editor/format/database/player.xml | pers |
| `versus_rules` | Versus Rules | 对阵规则 | editor/format/format.xml |  |
| `Tvcp` | Vice-Captain | 副队长 | editor/format/database/club.xml | club, natc |
| `EDvb` | View By | 查看按 | editor/format/format.xml |  |
| `PDvs` | Vision | 视野 | editor/format/database/player.xml | pers |
| `Pcre` | Vision | 视野 | editor/format/database/player.xml | pers |
| `Ccwv` | Wage | 工资 | editor/format/database/person.xml |  |
| `PLIc` | Wage | 工资 | editor/format/database/contract.xml |  |
| `PWic` | Wage | 工资 | editor/format/database/contract.xml |  |
| `Pcwg` | Wage | 工资 | editor/format/database/person.xml | pers |
| `Pnww` | Wage | 工资 | editor/format/database/person.xml | pers |
| `PLiC` | Wage After Reaching Club League Games | 工资之后达到俱乐部联赛比赛 | editor/format/database/contract.xml | pers |
| `Pwwg` | Wage After Reaching Club League Games | 工资之后达到俱乐部联赛比赛 | editor/format/database/person.xml | pers |
| `pewg` | Wage After Reaching Club League Games | 工资之后达到俱乐部联赛比赛 | editor/format/database/person.xml | pers |
| `Pwwl` | Wage After Reaching Club League Games - Number Of Games | 工资之后达到俱乐部联赛比赛-号码的比赛 | editor/format/database/person.xml | pers |
| `PWiC` | Wage After Reaching International Appearances | 工资之后达到国际出场 | editor/format/database/contract.xml | pers |
| `PinW` | Wage After Reaching International Appearances | 工资之后达到国际出场 | editor/format/database/person.xml | pers |
| `peig` | Wage After Reaching International Appearances | 工资之后达到国际出场 | editor/format/database/person.xml | pers |
| `PinG` | Wage After Reaching International Appearances - Number Of Appearances | 工资之后达到国际出场-号码的出场 | editor/format/database/person.xml | pers |
| `Cwwb` | Wage Budget | 工资预算 | editor/format/database/club.xml | club |
| `Cwcl` | Wage Contributions | 工资贡献 | editor/format/database/club.xml | club |
| `PLwg` | Wages Paid By Loaning Club | 工资已支付按租借俱乐部 | editor/format/database/person.xml | pers |
| `Pwcm` | Waive Club Compensation For Managerial Role | 放弃俱乐部补偿金用于主教练的角色 | editor/format/database/person.xml | pers |
| `Cwea` | Weather | 天气 | editor/format/database/city.xml | city |
| `Lwea` | Weather | 天气 | editor/format/database/local region.xml | lcrg |
| `wels` | Weather | 天气 | editor/format/database ui/db record lists.xml |  |
| `NWGv` | Weekly Wage Values | 每周工资数值 | editor/format/database/national team container.xml | natc |
| `weig` | Weighting | 权重 | editor/format/database/non player.xml |  |
| `cwes` | West Boundary (Regional Division) | 西边界(地区性级别) | editor/format/database/comp.xml | comp |
| `NDwd` | Width | 宽度 | editor/format/database/non player.xml | pers |
| `Prdc` | Will Explore Options At End Of Contract | 将探索选项在结束的合同 | editor/format/database/person.xml | pers |
| `NT19` | Will Fit Players Into Preferred Tactic | 将适合球员进入偏好战术 | editor/format/database/non player.xml | pers |
| `PFWC` | Will Leave At End Of Contract | 将离开在结束的合同 | editor/format/database/person.xml | pers |
| `PFec` | Will Leave At End Of Contract | 将离开在结束的合同 | editor/format/database/contract.xml | pers |
| `Plec` | Will Leave At End Of Contract | 将离开在结束的合同 | editor/format/database/person.xml | pers |
| `NT17` | Will Make Early Tactical Changes | 将使早期战术变更 | editor/format/database/non player.xml | pers |
| `NT21` | Will Use Counter-Attacking | 将使用反击 | editor/format/database/non player.xml | pers |
| `NT15` | Will Use Young Players In Low Priority Cup Matches | 将使用年轻球员在…中低优先级杯赛比赛 | editor/format/database/non player.xml | pers |
| `NT91` | Will counter-press | 将反抢 | editor/format/database/non player.xml | pers |
| `NT89` | Will focus play down flanks | 将侧重比赛下边路 | editor/format/database/non player.xml | pers |
| `NT82` | Will look for overlaps | 将查看用于套边 | editor/format/database/non player.xml | pers |
| `NT81` | Will look for underlaps | 将查看用于内切套上 | editor/format/database/non player.xml | pers |
| `NT85` | Will look to play out of defence | 将查看至比赛出的防守 | editor/format/database/non player.xml | pers |
| `NT90` | Will press intensely | 将逼抢高强度 | editor/format/database/non player.xml | pers |
| `NT78` | Will sit back and defend a lead | 将坐镇后撤与防守一领先 | editor/format/database/non player.xml | pers |
| `NT87` | Will try to prevent crosses | 将尝试至阻止传中 | editor/format/database/non player.xml | pers |
| `NT80` | Will use crosses | 将使用传中 | editor/format/database/non player.xml | pers |
| `NT76` | Will use man-marking | 将使用人盯人 | editor/format/database/non player.xml | pers |
| `NT77` | Will use offside trap | 将使用越位陷阱 | editor/format/database/non player.xml | pers |
| `NT79` | Will use subs | 将使用替补 | editor/format/database/non player.xml | pers |
| `NT84` | Will work the ball into the box | 将工作（冠词）球进入（冠词）禁区 | editor/format/database/non player.xml | pers |
| `PMWu` | Winds Up Opponents | 风上对手 | editor/format/database/player.xml | pers |
| `Pwbl` | Wing-Back Left | 左翼卫 | editor/format/database/player.xml | pers |
| `Pwbr` | Wing-Back Right | 右翼卫 | editor/format/database/player.xml | pers |
| `wbcl` | Winter Ball Colour | 冬季球颜色 | editor/format/database/comp.xml | comp |
| `PDwr` | Work Rate | 工作投入 | editor/format/database/player.xml | pers |
| `Pwkr` | Work Rate | 工作投入 | editor/format/database/player.xml | pers |
| `NDwy` | Working With Youngsters | 青训培养 | editor/format/database/non player.xml | pers |
| `NwrI` | World Reputation | 世界声望 | editor/format/database/non player.xml | pers |
| `Nwrr` | World Reputation | 世界声望 | editor/format/database/non player.xml | pers |
| `PWRI` | World Reputation | 世界声望 | editor/format/database/player.xml | pers |
| `PWRP` | World Reputation | 世界声望 | editor/format/database/player.xml | pers |
| `Cyfn` | Year Founded | 成立年份 | editor/format/database/club.xml | club |
| `yfee` | Yearly Fee | 每年费用 | editor/format/database/club.xml |  |
| `PFwi` | Yearly Wage Rise | 年度涨薪 | editor/format/database/contract.xml | pers |
| `Pywi` | Yearly Wage Rise | 年度涨薪 | editor/format/database/person.xml | pers |
| `Ccsy` | Youngster | 年轻球员 | editor/format/database/club.xml | club |
| `Pcsy` | Youngster | 年轻球员 | editor/format/database/comp.xml | comp |
| `Cytv` | Youth Coaching | 青训教练 | editor/format/database/club.xml | club |
| `Cyfb` | Youth Facilities | 青训设施 | editor/format/database/club.xml | club |
| `Cyim` | Youth Importance | 青年重要性 | editor/format/database/club.xml | club |
| `yutr` | Youth Players Training | 青年球员训练 | editor/format/database/club.xml |  |
| `Crcb` | Youth Recruitment | 青训招募 | editor/format/database/club.xml | club |
| `ytht` | Youth Team | 青年球队 | editor/format/database/person.xml |  |
| `Ccjy` | Youth Team Coach | 青年球队教练 | editor/format/database/club.xml | club |
| `Pcjy` | Youth Team Coach | 青年球队教练 | editor/format/database/comp.xml | comp |

</details>

---

## 12. `TCrp` 专题：为何查不到官方名

`TCrp` 是用户最常遇到“看不懂”的代码，这里给出完整证据链。

### 12.1 结论

**`TCrp` 没有官方英文名，也没有可验证的中文业务名。**
本词典对它只输出机械事实，不命名为“俱乐部声望”或“世界声望”。

### 12.2 为什么

| 检验 | 结果 |
|---|---|
| FM27 官方 XML（106 个文件）是否有 `TCrp` | **无**（`fm27_schema_index.json` 全文 0 次出现） |
| FM27 vs FM24 字段差异表 | **无** |
| 是否 `Crep=Reputation` 的别名 | **否**：`Crep` 不在 `server/3` wire 字段中，`TCrp` 才在 |
| 是否 `Trep=Reputation` 的别名 | **否**：`Trep` 属 `server/24` TEAM，偏移 168 / `0xa8` |
| FM24 同位置证据是否一致 | **不一致**（见 12.4） |

### 12.3 FM27 实测事实（可复现）

- 所在表：`server/3` CLUB（俱乐部），共 **12 条** wire 读取
- `obj_off = 358`，`mem_off = 0x166`，`c_type = _WORD`，`width = 2`
- `match_via = primary`，`getter_cite = 0x1408ed8b0:3020`
- wire 位置：94 / 273 / 519 / 706 / 880 / 1196 / 1367 / 1633 / 1813 / 1988 …
- 与 `Cprs`（`Status`，`0x16a`，`_BYTE`）**紧邻**：`Cprs` 在 93/272/518/705/879，`TCrp` 在 94/273/519/706/880
- `fourcc_all` 同时含 `Wrep`，即该读取点存在多 4CC 候选，不能单凭偏移定名
- 首行样本值 `65535`（可作哨兵/默认值线索，不足以推断业务含义）

### 12.4 FM24 交叉证据冲突（未解决，不掩盖）

| 来源 | 偏移 | 类型 | 备注 |
|---|---|---|---|
| FM24 `.work/t108/out/fourcc_mem_map_v2.json` | `primary_off=0x166` / 358 | `_WORD` width 2 | `TCrp` 与 `Wrep` 同映射，`slot03_set_prop`，引用 `0x140e834a0` |
| FM24 `.work/t12/out/codes_full.json` | `object_off=168` / `0xa8` | size 2 | `movsx esi, word ptr [rax + 0xa8]` |

两者相差 190 字节，属于**未解决冲突**。在冲突澄清前，任何业务命名都是猜测。

### 12.5 可确认的部分

`TCrp` 确实是一个在 `server/3` 俱乐部行中被**稳定读取 12 次**的 2 字节有符号字段，
位于 `Cprs(Status)` 之后 2 字节。若后续有 L4 真机对照，可据此验证其语义；当前 L4=0。

```powershell
py -V:3.12 -B scripts/w3_13_field_dictionary.py lookup TCrp
```

---

## 13. 高频未命名 4CC 清单

共 38 个不同的无名 4CC，共 1,790 条 wire 实例。
这些码**在官方 XML 中没有英文名**（部分根本不在 XML 中），因此本词典**不为其命名**，
只列出可复现的机械事实（所在表、偏移、C 类型、候选码、反编译引用）。

下表为出现频率最高的前 38 个：

| 4CC | 出现 | 所在表 | 行类 | 偏移 | C 类型 | 候选码 | 状态 |
|---|---:|---|---|---|---|---|---|
| `dsha` | 453 | server/0, server/7, server/8 | AWARD, MEDIA_SOURCE | 0x8 | _DWORD | — | no_xml_definition |
| `Ne11` | 264 | server/9, server/10, client/10 | NATIONAL_TEAM_CONTAINER, NATION | 0x1e0, 0x1d8, 0x1e4 | _QWORD | Ne10, Neu9, Neu8 | xml_code_no_name |
| `sbin` | 257 | server/31, server/35, server/36 | STARTING_CONFIDENCE, PLAYER_TYPE | 0x20, 0x22, 0x21 |  | — | no_xml_definition |
| `DELE` | 120 | server/0, server/2, server/8 | AWARD, CITY | 0x85, 0x55, 0x34 | _BYTE, _WORD, _DWORD | AWty, Lfam, cext, culn | no_xml_definition |
| `TCng` | 60 | server/3, server/9, server/24 | CLUB, NATIONAL_TEAM_CONTAINER | 0xb8 | _BYTE | Snam | no_xml_definition |
| `SplR` | 48 | server/21, server/24 | STADIUM, NATIONAL_TEAM | 0x28, 0x29, 0x2a | _DWORD | cash | no_xml_definition |
| `CccN` | 36 | server/3, server/24 | CLUB, NATIONAL_TEAM | 0x16b, 0x168, 0xb0 | _QWORD | TCln, TCsn | no_xml_definition |
| `TCsn` | 36 | server/9, server/24, client/9 | NATIONAL_TEAM_CONTAINER, NATIONAL_TEAM | 0x8, 0xc0 | _QWORD | — | no_xml_definition |
| `Neu1` | 36 | server/10 | NATION | 0x194, 0x190, 0x198 | _QWORD | Neu2, Neu3, Neu4 | xml_code_no_name |
| `Cull` | 24 | server/3, client/3 | CLUB | 0x160 | _DWORD | Csot, CiCa, CnCV | no_xml_definition |
| `Ccre` | 24 | server/25, client/25 | COMP | 0xff | _BYTE | — | no_xml_definition |
| `ccrt` | 24 | server/25, client/25 | COMP | 0x160 | unsigned __int16 | — | xml_code_no_name |
| `PcrE` | 24 | server/29 | STARTING_LOAN | 0x38, 0x3a | _DWORD | — | no_xml_definition |
| `plyr` | 24 | server/29 | STARTING_LOAN | 0x44, 0x68 |  | — | no_xml_definition |
| `FTal` | 24 | server/32 | STARTING_FUTURE_TRANSFER | 0x96, 0x99 |  | FTbl | xml_code_no_name |
| `otht` | 24 | server/45, server/48 | STARTING_RECORD | 0x28 | _QWORD | — | no_xml_definition |
| `stdb` | 24 | server/45, server/48 | STARTING_RECORD | 0x48 | _DWORD | — | no_xml_definition |
| `fsgt` | 24 | server/45, server/48 | STARTING_RECORD | 0x58 | _WORD | ogls | no_xml_definition |
| `etin` | 24 | server/45, server/48 | STARTING_RECORD | 0x5d | _BYTE | cnst | no_xml_definition |
| `Lctd` | 24 | server/47, client/47 | LOCAL_REGION | 0x5c | _WORD | — | xml_code_no_name |
| `TCrp` | 12 | server/3 | CLUB | 0x166 | _WORD | Wrep | no_xml_definition |
| `Iocw` | 12 | server/6 | INJURY | 0x34 | float | — | no_xml_definition |
| `Snft` | 12 | server/21 | STADIUM | 0xb5 | _BYTE | — | no_xml_definition |
| `Clmf` | 12 | server/24 | NATIONAL_TEAM | 0xcc | _DWORD | — | no_xml_definition |
| `Cuf1` | 12 | server/24 | NATIONAL_TEAM | 0xd8 | _QWORD | — | xml_code_no_name |
| `TCln` | 12 | server/24 | NATIONAL_TEAM | 0xc8 | _QWORD | — | no_xml_definition |
| `Tlps` | 12 | server/24 | NATIONAL_TEAM | 0xab | _BYTE | — | no_xml_definition |
| `Tolp` | 12 | server/24 | NATIONAL_TEAM | 0xaa | _BYTE | — | no_xml_definition |
| `Tlpn` | 12 | server/24 | NATIONAL_TEAM | 0xac | _BYTE | — | no_xml_definition |
| `Tlpo` | 12 | server/24 | NATIONAL_TEAM | 0xb2 | _BYTE | — | no_xml_definition |
| `Pfbb` | 12 | server/29 | STARTING_LOAN | 0x64 | _DWORD | — | no_xml_definition |
| `PFwp` | 12 | server/32 | STARTING_FUTURE_TRANSFER | 0x9b | _BYTE | — | no_xml_definition |
| `cnra` | 12 | server/33 | STARTING_CLUB_DEBT | 0x4c | _DWORD | — | no_xml_definition |
| `Ctrl` | 12 | server/33 | STARTING_CLUB_DEBT | 0x54 | _DWORD | — | no_xml_definition |
| `Cpll` | 12 | server/33 | STARTING_CLUB_DEBT | 0x58 | _DWORD | — | no_xml_definition |
| `Csrp` | 12 | server/33 | STARTING_CLUB_DEBT | 0x5f | _BYTE | — | no_xml_definition |
| `Ceta` | 12 | server/60 | STARTING_MLS_TARGETED_ALLOCATION_MONEY | 0x1c | _DWORD | — | no_xml_definition |
| `Cety` | 12 | server/60 | STARTING_MLS_TARGETED_ALLOCATION_MONEY | 0x20 | _WORD | — | no_xml_definition |

### 其中最大的两个：`dsha` 与 `sbin`

- `dsha`：453 条，`server/0` AWARD 等，`mem_off=0x8`，`_DWORD`，引用 `0x1405fdc10:492`。
  名字形似 hash / 校验值（`sha`），但**官方 XML 无此码**，故不命名。
- `sbin`：257 条，`server/31` STARTING_CONFIDENCE，`mem_off=0x20`/`0x22`，引用 `0x1405fdc10:514`。
  `c_type` 为 `—`（ext2 未提取到），本词典不作推断。

若需要为这类码定名，必须先取得官方 XML 定义或 L4 真机对照；当前 L4=0，
因此保持 `no_xml_definition` / `xml_code_no_name` 原状。
