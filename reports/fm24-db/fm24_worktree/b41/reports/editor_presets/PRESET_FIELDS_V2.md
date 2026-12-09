# FM24 comp preset 字段映射增量（V2）

## 结论与口径

- 解码语料：1178 个 fully-consumed 成员；字段 occurrence 565,614（索引与 decoded-tree 计数一致：565,614）。master.json 有 304 张枚举表、3009 个字段码；成员 kind 用根 `ftye`（与 DBC mode 相同）统计：ftye=1: 845, ftye=10: 56, ftye=11: 56, ftye=12: 57, ftye=2: 53, ftye=3: 107, ftye=5: 1, ftye=8: 3。
- 旧索引 headline 的 `43.85%` 是每个成员 `schema_coverage` 的算术平均；按 occurrence 加权，映射前为 `43.31%`（172,578/398,428）。
- 仅计高置信新增规则，覆盖率为 **69.36%**；加上中置信映射为 69.83%。高置信新增 103,774 个，残余 unknown 122,076 个。
- 6 个目标容器达到高置信（验收阈值≥5）。分母沿用旧 `schema_coverage`：`schema-known / (schema-known + schema-unknown)`；原有 inferred/tag occurrence 分开报告，不计入分子/分母。

## 容器扫描（按出现次数降序）

| 容器码 | 容器节点 occurrence |
|---|---:|
| `fxds` | 2165 |
| `dats` | 1133 |
| `hlps` | 514 |
| `MtTv` | 457 |
| `stvd` | 444 |
| `AfxD` | 96 |
| `cftp` | 30 |

| 容器 | 容器 occurrence | 成员数 | 子字段码数 | 语义假设/目标 | 置信度/证据强度 | 主要证据 |
|---|---:|---:|---:|---|---|---|
| `fxds` | 2165 | 887 | 32 | fixture-date definitions or typed fixture-date references / `advanced/fixture dates.xml#fxds.fixture_dates` | high — schema rule-group + enum-domain and calendar-weekday hits | master.json advanced/fixture dates.xml#fxds.fixture_dates：21 个字段定义; The record id fxds is the id of the editor rule group advanced/fixture dates.xml#fxds.fixture_dates. Rows carry calendar date, time, stadium, division bounds, and stage keys; strl hits nstr and the encoded weekday agrees with the concrete calendar date. |
| `dats` | 1133 | 594 | 29 | schedule date rules (list under sche) / `advanced/league schedule.xml#lgsh.dates` | high — schema list-item + enum/date-domain hits + schedule context | master.json advanced/league schedule.xml#lgsh.dates：25 个字段定义; The decoded field is a list under stage schedule records (stgs/sche or stgs/gpdt/sche). Its children align with advanced/league schedule.xml#lgsh.dates; weekday/calendar and special-date domains cross-check the interpretation. |
| `hlps` | 514 | 510 | 60 | competition helper rules / `advanced/comp.xml#acmp.helpers` | high — schema list-item shape + nested fixture-date references | master.json advanced/comp.xml#acmp.helpers：129 个字段定义; advanced/comp.xml#acmp.helpers defines Helpers and the observed finals_comp/date/alternative_dates members. aldt entries contain fixture-date references and replacement-date records, matching helpers.alternative_dates. |
| `MtTv` | 457 | 457 | 9 | television revenue/share allocation / `no direct schema target established` | medium — value-shape/context only; no direct schema target | Rows combine a percentage, cash amount, currency id, TV type, and stage-name reference. This supports a TV-rights allocation interpretation; exact calculation/recipient semantics remain unverified. |
| `stvd` | 444 | 253 | 8 | special television-date rules / `advanced/league schedule.xml#lgsh.special_tv_dates` | high — schema list-item + three enum-domain hits + schedule context | master.json advanced/league schedule.xml#lgsh.special_tv_dates：13 个字段定义; Occurs inside schedule records and contains special-date ids plus TV type/match-type enums, match counts, and times. spld values hit spcd; tvty/tvmt hit tvts/tvmt; field shapes match advanced/league schedule.xml#lgsh.special_tv_dates. |
| `AfxD` | 96 | 96 | 10 | year-conditioned fixture-date-set wrapper (exact acronym expansion provisional) / `wrapper around fixture_dates rows plus start/end/base-year controls; no direct editor container code established` | high — nested schema target + calendar-domain hit + year-control context (label caveat) | Contains fxds rows matching the advanced/fixture dates.xml fixture_dates item schema; concrete weekday/date pairs validate across the corpus. Repeated start/end/base-year controls group those rows into conditional date sets; this establishes the structural role, not the literal acronym expansion. |
| `cftp` | 30 | 23 | 36 | custom round-robin fixture opponent matrix / `preset-only; no direct editor field-code equivalent established` | high — cross-member structural invariant (not an editor schema-field match) | Across 190 rows, each tNNN cell decodes as a signed 8-bit opponent slot; nonzero opponents pair reciprocally with opposite signs. 188/190 rows satisfy the complete round matching invariant (including one bye in odd-sized rows); the other two are partial rows. |

### 子字段语义、值域及 kind 相关性

每个字段行展示基线状态、推断/映射假设、值域/类型和按 `ftye` 分层的 occurrence；完整值频次（含每种 kind）保存在 JSON 的 `value_distribution`。

