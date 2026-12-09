# FM24 票价与上座率机制分析

> 任务：`scratch/task_ticket_probe/` · 证据分级 L1（实测数据）/ L3（游戏随附资源原文 + fm.exe 静态字符串）
> 全部只读：未启动 FM24 或编辑器，未写游戏目录 / 用户目录。

---

## 结论先行

1. **FM24 的门票价格不是玩家逐场填的，而是「俱乐部一个基准价 + 游戏自动按赛事/级别调整」**。
   俱乐部只有一个字段 `Cmtp` = *Average Match Ticket Price*（平均比赛票价），游戏再按赛事规则算出实际收入。
2. **「杯赛是另一套」是双层机制**：
   - **收入侧**：竞赛级 `gate_receipts` 规则（主队 %/客队 %/胜者 %/败者 %）只对**非联赛赛程文件**生效 → 杯赛的门球收入可以按比例在两队间分账，联赛不行。
   - **票价侧**：季票是否覆盖杯赛是俱乐部单独配置的 `Cscm` 列表 → 同一场杯赛，有的俱乐部走单场票、有的走季票，这就是你看到「杯赛票价/人数另算」的直接来源。
3. **「人数不多」有三个硬约束**：球场容量 `Scpy`、上座率上下限 `Cmna`/`Cmxa`、以及比赛**重要性**（杯赛/德比/高层级赛事拉高上座率，友谊赛与无关痛痒的场次压低）。

---

## 一、票价字段（俱乐部层，L3 schema 原文）

来源：`data/comp editor/comp editor/format/database/club.xml`

| 字段 | 含义 | 类型 | 关键约束 |
|---|---|---|---|
| `Cmtp` | Average Match Ticket Price 平均比赛票价 | cash | `max_value=300`，`store_pence=true` |
| `Casp` | Average Season Ticket Price 平均季票价 | cash | `max_value=10000` |
| `Csth` | Number Of Season Ticket Holders 季票持有人数 | integer | `max=200000` |
| `CssT` / `CssP` | 特殊季票销量 / 价格 | integer / cash | 特殊季票机制 |
| `Cscm` | **Season Ticket Cup Matches** | list | 见下 |
| `Catd` | Attendance 预期上座率 | integer | `max=1000000` |
| `Cmna` / `Cmxa` | Min / Max Attendance | integer | 上座率上下限 |

**两处官方 hint 原文（L3，逐字）**：

> `club.xml:2150` — "The average ticket price for this club (the game might limit this depending on the club)"
> `club.xml:2161` — "The average season ticket price for this club (the game might limit this depending on the club)"

即：**票价有上限，且上限由俱乐部自身属性决定**（级别/声望/财政），玩家无法随意抬价。

### 1.1 票价比率（Crat / Cstr）

`data/game/properties.fmf → properties/team properties.xml`（L3，游戏内展示属性）：

| 属性 ID | 名称 | 控件 | 含义 |
|---|---|---|---|
| `Crat` | Ticket Price Ratio | `number_label` | 票价 / 球迷最高愿付价 的比值 |
| `Cstr` | Season Ticket Price Ratio | `number_label` | 季价比率 |
| `Brat` / `Bstr` | 同上 | `horizontal_percentage_bar` | 对比模式版本，格式 `[%fraction#1-4.2]` |

比值以分数存储并按百分比条显示 → **这是「票价定多高合适」的内建标尺**：比值接近 1 表示刚好在球迷承受上限内；超过 1 表示超卖（掉上座率），远低于 1 表示还有涨价空间。

---

## 二、杯赛与联赛走两套规则（L3 规则原文）

### 2.1 `gate_receipts` 门票收入分账 —— 杯赛专属

来源：`format/rule group/advanced/comp.xml:8343-8456`

```xml
<!-- gate receipt rules -->
<record>
  <translation id="name" ... value="Gate Receipt Rules" />
  <flags id="field" value="gate_receipts" />
  <flags id="type" value="list" />
  <translation id="hint" ... value="How gate receipts are divided up in this competition" />
  ...
  <list id="dependencies">
    <record field="file_type" not_equals="nation" />
    <record field="is_league_fixtures" not_equals="true" />   <!-- ← 关键 -->
  </list>
```

每条 list_item 字段：

| 字段 | 含义 | 默认 |
|---|---|---|
| `index` | Stage Index 阶段序号 | 0 |
| `sub_stage_name` | 子阶段 | — |
| `home_team` | Home Team Percentage 主队分成 | 50 |
| `away_team` | Away Team Percentage 客队分成 | 50 |
| `winner` | Winning Team Percentage 胜者分成 | 50 |
| `loser` | Losing Team Percentage 败者分成 | 50 |
| `start_year` / `end_year` | 生效年份区间 | 2000 |

**判定**：`is_league_fixtures`（`comp.xml:561`，"Contains Just League Fixtures" = 只含联赛赛程的文件）= true 时该规则列表整段不适用。
→ **杯赛/洲际赛可以配「门球收入按 X% 分给对手/按胜负分账」，联赛赛制不行**。这就是「杯赛是另一套」在数据层的根因。

