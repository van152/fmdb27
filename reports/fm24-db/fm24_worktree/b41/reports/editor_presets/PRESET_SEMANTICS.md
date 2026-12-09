# FM24 comps.dbc 预设成员 DBC v4 语义解码报告

## 结论先行

1. **成员级 DBC v4 已解码**：`comps.dbc` 的 1,219 个成员中，1,178 个字段流成员全部完整消费；另 41 个 mode 9 `fixtures_*.dbc` 已解析为固定 25-byte 赛程记录，日期、参赛 ID、轮次及对阵统计见 `FIXTURES_CALENDAR.md`。可重跑：`python -I scripts/modding_decode_presets.py`。
2. **一个预设定义的是一个完整赛事的机器可执行描述**：赛事类型/层级、赛季日期框架、参赛资格（access list）、阶段（stages）与轮次（rounds）树、抽签与比赛日期、电视转播日期、奖金（冠军/出场/晋级等）、历史（历年冠军）、编辑器分支与子目录路径。它就是"编辑器 UI 新建赛事能选到的官方模板"在游戏侧的种子数据。
3. **字段语义映射**：以 `reports/editor_schema/master.json` 的 3,009 个字段码精确匹配为主干，另有一批以静态证据标注的推断码（含两条 1,218/1,218 全量验证的硬证据：`ftye`=成员 kind、`XSvC`=`comps.txt` 第三列数字）。字段码覆盖率（schema 精确匹配）均值 43.9%，三个知名预设为 37-39%；加上推断码与 record 类型标签后，字段"可解释"比例约 54-62%，其余按文件如实列为 unknown。
4. **可以且建议作为 ⑤ 代码生成器的输入模板**，但不是"直接消费"：预设的 4 字符码体系与编辑器 schema 字段码同族但不等价（存在同名碰撞，如 `indx`=序号 vs schema `Kit`；`cash`=奖金 vs schema `Fine Amount`），且预设日期以 base year 2000 的相对日期存储。生成器应把 `presets_semantics/*.json` 当作"官方赛事结构参考库"（阶段数、轮次数、队伍数、日期框架、奖金结构），再经一层 code→editor-field 映射生成编辑器 XML；不要把预设 JSON 直接序列化成编辑器格式。
5. **41 个 `fixtures_*.dbc`**（mode 9）不是字段流，而是具体赛程日历成员：9-byte DBC 头后为 `[u32 fixture_index][u32 record_count][record_count × 25-byte rows]`；实测年份为 2022–2024。旧的 2000–2079 / 跨 50 赛季周期模板说法是任意 u16 扫描产生的误判，已证伪。详见 `FIXTURES_CALENDAR.md`。

## 1. 格式结论（成员级 DBC v4 字段流）

### 1.1 容器与成员

- 外壳：`data/sicomps/comps.dbc` = DBC v4/mode2，偏移 8 内嵌 resource-FMF，1,219 个成员已解出到 `reports/editor_presets/comps_fmf/comps/`（上一轮工作）。
- 成员头：`03 01 "cbd."` + u16 version=4 + u8 mode。模式分布（字段流成员）：mode 1×845、3×107、2×53、12×57、10×56、11×56、5×1、8×3；另有 mode 9×41（fixtures）。
- 成员名：`comp_<name>_<branch>.dbc` / `nation_<name>_<branch>.dbc` / `fixtures_<n>.dbc`，`comps.txt` 每行 `name(branch),count`。

### 1.2 字段流文法（本报告建立，全部由解析验证）

> "全部由解析验证"的口径（按 README 证据等级）：**L1**——自家解码器 `modding_decode_presets.py` 对 1,178 个字段流成员全量消费（全部字节耗尽、边界精确），文法由此归纳并可复跑；文法对 wire 的解释未由独立参照（XML/官方档案）逐字段对过，更未做 L4 加载验收。

```
payload  = flags(3 字节) + root value + [u32 字段数 + 字段...]（root 为标量时）
field    = ASCII 码字节串 + 0x01 + value      （0x01 既是码结束符也是 value 标记）
value    = 0x01 + 类型字节 + 载荷
record   = 0x01 0x0A + u32 字段数 + 字段...
list     = 0x01 0x0B + u32 元素数 + value...
```