**`fxds`**（887 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `strl` | 9989 | unknown:9989 | stadium_rules enum (high) — enum nstr 命中 9989/9989 | int8:9989; int[1..40]; top=1×7400, 6×637, 7×368 | 1:9499, 2:236, 3:254 |
| `year` | 9858 | schema:9858 | Year — 已有解码注释 | uint16:9858; int[1998..2002]; top=2000×6799, 2001×2896, 1998×105 | 1:9380, 2:224, 3:254 |
| `dyom` | 9488 | inferred:9488 | day of month — 已有解码注释 | int8:9488; int[1..31]; top=26×429, 19×410, 2×395 | 1:9023, 2:211, 3:254 |
| `mont` | 9488 | schema:9488 | Month — 已有解码注释 | int8:9488; int[1..12]; top=6×1102, 5×1028, 1×949 | 1:9023, 2:211, 3:254 |
| `dyow` | 9119 | inferred:9119 | Day Of Week — 已有解码注释 | int8:9119; int[1..7]; top=7×2373, 4×1783, 1×1624 | 1:8681, 2:195, 3:243 |
| `time` | 6763 | schema:6763 | Time — 已有解码注释 | int8:232, uint16:6531; int[0..2300]; top=1500×918, 1930×868, 2000×761 | 1:6550, 2:109, 3:104 |
| `mnsn` | 6708 | unknown:6708 | main_stage_name (stage-name DB reference) (high) — PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records | int32:13, int8:6118, uint16:577; int[0..2000223074]; top=18×806, 20×766, 17×580 | 1:6521, 2:12, 3:175 |
| `in_2` | 3994 | schema:3994 | Cup 2 Places — 已有解码注释 | int32:2, int8:3982, uint16:10; int[0..130015]; top=0×786, 1×770, 2×579 | 1:3934, 2:12, 3:48 |
| `id_1` | 2855 | unknown:2855 | unknown（保留） — 无直接字段/值域证据 | int32:2696, int8:159; int[0..2003727458]; top=2003398260×548, 1818583399×151, 1399935852×136 | 1:2657, 2:133, 3:65 |
| `id_2` | 2678 | unknown:2678 | unknown（保留） — 无直接字段/值域证据 | int32:2473, int8:205; int[0..2003907440]; top=1701733408×730, 1937006962×666, 1685217655×202 | 1:2496, 2:117, 3:65 |
| `hidl` | 2127 | unknown:2127 | highest_division_level (high) — advanced/fixture dates.xml and alternative-date field bounds | int8:2127; int[0..255]; top=100×1733, 0×219, 1×98 | 1:2125, 3:2 |
| `lwdl` | 1874 | schema:1874 | Division Level — 已有解码注释 | int8:1874; int[0..255]; top=100×1525, 0×152, 1×85 | 1:1872, 3:2 |
| `in_1` | 1584 | schema:1584 | Cup 1 Places — 已有解码注释 | int8:1584; int[0..98]; top=0×538, 1×178, 33×86 | 1:1376, 2:140, 3:68 |
| `sbsn` | 1427 | unknown:1427 | sub_stage_name (stage-name DB reference) (high) — PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records | int8:1409, uint16:18; int[3..136]; top=4×677, 3×673, 20×26 | 1:1335, 3:92 |
| `id` | 1158 | tag:1158 | record type tag — 已有解码注释 | uint32:1158; int[1719166067..1719166067]; top=1719166067×1158 | 1:1055, 2:49, 3:54 |
| `bsyo` | 381 | unknown:381 | unknown（保留） — 无直接字段/值域证据 | int8:381; int[0..255]; top=255×274, 1×71, 0×36 | 1:381 |
| `spdO` | 370 | unknown:370 | unknown（保留） — 无直接字段/值域证据 | int8:370; int[0..255]; top=0×206, 255×55, 254×22 | 1:357, 2:13 |
| `spld` | 370 | unknown:370 | special_date enum (high) — enum spcd 命中 370/370 | int8:370; int[1..36]; top=27×50, 33×48, 29×46 | 1:357, 2:13 |
| `bsyi` | 272 | unknown:272 | base_year_interval (candidate) (medium) — Base-year control adjacent to bsyr and fixture-date list; sentinel/domain details remain unresolved | int8:225, uint16:47; int[0..1000]; top=2×93, 4×87, 1000×47 | 1:253, 2:13, 3:6 |
| `bsyr` | 255 | inferred:255 | base season year for relative date templates — 已有解码注释 | uint16:255; int[2000..2026]; top=2018×33, 2014×29, 2015×28 | 1:238, 2:11, 3:6 |
| `styr` | 222 | inferred:222 | Start Year — 已有解码注释 | uint16:222; int[2020..2026]; top=2026×122, 2023×37, 2020×21 | 1:211, 2:11 |
| `CfOD` | 131 | unknown:131 | calculate_from_other_date record (high) — Field occurs inside fixture-date rows; spelling and record shape match advanced/fixture dates.xml | record:131 | 1:119, 2:12 |
| `enyr` | 118 | schema:118 | End Year — 已有解码注释 | uint16:118; int[2019..2027]; top=2023×31, 2021×30, 2019×22 | 1:115, 2:3 |
| `bupd` | 74 | unknown:74 | unknown（保留） — 无直接字段/值域证据 | boolean:74; top=False×54, True×20 | 1:74 |
| `chcl` | 28 | unknown:28 | unknown（保留） — 无直接字段/值域证据 | boolean:28; top=False×21, True×7 | 1:28 |
| `Cfdf` | 26 | unknown:26 | unknown（保留） — 无直接字段/值域证据 | int8:1, uint16:25; int[32..512]; top=256×24, 512×1, 32×1 | 1:26 |
| `text` | 15 | schema:15 | Description — 已有解码注释 | record:1, string:14; top=Block Premiership teams playing on Sunday×8, Avoid Easter Sunday×3, Used in 2016 and 2017×1 | 1:15 |
| `vlaf` | 13 | unknown:13 | unknown（保留） — 无直接字段/值域证据 | record:13 | 1:13 |
| `vlbf` | 9 | unknown:9 | unknown（保留） — 无直接字段/值域证据 | record:9 | 1:9 |
| `idms` | 6 | unknown:6 | unknown（保留） — 无直接字段/值域证据 | record:6 | 1:6 |
| `NDoW` | 3 | unknown:3 | unknown（保留） — 无直接字段/值域证据 | int8:3; int[3..5]; top=4×1, 3×1, 5×1 | 1:3 |
| `PDoW` | 1 | unknown:1 | unknown（保留） — 无直接字段/值域证据 | string:1; top=thu×1 | 1:1 |