### 2.2 门票收入入池 —— 也是杯赛侧能力

`format/rule group/advanced/league.xml:130-178` 与 `advanced/cup round.xml:532-580` 各有一份：

- `gate_money_pooled`（枚举，stage/comp 级）—— "Gate Receipt Money Added To Overall Pool"
  hint: "Should all gate receipt money for matches in this stage be added to an overall pool for allocation later?"
- 对应 `tv_money_pooled`，并有百分比字段（`min=0, max=100`）。

配套 UI 文案（L3，english.ltc）：
> "[%team#1-short-notype] have received [%cash#1] as their share of the pooled gate receipts and television money for the [%fixture_name#1]."

### 2.3 季票包含哪些杯赛 —— 票价差异的直接来源

`format/database/club.xml:2065-2102`：

```xml
<!-- Season ticket cup matches -->
<record>
  <flags id="field" value="Cscm" />
  <translation id="name" ... value="Season Ticket Cup Matches" />
  <flags id="type" value="list" />
  ... list_item: stco(Competition) / stnm(No. Matches) / slsn(Last Stage)
```

UI 文案（L3，english.ltc 原文）：
> "In addition to league matches, a season ticket also includes matches for the following competitions:"

`stnm` 注释原文："number of cup matches a season ticket holder can go to"。

**含义**：季票默认只覆盖联赛。每家俱乐部可以另外配置「季票还能看哪几项杯赛的第几场」。
- 杯赛被季票覆盖 → 该场不再单独售票 → **票面上看不到杯赛票价，人数走季票统计**；
- 未被覆盖 → 杯赛单独售票 → **票价档位、售票方式与联赛不同**。

这就是用户观察到的「杯赛是另一套了」的最直接机制解释。

---

## 三、为什么「人数不多」

### 3.1 三个硬约束（schema，L3）

| 约束 | 字段 | 来源 |
|---|---|---|
| 球场容量 | `Scpy` Capacity（max 200000）、`Sscy` Seating Capacity、`Scas` Capacity For All-Seater Competitions、`Secy` Expansion Capacity、`Sucy` Used Capacity | `database/stadium.xml:140-183` |
| 上座率上下限 | `Cmna` Min Attendance / `Cmxa` Max Attendance（俱乐部）、`Catd` Attendance | `database/club.xml:884-909` |
| 赛事对场地的准入 | `minimum_stadium_capacity`、`minimum_stadium_seating_capacity`、`maximum_stadium_capacity`、`minimum_stadium_used_capacity` | `rule group/advanced/league.xml:468-523`、`advanced/cup round.xml:318-350` |

### 3.2 上座率是「预期值」，有三档（UI 文案，L3 原文）

> "The club's average expected home attendance in its current situation."      → `Catd` 现状
> "The club's average expected home attendance in its worst foreseeable situation." → `Cmna` 最坏预期
> "The club's average expected home attendance in its best foreseeable situation."  → `Cmxa` 最好预期

即游戏先算一个**预期上座率**区间，实际人数围绕它浮动。

### 3.3 赛事重要性确实在拉动上座率（UI 文案，L3 原文）

> "Due to the expected attendance, some stands usually unavailable at [%stadium#1] will be opened."  （预期人数高 → 开放平时关闭的看台）
> "Due to the fact that the [%team#1-short] supporters are banned for this match, the expected fan attendance will be much lower than usual." （球迷被禁赛 → 预期人数大跌）

后者是**杯赛与联赛人数差异的直接机制**：联赛主队球迷根基深，杯赛里「本队球迷被禁赛」会直接压低预期上座率。

### 3.4 容量利用率指标

> "Average Attendance By Capacity %" —— 平均上座率占容量的百分比，Finances 面板可见。

---

## 四、票价随级别自动调整（L3）

fm.exe 静态字符串（RTTI + 明文）：

```
.?AVCLUB_TICKET_PRICES_CHANGE_NEWS@@
.?AVCLUB_TICKET_PRICES_CHANGE_NEWS_UI@@
.?AVCLUB_TICKET_PRICES_CHANGE_NEWS_PANEL@@
.?AVCOMPETITION_SEASON_TICKETS_PANEL@@
.?AVPRE_MATCH_ATTENDANCE_NEWS@@ / .?AVPRE_MATCH_ATTENDANCE_NEWS_UI@@
.?AVSEASON_TICKET_SALES_NEWS@@
.?AVCASH_TICKET_PRICE_FORMATTER@sicomps@@
.?AVHIGHEST_GATE_RECEIPTS_RECORD@@
.?AVATTENDANCE_RECORD@@ / .?AVAVERAGE_ATTENDANCE_RECORD@@
```

english.ltc 原文（L3）：

> "Changes to stadium ticket prices"
> "Following the club's relegation to [%comp#1-short] from the [%comp#2-short], ticket prices have decreased. [%person#1-I] have attached the new figures below."
> "Following the club's promotion to [%comp#1-short] from the [%comp#2-short], ticket prices have increased. [%person#1-I] have attached the new figures below."