- **字段码**：小端 u32 存储；语义名 = 大端 ASCII 解释 = 存储字节反序。与上轮 `property_map.json` 证明的 4 字符码大端打包（0x53737364→"Ssds"）同一体系。短码右补空格（存储 `"  di"` → `id`）。
- **值类型**（0x01 标记后 1 字节类型码，本报告实测）：

| 类型 | 含义 | 载荷 |
|---|---|---|
| 0x00 | null | 无 |
| 0x01 | int32 | 4 字节（全 ASCII 时是 4 字符 tag，如 `"comp"`,`"stnm"`,`"dtrn"`） |
| 0x02 | uint32 | 4 字节（同上，tag 常见） |
| 0x03 | boolean | 1 字节 |
| 0x04 / 0x20 | raw4 | 4 字节 |
| 0x05 | **float64**（本轮新证） | 8 字节（奖金 `cash` 用） |
| 0x0A | record | u32 + 字段 |
| 0x0B | list | u32 + value |
| 0x0C | **路径字符串**（本轮新证） | u32 长度 + 字节（如 `C:/fm-staging/data/sicomps/...`） |
| 0x0D / 0x11 / 0x13 | int8 | 1 字节 |
| 0x0F / 0x18 | u64 | 8 字节（`Nnat` 复合 id：高 16 位=DBID） |
| 0x12 | uint16 | 2 字节（year/time） |
| 0x15 | uint32 | 4 字节 |
| 0x19 | float32 | 4 字节 |
| 0x1A | utf8 字符串 | u32 长度 + 字节 |

- **root value**：可为标量（int32/int8/uint16/float64/null）或 record/list；标量 root 后跟 u32 字段数与根字段；容器 root 自带计数，其后如仍有 u32+字段也一并解析（nation 预设即此形态）。
- **flags 3 字节**：观测值 `000000`/`010000` 为主，罕见 `e80300`(1000)、`f10d00`(3569)，含义未确立（不阻塞解析）。
- **typed 子记录**：record 的第一个字段通常名为 `id`，其值是 4 字符 ASCII tag，标明该记录的用途类型（如 `stnm`=stage name、`dtrn`=赛季日期区间、`drdt`=抽签日期、`date`/`dat2`=比赛日期、`wrnk`/`lrnk`=排名窗口、`wnpz`/`lspz`/`tppr`/`apmn`/`drpz`=奖金、`leag`/`cup `/`team`/`nati`/`grou`=来源对象类型）。语料共 521 个不同 tag。

### 1.4 两条全量硬证据

> 证据口径（按 README 证据等级）：`ftye` 的 mode 复述是对**自家解码成员 JSON** 与容器 mode 字节的逐项相等比较（L1 结构等值）；`XSvC` 是与**独立参照** `comps.txt`（官方资源文件，经自家解码）逐行数值比对（L2 等值，参照本体仍是游戏文件而非外部真实事实）。两者都不是 L4。

- **`ftye` = 成员 kind**：其值分布 {1:845, 3:107, 2:53, 12:57, 10:56, 11:56, 8:3, 5:1} 与成员 mode 分布 1:1 完全一致；且是（标量 root 文件的）第一个根字段。结论：`ftye` 把容器 mode 字节复述为字段（"file type"）。
- **`XSvC` = comps.txt 第三列**：1178/1178 个带名称成员中，根字段 `XSvC` 的值全部等于 `comps.txt` 该行的 `count`（如欧冠 96、英超 202、足总杯 82）。该列含义 = 该预设家族产出的比赛条目数（推测，但数值全量吻合）。

## 2. 字段映射方法

按优先级对每个字段 occurrence 赋语义：