**`dats`**（594 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `in_2` | 2127 | schema:2127 | Cup 2 Places — 已有解码注释 | int8:2127; int[0..37]; top=0×524, 2×438, 4×331 | 1:2111, 2:6, 3:10 |
| `mnsn` | 2079 | unknown:2079 | main_stage_name (stage-name DB reference) (high) — PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records | int8:1936, uint16:143; int[0..236]; top=73×491, 76×355, 77×288 | 1:2069, 2:2, 3:8 |
| `ofsd` | 1002 | unknown:1002 | schedule date offset_dates (high) — lgsh.dates and offset_dates list shape | list:1002 | 1:1002 |
| `in_1` | 807 | schema:807 | Cup 1 Places — 已有解码注释 | int8:807; int[0..50]; top=0×244, 1×121, 33×29 | 1:771, 2:32, 3:4 |
| `year` | 753 | schema:753 | Year — 已有解码注释 | uint16:753; int[2000..2001]; top=2000×417, 2001×336 | 1:649, 2:91, 3:13 |
| `dyom` | 733 | inferred:733 | day of month — 已有解码注释 | int8:733; int[1..31]; top=26×63, 2×48, 28×46 | 1:631, 2:89, 3:13 |
| `mont` | 733 | schema:733 | Month — 已有解码注释 | int8:733; int[1..12]; top=12×150, 1×89, 4×87 | 1:631, 2:89, 3:13 |
| `id_1` | 580 | unknown:580 | unknown（保留） — 无直接字段/值域证据 | int32:455, int8:125; int[0..2003331444]; top=1818583399×60, 1668050803×54, 1869636974×51 | 1:544, 2:31, 3:5 |
| `dyow` | 552 | inferred:552 | Day Of Week — 已有解码注释 | int8:552; int[1..7]; top=7×176, 4×137, 1×90 | 1:469, 2:70, 3:13 |
| `id_2` | 425 | unknown:425 | unknown（保留） — 无直接字段/值域证据 | int32:324, int8:101; int[0..2003133803]; top=1701733408×118, 1937006962×111, 0×21 | 1:399, 2:23, 3:3 |
| `time` | 412 | schema:412 | Time — 已有解码注释 | int8:6, uint16:406; int[0..2045]; top=1500×169, 1945×53, 1300×47 | 1:360, 2:52 |
| `dtfl` | 154 | unknown:154 | date_flags bit field (candidate) (medium) — enum Dflg 位分解：61 全匹配、90 有残余 | uint32:154; int[0..131072]; top=256×46, 8192×38, 8×31 | 1:129, 2:25 |
| `idwi` | 149 | unknown:149 | if_day_of_week_is (high) — Weekday-valued field in date-rule rows; matches lgsh.dates.if_day_of_week_is | int8:149; int[1..7]; top=7×43, 2×26, 4×25 | 1:131, 2:18 |
| `rmic` | 148 | unknown:148 | remove_if_clash boolean (high) — Boolean field in schedule dates; field name abbreviation and lgsh.dates schema | boolean:148; top=False×86, True×62 | 1:146, 2:2 |
| `enyr` | 128 | schema:128 | End Year — 已有解码注释 | uint16:128; int[2020..2023]; top=2020×48, 2022×36, 2023×26 | 1:108, 2:20 |
| `amst` | 87 | unknown:87 | all_matches_at_same_time boolean (high) — Boolean field and exact lgsh.dates field name | boolean:87; top=True×75, False×12 | 1:65, 2:22 |
| `RdPr` | 80 | unknown:80 | unknown（保留） — 无直接字段/值域证据 | int8:80; int[0..3]; top=0×74, 1×2, 2×2 | 1:80 |
| `rmnn` | 80 | unknown:80 | remove_if_not_needed boolean (high) — Boolean field in schedule dates; field name abbreviation and lgsh.dates schema | boolean:80; top=True×79, False×1 | 1:80 |
| `styr` | 76 | inferred:76 | Start Year — 已有解码注释 | uint16:76; int[2020..2023]; top=2023×26, 2021×21, 2022×18 | 1:56, 2:20 |
| `hdty` | 64 | unknown:64 | holiday_day_type enum (high) — enum spcd 命中 64/64 | int8:64; int[1..8]; top=4×30, 5×11, 2×9 | 1:50, 2:14 |
| `fxor` | 58 | unknown:58 | fixture_order (high) — enum fixture_order 命中 58/58 | int8:58; int[0..5]; top=0×10, 1×10, 2×10 | 1:58 |
| `prio` | 29 | schema:29 | Priority — 已有解码注释 | int8:29; int[1..10]; top=10×7, 4×7, 2×5 | 1:25, 2:4 |
| `sfty` | 24 | unknown:24 | special_date enum (high) — enum spcd 命中 24/24 | string:24; top=boxing_day×24 | 1:24 |
| `spdO` | 20 | unknown:20 | unknown（保留） — 无直接字段/值域证据 | int8:20; int[0..255]; top=0×12, 255×7, 253×1 | 1:18, 2:2 |
| `spld` | 20 | unknown:20 | unknown（保留） — 无直接字段/值域证据 | int8:20; int[1..32]; top=8×5, 2×5, 1×2 | 1:18, 2:2 |
| `cchp` | 18 | unknown:18 | cont_cup_high_priority boolean (high) — Acronym expands to the exact lgsh.dates schema field; boolean values | boolean:18; top=True×17, False×1 | 1:18 |
| `strl` | 17 | unknown:17 | stadium_rules enum (high) — Value-domain overlap with schema stadium enums strl/nstr; fixture-date/offset-date/rule context | int8:17; int[6..18]; top=6×12, 18×3, 16×2 | 1:17 |
| `sbsn` | 3 | unknown:3 | sub_stage_name (stage-name DB reference) (high) — PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records | int8:3; int[3..4]; top=4×2, 3×1 | 1:3 |
| `cont` | 1 | schema:1 | Continent — 已有解码注释 | boolean:1; top=True×1 | 1:1 |