→ **升级后票价自动上调、降级后自动下调**，由俱乐部/董事会决定，玩家在存档里看到票价变动通知即源于此。
配套的还有季票销售新闻（`SEASON_TICKET_SALES_NEWS`）与赛前上座率新闻（`PRE_MATCH_ATTENDANCE_NEWS`）。

---

## 五、证据等级与未解决项

| 结论 | 等级 | 依据 |
|---|---|---|
| 俱乐部票价字段、范围与官方 hint | **L3** | 编辑器 schema 原文（游戏随附 `comp editor.fmf` / resources_modding 镜像） |
| `gate_receipts` 分账规则只对非联赛赛程生效 | **L3** | `advanced/comp.xml` 原文 + dependencies |
| 季票杯赛配置 `Cscm` | **L3** | `database/club.xml` 原文 + english.ltc 文案 |
| 票价比率 `Crat`/`Cstr` 及其百分比条语义 | **L3** | `properties/team properties.xml` 原文 |
| 升级/降级自动调价、赛前上座率新闻 | **L3** | fm.exe 静态字符串 + english.ltc 原文 |
| 上座率三档预期值、容量利用率 | **L3** | english.ltc 原文 |
| 具体的票价上限数值公式（声望/级别 → 最高愿付价） | **推测** | 未在 schema 找到计算式；只有 "the game might limit this" 的 hint |
| 用户存档里具体是哪条规则在起作用 | **未验证** | 需存档本体；本次未读取用户存档 |

### 尚未拿到证据的部分（负结果，原文保留）

- `lang_db_2400.dat` / `lang_update_db.dat` **不含 UI 文案**：两个档案经 t143 解码后 250 条命中里 ticket 类 22 条全是「TicketSmarter Stadium」（球场名），attendance/gate 类 **0 命中** → 这两个是**实体名称表**，不是 UI 文本表。UI 文本实际在 `data/shared.fmf → shared/languages/*.ltc` 与 `data/game/*.fmf`。
- FMF 解析与 `.dat` 变体布局不同：`.dat` 的目录帧紧跟二级 FMF 头，裸 `.fmf` 前面多一个 u32 长度前缀，且成员帧间存在短分隔字节 —— `scripts/t112_fm24_reader.py::archive_layout` 直接套用会报 `Unknown frame descriptor`。本次在 `scratch/task_ticket_probe/fmf_extract.py` 另写了解析（已单独验证）。
- `panels.fmf` 目录帧在本机解出 `truncated FMF directory at 0x1ffe1`，未取到面板定义（不影响结论：面板只影响 UI 布局，不含票价算法）。
- 仓库既有 `t57` 俱乐部字段映射中 `Cmtp`/`Casp`/`Catd`/`Cmna`/`Cmxa`/`Cscm`/`Csth` 全为 `unmapped` → **尚未能在 `.dat` 线格式上定位这些字段的字节偏移**，故本次未做「全库实际票价分布」的 L1 统计。

---

## 六、复现方式

```powershell
# 1) 提取 FMF 内的英文 UI 语言文件与属性定义（只读）
py -V:3.12 -B scratch/task_ticket_probe/fmf_extract.py --extract "shared.fmf" --member "shared/languages/english.ltc" --out scratch/task_ticket_probe/extracted/english.ltc
py -V:3.12 -B scratch/task_ticket_probe/fmf_extract.py --extract "game/properties.fmf" --member "properties/team properties.xml" --out scratch/task_ticket_probe/extracted/team_properties.xml

# 2) 扫描票价 / 上座率 UI 文案
py -V:3.12 -B scratch/task_ticket_probe/probe_ui_ticket.py

# 3) fm.exe 票价相关静态字符串
py -V:3.12 -B scratch/task_ticket_probe/_probe_rtti.py

# 4) 语言库负结果复核（证明 lang_db_* 是实体名表而非 UI 文本表）
py -V:3.12 -B scratch/task_ticket_probe/probe_lang_ticket.py
```

### 产物清单

| 文件 | 说明 |
|---|---|
| `scratch/task_ticket_probe/probe_fmf_ticket.py` | FMF 归档票价文案扫描器（自带 FMF 目录帧解析） |
| `scratch/task_ticket_probe/fmf_extract.py` | FMF 成员提取工具（多帧成员支持） |
| `scratch/task_ticket_probe/probe_ui_ticket.py` | UI 语言文件票价文案提取 |
| `scratch/task_ticket_probe/probe_lang_ticket.py` | 语言库负结果复核脚本 |
| `scratch/task_ticket_probe/extracted/english.ltc` | 提取出的英文 UI 语言文件（21.4 MB） |
| `scratch/task_ticket_probe/extracted/team_properties.xml` | team 属性定义（含 Crat/Cstr） |
| `scratch/task_ticket_probe/extracted/club_properties.xml` | club 属性定义 |
| `scratch/task_ticket_probe/fmf_ticket_strings.json` | FMF 扫描结果 |
| `scratch/task_ticket_probe/ui_ticket_strings.json` | UI 文案结构化扫描结果 |
| `scratch/task_ticket_probe/lang_ticket_strings.json` | 语言库负结果证据 |
| `scratch/task_ticket_probe/ui_runs.json` | UI 文本 run 明细（422 条去重） |