1. **CONTEXT_OVERRIDES**（碰撞修正，4 条）：schema 中同名但预设语境证据表明含义不同——`indx`=列表内序号（schema `Kit`）、`cash`=奖金数额（schema `Fine Amount`）、`curr`=货币引用 id（schema `Current Ranking`）、`date`=日期记录（schema `Initial Market Pool Payment Date`）。
2. **master.json `field_codes`**（3,009 码，精确匹配）：`comp`/`type`/`year`/`levl`/`stgs`/`styr`/`ntms`/`stgn`/`mont`/`dyow`/`stdt`/`endt`/`time`/`nati` 等。root 的 `type` 另按 `cmty` 枚举解码（21=Club Champions Cup、1=Domestic Division、2=Domestic Main Cup，与三个预设完全吻合）。
3. **INFERRED_CODES**（30 条，逐条附证据，JSON 中带 `_inferred: true`）：`vers`/`ygap`/`bsyr`/`styr`/`styo`/`enyo`/`stmn`/`enmn`/`dyom`/`dtrn`/`hssd`/`drdt`/`wrnk`/`stnm`/`nati`/`SqSl`/`file`/`EdBr`/`EdDt`/`SubF`/`Bran`/`DBID`/`Nnat`/`comp`/`ftye`/`XSvC` 等。
4. **`id` tag 字段**：记为 `record type tag`（tag:xxx），不参与 schema 匹配。
5. 其余如实列入 `unknown_codes`（JSON 逐文件列出 + 索引汇总 top40）。

## 3. 覆盖率（明确数字）

字段 occurrence 的四分口径（schema 精确匹配 / 推断 / record tag / unknown）：

| 预设 | 总 occurrence | schema 匹配 | 推断 | tag | unknown |
|---|---:|---:|---:|---:|---:|
| comp_eur_champions_cup_2024（欧冠） | 3,010 | 880 (29.2%) | 525 (17.4%) | 225 (7.5%) | 1,380 (45.8%) |
| comp_eng_prem（英超） | 978 | 260 (26.6%) | 223 (22.8%) | 93 (9.5%) | 402 (41.1%) |
| comp_eng_fa_cup（足总杯） | 1,183 | 304 (25.7%) | 234 (19.8%) | 136 (11.5%) | 509 (43.0%) |

- 仅 schema 精确匹配口径（`schema_coverage`）：欧冠 38.9%、英超 39.3%、足总杯 37.4%；语料均值 43.9%（中位 42.6%，最小 0（2 个 13 字段的微型国家后备赛事预设），最大 82.1%）。
- **可解释合计**（schema+推断+tag）：欧冠 54.2%、英超 58.9%、足总杯 57.0%。
- 语料合计：1,155 个不同字段码、565,614 次字段出现、521 个不同 record tag。
- 高频 unknown 码（跨成员出现文件数）：`ilgf`(961，几乎全为 false)、`subr`(945，值 56-67 主cluster)、`fxri`(910，小序数)、`fxds`(877)、`strl`(873，多为 1)、`ftac`(773)、`nmmt`(743，值 1/2/4/8=对局场次数推测)、`sort`(719)、`dcin`(716)、`mtdy`(693)、`rank`(692)、`sche`(691)、`nrds`(685，值 1-5=轮数推测)——这些高频码有稳定值域，语义仍需 EXE/交叉引用证据，本报告不猜。

## 4. 三个知名预设解码结果

### 4.1 欧冠 `comp_eur_champions_cup_2024_1442.dbc`（mode 1，26,925 B）

- 头部：`comp=1301394`（赛事名 translation id）、`type=21`→cmty "Club Champions Cup"、`levl=0`、`year=2000`（相对日期基年）、`ygap=1`（跨年）、`bsyr=2000`、`styr=2024`、`dtrn={stmn:6, styo:0, enmn:6, enyo:1}`（赛季日期框，1 基月：6 月至次年 6 月）、`dcin=0`、`file="eur_champions_cup_2024"`、`SubF="./continental/eur/men/"`、`EdBr="main"`。
- `rkli`（access list）13 行：每行 `{levl: 0..12, ntms: 该联赛排名可入围席位数, mnsn: 名称记录或长度, type}` — 与 UEFA 协会排名席位表形状一致（1,1,2,4,8,…）（推测但形状吻合）。
- `stgs` 4 个 stage（id tag `chpr` 等）：每个 stage `{indx, type, stnm(stage name 记录), rnds(轮次列表), …}`；首轮 `rnds[0]`：`stgn=25`（阶段名 DB 记录）、`ntms=4`、`nmmt=2`（4 队 2 场 = 预选轮小组决赛制）、抽签日期 `drdt{time:1000, dyow:3, dyom:13, mont:6, year:2000}`、排名窗口 `wrnk{crk:0, hgrk:0, lwrk:11}`、`mstc=1500`、`apmn{cash:100000, curr:7}`、`wnpz{cash:0, curr:7}` 等。
- `hstn` 历史列表 3 条：`nati` 记录（DBID=799 等）+ `raey`(2022/2023) + `Chsl`/`natl` 子表 = 历年冠军国家（推测）。
- `ftcl` 2 条：`{epyt:1, stdt, endt, tPlB:"ko_stage"}` 与 `{epyt:2, ..., "ko_stage_winter"}` = 冬歇分段日期（推测）。
- 完整树状渲染：`presets_semantics/trees/comp_eur_champions_cup_2024_1442.txt`（6,409 行）。