**`hlps`**（510 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `type` | 736 | schema:736 | Type — 已有解码注释 | int8:732, string:4; int[1..72]; top=55×341, 41×147, 15×16 | 1:633, 12:20, 2:49, 3:34 |
| `aldt` | 488 | unknown:488 | alternative_dates list (high) — Competition helper schema and fixture-date/new-date child records | list:488 | 1:419, 2:40, 3:29 |
| `in_1` | 345 | schema:345 | Cup 1 Places — 已有解码注释 | int8:339, list:6; int[1..1]; top=1×339 | 1:277, 2:40, 3:28 |
| `enyr` | 316 | schema:316 | End Year — 已有解码注释 | uint16:316; int[2019..2023]; top=2021×131, 2020×104, 2022×78 | 1:248, 2:40, 3:28 |
| `subr` | 249 | unknown:249 | subs_rules enum (high) — enum subs 命中 249/249 | int8:249; int[1..70]; top=58×65, 56×60, 61×39 | 1:191, 2:34, 3:24 |
| `styr` | 210 | inferred:210 | Start Year — 已有解码注释 | uint16:210; int[2017..2023]; top=2021×96, 2020×80, 2022×28 | 1:158, 12:5, 2:29, 3:18 |
| `date` | 153 | inferred:153 | date record (typed) — 已有解码注释 | record:153 | 1:152, 3:1 |
| `fnlc` | 141 | unknown:141 | finals_comp reference (high) — Competition helper schema defines finals_comp; typed record contains comp reference | record:141 | 1:140, 3:1 |
| `indx` | 55 | inferred:55 | index (position within parent list) — 已有解码注释 | int8:55; int[0..9]; top=0×17, 1×14, 2×9 | 1:55 |
| `dtfl` | 18 | unknown:18 | unknown（保留） — enum Dflg 位分解：0 全匹配、18 有残余 | uint32:18; int[1..1]; top=1×18 | 1:18 |
| `btpl` | 15 | unknown:15 | unknown（保留） — 无直接字段/值域证据 | int8:15; int[1..6]; top=6×8, 2×5, 3×1 | 1:15 |
| `ecCp` | 15 | schema:15 | Continental Cup Places — 已有解码注释 | list:15 | 1:15 |
| `topp` | 15 | schema:15 | Starting Index — 已有解码注释 | int8:15; int[1..3]; top=2×13, 3×1, 1×1 | 1:15 |
| `comp` | 14 | inferred:14 | Competition — 已有解码注释 | int32:6, record:8; int[5290551..41042740]; top=5290551×4, 41004312×1, 41042740×1 | 1:14 |
| `fxri` | 12 | unknown:12 | unknown（保留） — 无直接字段/值域证据 | int8:12; int[0..6]; top=0×6, 1×2, 2×2 | 12:12 |
| `pots` | 12 | schema:12 | Pts[(points)] — 已有解码注释 | int8:12; int[1..1]; top=1×12 | 1:12 |
| `sbty` | 12 | unknown:12 | unknown（保留） — 无直接字段/值域证据 | int8:12; int[1..1]; top=1×12 | 1:12 |
| `ind3` | 8 | unknown:8 | unknown（保留） — 无直接字段/值域证据 | int8:8; int[2..3]; top=2×7, 3×1 | 1:8 |
| `ndCD` | 8 | unknown:8 | unknown（保留） — 无直接字段/值域证据 | int8:8; int[10..19]; top=13×4, 10×3, 19×1 | 1:8 |
| `sqrw` | 7 | unknown:7 | unknown（保留） — 无直接字段/值域证据 | int32:7; int[129558..7860000]; top=7860000×2, 129558×2, 7483354×1 | 12:7 |
| `sbsn` | 6 | unknown:6 | sub_stage_name (stage-name DB reference) (high) — PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records | record:6 | 1:6 |
| `nati` | 5 | inferred:5 | Nation — 已有解码注释 | record:5 | 12:5 |
| `nmmt` | 5 | unknown:5 | number_matches (high) — Repeated integer match counts in round, TV-date, special-TV-date, and offset-date records; PRESET_CONVERSION mapping | int8:5; int[1..10]; top=2×2, 1×1, 8×1 | 1:5 |
| `sseg` | 5 | unknown:5 | unknown（保留） — 无直接字段/值域证据 | uint32:2, uint48_id:3; int[4096..4503599627370496]; top=4096×2, 4503599627370496×1, 35184372088832×1 | 12:5 |
| `year` | 5 | schema:5 | Year — 已有解码注释 | uint16:5; int[2030..2030]; top=2030×5 | 12:5 |
| `MLsC` | 4 | schema:4 | MLS Salary Cap per Year — 已有解码注释 | list:4 | 1:3, 12:1 |
| `bsyi` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | int8:4; int[2..2]; top=2×4 | 12:4 |
| `ind1` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | int8:4; int[1..5]; top=1×2, 5×1, 2×1 | 1:2, 12:2 |
| `przm` | 4 | unknown:4 | prize_money record/list (high) — Prize records contain cash/currency or ranking-based amounts; PRESET_CONVERSION mapping | list:2, record:2 | 12:4 |
| `AcQf` | 3 | schema:3 | Continental Cup Qualification Allocation Money — 已有解码注释 | record:3 | 1:3 |
| `AmaO` | 3 | schema:3 | Outside Playoffs Allocation Money — 已有解码注释 | record:3 | 1:3 |
| `D21i` | 3 | schema:3 | Young Designated Player Full Season Salary Cap Impact (Under 21) — 已有解码注释 | record:3 | 1:3 |
| `D24i` | 3 | schema:3 | Young Designated Player Full Season Salary Cap Impact (Under 24) — 已有解码注释 | record:3 | 1:3 |
| `Igcp` | 3 | unknown:3 | unknown（保留） — 无直接字段/值域证据 | list:3 | 1:3 |
| `MgaM` | 3 | schema:3 | MLS General Allocation Money — 已有解码注释 | list:3 | 1:3 |
| `MtaM` | 3 | schema:3 | MLS Targeted Allocation Money — 已有解码注释 | list:3 | 1:3 |
| `NtGB` | 3 | schema:3 | Good Behaviour Rule uses per Season — 已有解码注释 | int8:3; int[3..3]; top=3×3 | 1:3 |
| `PciL` | 3 | schema:3 | MLS Maximum Player Cap Impact — 已有解码注释 | list:3 | 1:3 |
| `RmSL` | 3 | schema:3 | MLS Reserve Minimum Salary — 已有解码注释 | list:3 | 1:3 |
| `SmSL` | 3 | schema:3 | MLS Senior Minimum Salary — 已有解码注释 | list:3 | 1:3 |
| `YDhs` | 3 | schema:3 | Young Designated Player Half Season Salary Cap Impact — 已有解码注释 | record:3 | 1:3 |
| `YDpH` | 3 | unknown:3 | unknown（保留） — 无直接字段/值域证据 | record:3 | 1:3 |
| `hmtm` | 3 | schema:3 | Home Team — 已有解码注释 | boolean:3; top=True×3 | 1:3 |
| `ulru` | 3 | unknown:3 | unknown（保留） — 无直接字段/值域证据 | boolean:3; top=True×3 | 1:3 |
| `Cmp2` | 2 | schema:2 | Other Competition — 已有解码注释 | record:2 | 1:2 |
| `EpPl` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | list:2 | 1:2 |
| `EpTu` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | boolean:2; top=True×2 | 1:2 |
| `EsFl` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | list:2 | 1:2 |
| `Hprm` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | list:2 | 1:2 |
| `fnrg` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | list:2 | 1:2 |
| `g19p` | 2 | schema:2 | Points — 已有解码注释 | list:2 | 2:1, 3:1 |
| `ind4` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | int8:2; int[0..1]; top=0×1, 1×1 | 1:2 |
| `NFol` | 1 | unknown:1 | unknown（保留） — 无直接字段/值域证据 | int8:1; int[1..1]; top=1×1 | 1:1 |
| `NPrv` | 1 | unknown:1 | unknown（保留） — 无直接字段/值域证据 | int8:1; int[1..1]; top=1×1 | 1:1 |
| `NoPl` | 1 | unknown:1 | unknown（保留） — 无直接字段/值域证据 | int8:1; int[4..4]; top=4×1 | 1:1 |
| `bsyo` | 1 | unknown:1 | unknown（保留） — 无直接字段/值域证据 | int8:1; int[0..0]; top=0×1 | 1:1 |
| `cash` | 1 | inferred:1 | prize money amount — 已有解码注释 | record:1 | 1:1 |
| `dtrn` | 1 | inferred:1 | season date-range record — 已有解码注释 | record:1 | 1:1 |
| `plty` | 1 | schema:1 | Played This Year — 已有解码注释 | int8:1; int[1..1]; top=1×1 | 1:1 |
| `sequ` | 1 | unknown:1 | unknown（保留） — 无直接字段/值域证据 | int8:1; int[14..14]; top=14×1 | 3:1 |

**`MtTv`**（457 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `cash` | 133 | inferred:133 | prize money amount — 已有解码注释 | int32:48, int8:22, uint16:63; int[0..150000000]; top=0×22, 30000×16, 15000×10 | 1:132, 3:1 |
| `Per%` | 104 | unknown:104 | percentage share (medium) — field spelling and 0–100 percentage domain | int8:104; int[50..100]; top=50×53, 100×44, 71×6 | 1:104 |
| `curr` | 82 | inferred:82 | currency reference id — 已有解码注释 | int8:5, uint32:77; int[4..54]; top=7×68, 32×4, 4×3 | 1:81, 3:1 |
| `sbsn` | 72 | unknown:72 | sub_stage_name reference (medium) — stage-name id shape inside TV allocation rows | record:72 | 1:72 |
| `indx` | 33 | inferred:33 | index (position within parent list) — 已有解码注释 | int8:33; int[0..3]; top=0×27, 1×4, 2×1 | 1:33 |
| `RplX` | 18 | unknown:18 | unknown（保留） — 无直接字段/值域证据 | int8:18; int[50..50]; top=50×18 | 1:18 |
| `tvty` | 10 | schema:10 | TV — enum tvts 命中 10/10 | int8:10; int[2..3]; top=2×6, 3×4 | 1:10 |
| `MnRp` | 3 | unknown:3 | unknown（保留） — 无直接字段/值域证据 | uint16:3; int[10000..15000]; top=15000×1, 12000×1, 10000×1 | 1:3 |
| `MxRp` | 2 | unknown:2 | unknown（保留） — 无直接字段/值域证据 | uint16:2; int[11999..14999]; top=14999×1, 11999×1 | 1:2 |