### 4.2 英超 `comp_eng_prem_1435.dbc`（mode 1，9,315 B）

- `comp=11`（小 id，联赛名走 nation 内部命名链，推测）、`type=1`→"Domestic Division"、`year=2000`、`dtrn={stmn:7, styo:0, enmn:5, enyo:…}`（1 基月：7 月开、次年 5 月止）。
- `stgs` 1 个 stage（tag `leag`）：`ntms=20`（20 队）、`tems=[{id:1, comp:11}]`（参赛来源=指定 comp）、`nrds=2`（双循环）、`prio=2`、`sche={chcl:1, mtdy:[{dyow:7, time:1500},{dyow:3},{dyow:4}], tvds:[8 条电视日期记录]}`、`relr`（升降级记录，774 行处）等。
- `rkli` 为空（国内联赛无 access list）。

### 4.3 足总杯 `comp_eng_fa_cup_1436.dbc`（mode 1，10,791 B）

- `comp=1301426`（名称 translation id）、`type=2`→"Domestic Main Cup"、`dtrn={stmn:9, ...}`。
- `stgs` 1 个 stage（tag `cup `）：`ntms=276`（本届参赛队数）、`rvtm=true`、`rnds` 11 轮淘汰：首轮 `{stgn:150, ntms:160, nmmt:80（80 场）, drdt 9 月 11 日 12:00, wnpz{cash:3375}, dat2（第二轮日期）, …}`，逐轮队伍数递减。
- 另有 `fnlc`（决赛）等 tag 记录与 15 条轮次参数表。

### 4.4 对"一个预设定义了什么"的回答

一个 comp 预设 = 一个赛事的**完整规则与日历模板**：类型与层级（cmty type、levl）、名称引用（translation id 或 nation 内部 id）、赛季日期框架（相对基年 2000 的月/日/星期模板 + 实际 start year）、参赛来源与资格表（tems/rkli）、阶段→轮次的嵌套结构（stgs/rnds：每轮队伍数、比赛数、抽签日期、排名窗口、晋级规则）、奖金表（wnpz/lspz/tppr/apmn/drpz/chpr，含币种 curr）、电视转播（tvds）、历史冠军（hstn）、编辑器元数据（EdBr/EdDt/SubF/file）。这正是编辑器"新建赛事"UI 背后可选的官方模板集；编辑器侧另有 basic comps 规则组 XML（上轮 RULE_TEMPLATES 报告）是同一批赛事在编辑器格式里的表达。

## 5. fixtures_*.dbc（41 个赛程日历成员）

- mode 9，**不是字段流**：9-byte DBC 头后的布局为 `[u32 fixture_index][u32 record_count][record_count × 25-byte rows]`。41 个成员共 12,926 行；所有记录边界精确耗尽，日历日期全有效。
- 25-byte row（偏移相对每行起点）：`0:u32 participant-A ID, 4:u32 participant-B ID, 8:u16 year, 10:u16 HHMM, 12:u8 unresolved, 13:u8 day, 14:u8 month, 15..19: opaque, 20:u8 unresolved, 21:u8 round-index candidate (0xff sentinel), 22:u8 (全为 1), 23..24: ffff sentinel`。ID→球队名和若干标志字节尚未映射。
- **结论：具体赛季赛程，不是跨约 50 年的周期日历。** 真正 year 字段位于 offset 8，全部值为 2022–2024；此前 2000–2079 候选来自在任意 u16 偏移扫描，其中 HHMM=2000 被误当成 year。`fixtures_6/9/16` 分别呈 16/24/20 队双循环完整赛程；`fixtures_9` 的 2023-08-04 20:00 开始、2024-05-04 结束与 EFL 官方 2023/24 Championship 的赛季首场/末轮日期相合，但 participant ID 未在此轮映射到俱乐部名。完整 row JSON 位于 `presets_semantics/fixtures_*.json`；跨容器关系和限制见 `FIXTURES_CALENDAR.md`。