**`stvd`**（253 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `nmmt` | 37 | unknown:37 | number_matches (high) — Repeated integer match counts in round, TV-date, special-TV-date, and offset-date records; PRESET_CONVERSION mapping | int8:37; int[1..8]; top=1×31, 7×3, 4×2 | 1:37 |
| `ntim` | 37 | unknown:37 | new_time (high) — 24-hour time values paired with new weekday/TV fields; schema time type | uint16:37; int[1230..2030]; top=1930×5, 1700×4, 1500×4 | 1:37 |
| `spld` | 37 | unknown:37 | special_date (high) — enum spcd 命中 37/37 | int8:37; int[1..10]; top=3×19, 1×6, 4×5 | 1:37 |
| `tvmt` | 37 | unknown:37 | matches_type enum (high) — enum tvmt 命中 37/37 | int8:37; int[0..30]; top=0×29, 28×6, 30×2 | 1:37 |
| `tvty` | 37 | schema:37 | TV — enum tvts 命中 37/37 | int8:37; int[1..2]; top=1×24, 2×13 | 1:37 |
| `dyad` | 27 | unknown:27 | day_to_avoid (high) — Weekday-valued field in special-TV-date records; matches lgsh.special_tv_dates.day_to_avoid | int8:27; int[1..7]; top=7×15, 6×8, 1×4 | 1:27 |
| `dyof` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | int8:4; int[1..1]; top=1×4 | 1:4 |
| `ndow` | 4 | unknown:4 | new_day_of_week (high) — Paired original/new weekday values in schedule TV-date and match-day rows | int8:4; int[7..7]; top=7×4 | 1:4 |

**`AfxD`**（96 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `fxds` | 157 | unknown:157 | fixture_dates (high) — advanced/fixture dates.xml rule-group id and matching calendar/reference shape | list:157 | 1:139, 2:5, 3:13 |
| `bsyr` | 113 | inferred:113 | base season year for relative date templates — 已有解码注释 | uint16:113; int[2000..2030]; top=2022×33, 2023×21, 2021×15 | 1:95, 2:5, 3:13 |
| `bsyi` | 111 | unknown:111 | base_year_interval (candidate) (medium) — Base-year control adjacent to bsyr and fixture-date list; sentinel/domain details remain unresolved | int8:81, uint16:30; int[1..1000]; top=1×33, 1000×30, 4×17 | 1:93, 2:5, 3:13 |
| `styr` | 91 | inferred:91 | Start Year — 已有解码注释 | uint16:91; int[2000..2030]; top=2022×27, 2023×16, 2026×14 | 1:88, 2:1, 3:2 |
| `enyr` | 84 | schema:84 | End Year — 已有解码注释 | uint16:84; int[2000..2030]; top=2022×28, 2023×17, 2025×13 | 1:81, 2:1, 3:2 |
| `DNSC` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | boolean:4; top=True×4 | 1:4 |
| `GtRc` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | list:4 | 1:4 |
| `aqtp` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | boolean:4; top=True×4 | 1:4 |
| `fycl` | 4 | unknown:4 | unknown（保留） — 无直接字段/值域证据 | record:4 | 1:4 |
| `hlps` | 4 | unknown:4 | competition.helpers (high) — advanced/comp.xml#acmp.helpers | list:4 | 1:4 |

**`cftp`**（23 个成员；按 kind 的容器出现率见 JSON）

| 子字段 | 次数 | 基线状态 | 语义假设/映射 | 值域/类型 | occurrence / kind |
|---|---:|---|---|---|---|
| `t001` | 190 | unknown:190 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:190; int[0..254]; top=6×18, 252×16, 2×15 | 1:190 |
| `t002` | 190 | unknown:190 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:190; int[0..255]; top=250×17, 255×15, 4×15 | 1:190 |
| `t003` | 190 | unknown:190 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:190; int[0..255]; top=5×15, 250×14, 254×13 | 1:190 |
| `t004` | 190 | unknown:190 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:190; int[0..255]; top=1×16, 254×15, 251×14 | 1:190 |
| `t005` | 175 | unknown:175 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:175; int[0..255]; top=253×15, 6×14, 4×14 | 1:175 |
| `t006` | 169 | unknown:169 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:169; int[1..255]; top=255×18, 2×17, 251×14 | 1:169 |
| `t007` | 125 | unknown:125 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:125; int[1..255]; top=254×11, 1×9, 3×9 | 1:125 |
| `t008` | 125 | unknown:125 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:125; int[1..255]; top=253×11, 252×9, 1×9 | 1:125 |
| `t009` | 103 | unknown:103 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:103; int[1..255]; top=255×8, 253×7, 5×6 | 1:103 |
| `t010` | 103 | unknown:103 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:103; int[1..255]; top=5×7, 253×6, 252×6 | 1:103 |
| `t011` | 78 | unknown:78 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:78; int[1..255]; top=248×5, 251×5, 254×4 | 1:78 |
| `t012` | 78 | unknown:78 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:78; int[1..255]; top=3×4, 249×4, 252×4 | 1:78 |
| `t013` | 62 | unknown:62 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:62; int[2..255]; top=255×4, 31×4, 251×3 | 1:62 |
| `t014` | 62 | unknown:62 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:62; int[1..255]; top=254×4, 32×4, 4×3 | 1:62 |
| `t015` | 62 | unknown:62 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:62; int[1..255]; top=251×4, 4×4, 10×4 | 1:62 |
| `t016` | 62 | unknown:62 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:62; int[1..255]; top=6×4, 244×4, 3×4 | 1:62 |
| `t017` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[4..254]; top=26×4, 23×3, 248×2 | 1:35 |
| `t018` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[1..248]; top=36×4, 242×2, 247×2 | 1:35 |
| `t019` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[1..252]; top=24×4, 1×4, 233×3 | 1:35 |
| `t020` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[2..255]; top=25×4, 2×4, 245×2 | 1:35 |
| `t021` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[2..254]; top=26×5, 3×3, 244×2 | 1:35 |
| `t022` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[4..253]; top=27×4, 4×4, 240×3 | 1:35 |
| `t023` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[5..252]; top=5×3, 252×3, 13×3 | 1:35 |
| `t024` | 35 | unknown:35 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:35; int[6..251]; top=237×4, 6×4, 33×3 | 1:35 |
| `t025` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[7..255]; top=236×4, 240×2, 34×2 | 1:32 |
| `t026` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[2..249]; top=235×5, 239×4, 29×3 | 1:32 |
| `t027` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[9..255]; top=234×4, 23×2, 36×2 | 1:32 |
| `t028` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[7..255]; top=16×3, 9×2, 237×2 | 1:32 |
| `t029` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[1..254]; top=230×3, 33×2, 236×2 | 1:32 |
| `t030` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[2..253]; top=2×3, 11×3, 222×2 | 1:32 |
| `t031` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[3..252]; top=243×4, 36×4, 237×3 | 1:32 |
| `t032` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[1..253]; top=242×4, 220×2, 233×2 | 1:32 |
| `t033` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[2..250]; top=241×4, 34×4, 232×3 | 1:32 |
| `t034` | 32 | unknown:32 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:32; int[3..251]; top=240×4, 223×4, 30×2 | 1:32 |
| `t035` | 28 | unknown:28 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:28; int[4..248]; top=31×2, 230×2, 7×2 | 1:28 |
| `t036` | 28 | unknown:28 | opponent slot for team-slot column; sign is home/away polarity (high) — signed 8-bit reciprocal match-pair validation across 190 rows | int8:28; int[5..247]; top=238×4, 225×4, 32×2 | 1:28 |

## 高置信新增映射

| 码/码族 | 映射 | 新增 occurrence | 证据来源 |
|---|---|---:|---|
| `mnsn` | main_stage_name (stage-name DB reference) | 14,880 | PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records |
| `strl` | stadium_rules enum | 11,334 | Value-domain overlap with schema stadium enums strl/nstr; fixture-date/offset-date/rule context |
| `crk` | current ranking level | 7,927 | rank/wrnk/lrnk record shape documented in PRESET_CONVERSION.md |
| `nmmt` | number_matches | 7,620 | Repeated integer match counts in round, TV-date, special-TV-date, and offset-date records; PRESET_CONVERSION mapping |
| `przm` | prize_money record/list | 5,774 | Prize records contain cash/currency or ranking-based amounts; PRESET_CONVERSION mapping |
| `hgrk` | highest ranking level | 3,425 | rank/wrnk/lrnk record shape documented in PRESET_CONVERSION.md |
| `lwrk` | lowest ranking level | 3,423 | rank/wrnk/lrnk record shape documented in PRESET_CONVERSION.md |
| `sbsn` | sub_stage_name (stage-name DB reference) | 3,402 | PRESET_CONVERSION.md stage-name reference mapping; stable stage-name ids across date/ranking records |
| `tvmt` | matches_type enum | 3,326 | Exact schema enum tvmt domain and TV-date record context |
| `ndow` | new_day_of_week | 3,294 | Paired original/new weekday values in schedule TV-date and match-day rows |
| `ntim` | new_time | 3,161 | 24-hour time values paired with new weekday/TV fields; schema time type |
| `ofsd` | offset_dates list | 3,070 | Day-offset/time/stadium/match-count shape matches schedule and round offset_dates schemas |
| `mtrl` | match_rules bit field | 2,902 | PRESET_CONVERSION.md bitfield verification against schema enum mtrl |
| `hidl` | highest_division_level | 2,647 | advanced/fixture dates.xml and alternative-date field bounds |
| `subr` | subs_rules enum | 2,359 | Observed ids match master.json enum subs; EXE_ENUMS.md/enum_extras.json independently recover the complete 82-id editor.exe .rdata table |
| `dyof` | day_offset | 2,211 | Offset-date record context and matching editor day_offset field |
| `fxds` | fixture_date reference/record | 2,165 | advanced/fixture dates.xml rule-group id and matching calendar/reference shape |
| `nmlg` | number_legs | 2,053 | Round records and values 1/2; PRESET_CONVERSION mapping |
| `nmxt` | number_extra_teams | 1,808 | Round/stage records; PRESET_CONVERSION mapping |
| `sche` | schedule record | 1,686 | Stage/group schedule subrecord; matches advanced/league schedule.xml#lgsh |
| `drrl` | draw_rules bit field | 1,327 | PRESET_CONVERSION.md bitfield verification against schema enum drls |
| `sort` | sort_rules enum list | 1,233 | All list items are checked against schema enum srrl |
| `mtdy` | match_days list | 1,228 | Weekday/time child records match advanced/league schedule.xml#lgsh.match_days |
| `nmrp` | number_replays | 1,141 | Round records; PRESET_CONVERSION mapping |
| `dats` | schedule.dates | 1,131 | advanced/league schedule.xml#lgsh.dates; list is nested under sche |
| `nrds` | number_rounds | 1,100 | Round-count field in stage/group preset records; PRESET_CONVERSION mapping |
| `ctmp` | cup_tie_mappings list | 882 | Round child shape matches advanced/cup round.xml#cprn.cup_tie_mappings |
| `rkli` | ranking_level_info list | 749 | Root access/qualification list and emitted ranking_level_info rows in PRESET_CONVERSION.md |
| `brpd` | break_periods list | 632 | Schedule record shape and advanced/league schedule.xml#lgsh.break_periods |
| `hlps` | competition.helpers | 514 | advanced/comp.xml#acmp.helpers |
| `aldt` | alternative_dates list | 488 | Competition helper schema and fixture-date/new-date child records |
| `stvd` | schedule.special_tv_dates | 444 | advanced/league schedule.xml#lgsh.special_tv_dates and enum/domain cross-checks |
| `fxor` | fixture_order enum | 416 | Observed numeric domain matches schema enum fixture_order |
| `spld` | special_date | 407 | special-TV context; values match schema enum spcd |
| `t001` | opponent slot for team-slot column; sign is home/away polarity | 190 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t002` | opponent slot for team-slot column; sign is home/away polarity | 190 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t003` | opponent slot for team-slot column; sign is home/away polarity | 190 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t004` | opponent slot for team-slot column; sign is home/away polarity | 190 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t005` | opponent slot for team-slot column; sign is home/away polarity | 175 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t006` | opponent slot for team-slot column; sign is home/away polarity | 169 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `idwi` | if_day_of_week_is | 149 | Weekday-valued field in date-rule rows; matches lgsh.dates.if_day_of_week_is |
| `rmic` | remove_if_clash boolean | 148 | Boolean field in schedule dates; field name abbreviation and lgsh.dates schema |
| `fnlc` | finals_comp reference | 141 | Competition helper schema defines finals_comp; typed record contains comp reference |
| `CfOD` | calculate_from_other_date record | 131 | Field occurs inside fixture-date rows; spelling and record shape match advanced/fixture dates.xml |
| `t007` | opponent slot for team-slot column; sign is home/away polarity | 125 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t008` | opponent slot for team-slot column; sign is home/away polarity | 125 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t009` | opponent slot for team-slot column; sign is home/away polarity | 103 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t010` | opponent slot for team-slot column; sign is home/away polarity | 103 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `AfxD` | year-conditioned fixture-date-set wrapper | 96 | Nested fxds schema-valid rows plus start/end/base-year controls; exact acronym expansion remains provisional |
| `amst` | all_matches_at_same_time boolean | 87 | Boolean field and exact lgsh.dates field name |
| `rmnn` | remove_if_not_needed boolean | 80 | Boolean field in schedule dates; field name abbreviation and lgsh.dates schema |
| `t011` | opponent slot for team-slot column; sign is home/away polarity | 78 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t012` | opponent slot for team-slot column; sign is home/away polarity | 78 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `hdty` | holiday_day_type enum | 64 | Holiday-date context and values in schema enum spcd |
| `t013` | opponent slot for team-slot column; sign is home/away polarity | 62 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t014` | opponent slot for team-slot column; sign is home/away polarity | 62 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t015` | opponent slot for team-slot column; sign is home/away polarity | 62 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t016` | opponent slot for team-slot column; sign is home/away polarity | 62 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t017` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t018` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t019` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t020` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t021` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t022` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t023` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t024` | opponent slot for team-slot column; sign is home/away polarity | 35 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t025` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t026` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t027` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t028` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t029` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t030` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t031` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t032` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t033` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t034` | opponent slot for team-slot column; sign is home/away polarity | 32 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `cftp` | custom fixture opponent matrix | 30 | 188/190 reciprocal signed-opponent round rows |
| `t035` | opponent slot for team-slot column; sign is home/away polarity | 28 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `t036` | opponent slot for team-slot column; sign is home/away polarity | 28 | signed 8-bit reciprocal match-pair validation across 190 rows |
| `dyad` | day_to_avoid | 27 | Weekday-valued field in special-TV-date records; matches lgsh.special_tv_dates.day_to_avoid |
| `sfty` | special_date enum | 24 | Observed Boxing Day string matches schema enum spcd |
| `cchp` | cont_cup_high_priority boolean | 18 | Acronym expands to the exact lgsh.dates schema field; boolean values |