## 6. 与编辑器 v6 格式的差异

| 维度 | 编辑器 v6（chcd） | comps 预设 v4 |
|---|---|---|
| 外壳 | mode0 zstd / mode1 AES-CTR；载荷带 `chcd` 头（root_count + "chcd" + 0x18 + u32 变更数） | 9 字节 `03 01 cbd. v4 mode`；载荷直接是字段流（flags3 + root value + 根字段） |
| 顶层结构 | root properties + `files` list + `db_changes` 扁平表 | 一个 root value + 根字段表（无 files/db_changes） |
| 值类型 | KNOWN_TYPES 17 种（0x00-0x20，无 0x05/0x0C） | 同族 + 0x05 float64 + 0x0C 路径字符串 |
| 字段码 | 同一 4 字符大端打包体系（`property_map.json` 已证） | 同体系，但码表是"预设内部码"，与 schema 有同名碰撞 |
| 记录类型 | db_changes 行 = {table, id, property, value} | typed 子记录（id=4 字符 tag） |
| 用途 | 用户存档的增量变更 | 官方赛事种子模板 |

## 7. 对 ⑤ 代码生成器的可用性

- **可用的**：`presets_semantics_index.json`（选模板：名称/branch/kind/覆盖率/unknown 一览）→ `presets_semantics/<name>.json`（结构化记录树 + 每字段 `_sem` 语义名）→ `trees/<name>.txt`（人读树）。可回答"欧冠有几个 stage/round、每轮多少队、奖金结构、日期框架"等模板问题。
- **需要转换层**：预设码→编辑器 schema 字段的映射是"码同族、义有别"（碰撞见 §2.1），日期是相对基年（`year=2000` + 月/日/星期分量）需加 `styr` 偏移，奖金/货币是 DB 记录引用（curr=7 等）需查库。因此不能把预设 JSON 直接序列化为编辑器 XML；正确姿势是取其结构参数，按编辑器 schema 字段名与依赖生成新赛事。
- **边界**：unknown 码（40-46%）未映射，不能保证"任何预设字段都能落到编辑器字段"；生成器应以"结构模板 + 显式字段白名单"方式消费，而非全量转写。

## 8. 重跑

```powershell
python -I scripts/modding_decode_presets.py            # 全量 1219 成员 → presets_semantics/*.json + 索引
python -I scripts/modding_decode_presets.py --members comp_eur_champions_cup_2024_1442.dbc --tree comp_eur_champions_cup_2024_1442.dbc   # 单文件 + 树
```

输入只读：`reports/editor_presets/comps_fmf/`（上轮解出成员）、`reports/editor_schema/master.json`、`reports/editor_presets/comps_fmf_index.json`。全部输出写入 `reports/editor_presets/presets_semantics/`（1,219 个 JSON + 索引 + trees/）。未启动游戏或编辑器。

## 9. 推测项清单（其余结论均有静态证据）

- `dtrn.stmn/enmn` 月基已由 `DATE_BASE_VERDICT.md` 裁决为 1 基；`styo/enyo` 的年偏移与 `bsyr`=相对日期基年的语义仍属推断。
- `rkli` = UEFA 式资格/席位表；`hstn` = 历史冠军；`ftcl` = 冬歇分段。
- `nmmt`=每对局场次、`nrds`=轮数、`mtdy`=比赛日、`subr`/`fxri`/`strl`/`ftac`/`sche` 等高频 unknown 的具体语义。
- fixtures 的固定记录结构与“跨赛季周期模板”假设已由 `FIXTURES_CALENDAR.md` 解码并证伪；`comps.txt` 第三列 = 预设产出比赛条目数。
- flags 3 字节与小 id（prem `comp=11`）的含义。