## 交叉验证

- `cftp`: reciprocal pairings 190/190; complete rounds with expected bye count 188/190; partial rows 2; widths `{'4': 15, '5': 6, '6': 44, '8': 22, '10': 25, '12': 16, '16': 27, '24': 3, '34': 4, '36': 28}`. Zero means bye/empty slot.
- **`fxds.mont` 月基**：9,119 条完整年月日+weekday 记录全部按 1-based 月份命中；1-based 不匹配 0。星期编码 1=Sun…7=Sat。`stmn/enmn` 是独立 season-window 字段，但同为 1 基 month ID；详见 `DATE_BASE_VERDICT.md`。
- **`dats.mont` 月基**：552 条完整年月日+weekday 记录全部按 1-based 月份命中；1-based 不匹配 0。星期编码 1=Sun…7=Sat。`stmn/enmn` 是独立 season-window 字段，但同为 1 基 month ID；详见 `DATE_BASE_VERDICT.md`。
- **枚举值域命中**：`stvd.spld`→`spcd`、`stvd.tvty/tvmt`→`tvts/tvmt`、`fxds.strl`→`nstr`、`dats.hdty/sfty/fxor`→`spcd/spcd/fixture_order` 均为完整值域命中；`subr` 的 2,388 个观察值中 2,388 命中 master、2,388 命中 EXE 表（两边 ID 集相等：True）。位域：`mtrl` 全分解 2300、残余 0；`drrl` 全分解 1126、残余 0；`dtfl` 全分解 64、残余 169，故 `dtfl` 只部分命中。完整值域/异常样本见 JSON。
- **口径交叉核对**：decoded tree 与索引字段 occurrence 一致=True；`ftye` 与 member mode 一致 1178/1178。

## 欧冠与英超人类可读时间线（两个完整预设）

## 欧冠：2024 预设的日期时间线

以下是官方预设中 `AfxD/fxds` 与抽签记录的基年模板值；`year=2000/2001` 是字段流的模板年份，不应直接误读为现实 2024 赛历。具体日期节点以 `mont` 1-based 解析，星期与编码值核验一致。

**抽签（drdt）**
- 2000-06-13 (Tue) 10:00 — `stage[0]/chpr round[0]`
- 2000-06-20 (Tue) 12:00 — `stage[0]/chpr round[2]`
- 2000-06-20 (Tue) 12:00 — `stage[1]/bppr round[0]`

**比赛日期定义（AfxD/fxds：3 个年份条件集、95 个带年月日的条目）**
- **Set 0** (start=2024, end=2025; 47 dates)
  - **2000-06:** 23 Jun Fri; 27 Jun Tue 20:00 [mnsn=25]; 28 Jun Wed; 30 Jun Fri 20:00 [mnsn=26]
  - **2000-07:** 10 Jul Mon; 12 Jul Wed 20:00 [mnsn=149, sbsn=3]; 19 Jul Wed 20:00 [mnsn=149, sbsn=4]; 20 Jul Thu; 24 Jul Mon 12:00; 24 Jul Mon; 26 Jul Wed 20:00 [mnsn=150, sbsn=3]
  - **2000-08:** 02 Aug Wed 20:00 [mnsn=150, sbsn=4]; 03 Aug Thu; 07 Aug Mon 12:00; 07 Aug Mon; 09 Aug Wed 20:00 [mnsn=151, sbsn=3]; 16 Aug Wed 20:00 [mnsn=151, sbsn=4]; 17 Aug Thu; 22 Aug Tue 20:00 [mnsn=21]; 23 Aug Wed 20:00 [mnsn=21, sbsn=3]; 24 Aug Thu; 29 Aug Tue 20:00 [mnsn=21]; 30 Aug Wed 20:00 [mnsn=21, sbsn=4]
  - **2000-09:** 01 Sep Fri; 20 Sep Wed 20:00 [mnsn=145]
  - **2000-10:** 04 Oct Wed 20:00 [mnsn=145]; 25 Oct Wed 20:00 [mnsn=145]
  - **2000-11:** 08 Nov Wed 20:00 [mnsn=145]; 29 Nov Wed 20:00 [mnsn=145]
  - **2000-12:** 13 Dec Wed 20:00 [mnsn=145]
  - **2001-01:** 22 Jan Mon; 24 Jan Wed 20:00 [mnsn=145]; 29 Jan Mon; 31 Jan Wed 20:00 [mnsn=145]
  - **2001-02:** 01 Feb Thu; 05 Feb Mon 20:00; 13 Feb Tue 20:00 [mnsn=164, sbsn=3]; 20 Feb Tue 20:00 [mnsn=164, sbsn=4]
  - **2001-03:** 02 Mar Fri 20:00; 06 Mar Tue 20:00 [mnsn=165, sbsn=3]; 13 Mar Tue 20:00 [mnsn=165, sbsn=4]; 23 Mar Fri 20:00
  - **2001-04:** 10 Apr Tue 20:00 [mnsn=17, sbsn=3]; 17 Apr Tue 20:00 [mnsn=17, sbsn=4]
  - **2001-05:** 01 May Tue 20:00 [mnsn=18, sbsn=3]; 08 May Tue 20:00 [mnsn=18, sbsn=4]
  - **2001-06:** 02 Jun Sat 20:00 [mnsn=20]
- **Set 1** (start=2026, end=None; 47 dates)
  - **2000-06:** 23 Jun Fri; 27 Jun Tue 20:00 [mnsn=25]; 28 Jun Wed; 30 Jun Fri 20:00 [mnsn=26]
  - **2000-07:** 10 Jul Mon; 12 Jul Wed 20:00 [mnsn=149, sbsn=3]; 19 Jul Wed 20:00 [mnsn=149, sbsn=4]; 20 Jul Thu; 24 Jul Mon 12:00; 24 Jul Mon; 26 Jul Wed 20:00 [mnsn=150, sbsn=3]
  - **2000-08:** 02 Aug Wed 20:00 [mnsn=150, sbsn=4]; 03 Aug Thu; 07 Aug Mon 12:00; 07 Aug Mon; 09 Aug Wed 20:00 [mnsn=151, sbsn=3]; 16 Aug Wed 20:00 [mnsn=151, sbsn=4]; 17 Aug Thu; 22 Aug Tue 20:00 [mnsn=21]; 23 Aug Wed 20:00 [mnsn=21, sbsn=3]; 24 Aug Thu; 29 Aug Tue 20:00 [mnsn=21]; 30 Aug Wed 20:00 [mnsn=21, sbsn=4]
  - **2000-09:** 01 Sep Fri; 13 Sep Wed 20:00 [mnsn=145]; 20 Sep Wed 20:00 [mnsn=145]
  - **2000-10:** 25 Oct Wed 20:00 [mnsn=145]
  - **2000-11:** 08 Nov Wed 20:00 [mnsn=145]; 29 Nov Wed 20:00 [mnsn=145]
  - **2000-12:** 13 Dec Wed 20:00 [mnsn=145]
  - **2001-01:** 22 Jan Mon; 24 Jan Wed 20:00 [mnsn=145]; 29 Jan Mon; 31 Jan Wed 20:00 [mnsn=145]
  - **2001-02:** 01 Feb Thu; 05 Feb Mon 20:00; 13 Feb Tue 20:00 [mnsn=164, sbsn=3]; 20 Feb Tue 20:00 [mnsn=164, sbsn=4]
  - **2001-03:** 02 Mar Fri 20:00; 06 Mar Tue 20:00 [mnsn=165, sbsn=3]; 13 Mar Tue 20:00 [mnsn=165, sbsn=4]; 23 Mar Fri 20:00
  - **2001-04:** 10 Apr Tue 20:00 [mnsn=17, sbsn=3]; 17 Apr Tue 20:00 [mnsn=17, sbsn=4]
  - **2001-05:** 01 May Tue 20:00 [mnsn=18, sbsn=3]; 08 May Tue 20:00 [mnsn=18, sbsn=4]
  - **2001-06:** 02 Jun Sat 20:00 [mnsn=20]
- **Set 2** (start=2028, end=2028, base=2028, interval=1000; 1 dates)
  - **2000-11:** 15 Nov Wed 20:00 [mnsn=145]

## 英超：赛季日程时间线

`dats` 的日历日期与 `fxds` 中的比赛日期均是模板年月日（2000/2001 基年），不是目标赛季的绝对年份。周日=1…周六=7；具体日期的 `mont` 经 9,671 个完整日期+星期样本验证为 1-based。

**常规比赛日（sche/mtdy）**
- Sat 15:00
- Tue
- Wed

**固定/特殊比赛日期（sche/dats，有完整年月日者）**
- 2000-11-18 (Sat)
- 2000-12-26 (Tue) 15:00
- 2000-12-29 (Fri) 15:00
- 2000-12-29 (Fri) 15:00
- 2000-12-29 (Fri) 19:45
- 2000-12-29 (Fri) 19:45
- 2000-12-29 (Fri) 19:45
- 2000-12-29 (Fri) 19:45
- 2000-12-29 (Fri) 19:45
- 2001-01-01 (Mon) 15:00

**电视调度（sche/tvds，按预设行序）**
- 1 场 Sat→Fri 20:00 / national / english_prem_matches
- 1 场 Sat→Sat 12:30 / national / shared
- 1 场 Sat→Sat 17:30 / national / shared
- 1 场 Sat→Sat 19:45 / national / shared
- 1 场 Sat→Sun 14:00 / national / shared
- 1 场 Sat→Sun 16:30 / national / shared
- 1 场 Sat→Mon 20:00 / national / shared
- 0 场 Tue→Wed / dont_televise / uefa_cup_teams_only

**特殊节日电视调度（sche/stvd）**
- boxing_day：避开 Sat，1 场，12:45
- boxing_day：避开 Sat，8 场，15:00
- boxing_day：避开 Sat，1 场，17:30
- easter_saturday：避开 Sat，1 场，12:45
- easter_saturday：避开 Sat，1 场，17:15
- easter_monday：避开 Sat，1 场，12:45
- easter_monday：避开 Sat，1 场，17:15
- new_years_day：避开 Sat，1 场，17:30
- new_years_day：避开 Sat，1 场，13:30

### 足总杯轮次相对日期规则（第三项交叉核验）

`drdt` 首轮有完整模板日；后续轮次的 `pvrn/dyof`、`dat2.dyof` 是相对锚点/日期偏移。以下忠实列出编码，不将未解析的锚点强行换算成绝对日期。

| 轮次 | 队伍 / 场次 | 抽签规则 | 比赛日期偏移 |
|---:|---:|---|---|
| 1 | 160 / 80 | 2000-09-11 (Mon) 12:00 | dyof=+4d 19:45 |
| 2 | 80 / 40 | pvrn=150; dyof=+2d 12:00 | dyof=+4d 19:45 |
| 3 | 64 / 32 | pvrn=151; dyof=+2d 12:00 | dyof=+4d 19:45 |
| 4 | 80 / 40 | pvrn=152; dyof=+2d 19:00 | dyof=+11d 19:45 |
| 5 | 40 / 20 | pvrn=6; dyof=+2d 19:00 | dyof=+11d 19:45 |
| 6 | 64 / 32 | pvrn=7; dyof=+2d 19:00 | dyof=+11d 19:45 |
| 7 | 32 / 16 | pvrn=8; dyof=+2d 19:00 | dyof=+11d 19:45 |
| 8 | 16 / 8 | pvrn=9; dyof=+2d 19:00 | — |
| 9 | 8 / 4 | pvrn=10; dyof=+2d 19:00 | — |
| 10 | 4 / 2 | relative; dyof=+1d 19:00 | — |
| 11 | 2 / 1 | pvrn=18; dyof=+0d 20:00 | — |

编码偏移分布：`dat2.dyof`={'11': 4, '4': 3}；抽签 `dyof`={'0': 1, '1': 1, '2': 8}。

## 边界与未解项

- 日期基准冲突已裁决：具体日历记录 `mont` 与季节窗口 `stmn/enmn` 均为 1..12 月 ID；星期 `dyow` 为 1=Sun…7=Sat。9,671 条完整 preset 日历样本、1,003 组 season-window 值、用户原始 XML 与 editor.exe 静态表交叉支持；转换器已按 1 基译出月份。完整三源证据及回归差异见 `DATE_BASE_VERDICT.md`。
- `reports/editor_schema/EXE_ENUMS.md` 存在并已查阅；其 `subs` 82 项静态表与 `enum_extras.json` 为 master.json/语义映射的独立证据源。
- `AfxD` 的结构性角色（年份条件下的 fixture-date 集合包装器）为高置信，但字面缩写扩展仍未证实；`MtTv` 的电视收入解释仍为中置信，`cash` 不应一概解释成奖金。
- `cftp` 的符号已证明表示比赛两侧不同，正负号具体对应主/客场哪一边尚未由带球队名的真实赛程验证；两个异常行仍列为 partial。
- 本报告是静态语料映射，不代表官方编辑器导入/运行验收；未知 occurrence 保留，不猜测剩余高频码。

## 重跑

```powershell
python -I scripts/modding_preset_fieldmap.py
```

机器可读完整账本：`reports/editor_presets/preset_field_map.json`。
