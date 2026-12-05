# FM27 vs FM24 全景结构与数据差异图谱

> 本图谱是 2026-11-28 的版本对照快照。后续 W7–W11 增加了数据层、Unity/IL2CPP 和工具整合结果，见[项目导览](W7_W11_PROGRESS.md)与[综合研究状态](FM27_RESEARCH_STATUS_2026-12-05.md)；新增研究未自动改写本报告的原始样本统计。

> 生成脚本：`scripts/w3_09_fm27_vs_fm24_atlas.py`。证据口径：**L1 字节闭合 + L2 跨版本对照 + L3 静态反汇编**；**L4=0**（未做真机完整加载）。所有外部目录严格只读，未启动 `editor.exe` / `fm.exe`。
> FM27 = `2700_fm`，DB 版本 `0x0FA0` = 4000；FM24 = `2400_fm`，容器版本 `0x0DF1` = 3569。FM27 语言成员版本 `0x0EA9`；FM24 `lang_db_2400` 成员版本 `0x0DEF` / `lang_update_db` `0x0DF1`。缺失的 FM24 指标按兼容性约定写 `N/A`，未作任何外推。

## 0. 一页总览

- 13 个 `.dat`：FM27 **389,257,858 B**（389.26 MB）vs FM24 **328,388,522 B**（328.39 MB），净增 **60,869,336 B**（约 18.53% / 精确 0.185358）。
- 79 张编号表：59 server + 20 client；65 张相对 FM24 有变化，63 张行数变化，4 张定长 stride 变化。
- 语言库：22 → 25 语种，800 成员（25 语种 × 16 表 × 2 档），6,411,068 行 / 12,577,229 字符串，800/800 `diff=0`。
- 历史库：9,245,944 行（FM24 7,728,246），`pl_hist_id` / `non_pl_hist_id` 升级为 `tadc` Seekable Zstd，FM27 六个历史档全部 block-lossless + file-exact。
- 人物库：`basic_people_db` 658,011 → 701,095 行（+43,084，+6.55%）。
- 4CC 字段：354 新增 + 2 类型变更 + 56 移除 = 412 项；Wire Join 从 12,498/12,930（96.66%）闭合到 12,930/12,930（100% 全账本 resolved，其中字面 4CC 匹配仍是 96.66%）。
- `summary.dat`：5,717,172 B，FM27 已字段级解析（`diff=0`）；FM24 字段解析率 0.00%。

## 1. 容器与压缩格式演进

FM27 `tad.` 头从 FM24 的 **8 B** 扩为 **12 B**：`03 01 74 61 64 2e` + `u16 0x0FA0` (4000) + `a9 0e 09 00`。紧随其后为 FMF magic `0201666d662e080000` 或 Zstd magic `28b52ffd`。Game 与 Editor 两目录的 13 档逐字节一致。

### 1.1 13 档体积与成员数

| FM27 档案 | FM27 B | 容器 | FM27 成员 | FM24 对照档 | FM24 B | Δ% |
|---|---|---|---|---|---|---|
| server_db.dat | 68,764,863 | fmf | 77 | server_db | 57,508,270 | 19.57% |
| client_db.dat | 15,995,917 | fmf | 31 | client_db | 13,113,803 | 21.98% |
| people_db.dat | 76,492,617 | zstd | N/A | people_db | 67,502,767 | 13.32% |
| basic_people_db.dat | 12,541,437 | zstd | N/A | basic_people_db | 12,934,775 | -3.04% |
| lang_db.dat | 90,962,133 | fmf | 400 | lang_update_db + lang_db_2400 | 73,744,622 | 23.35% |
| lang_db_general.dat | 268,919 | fmf | 400 | （含于上项） | N/A | N/A |
| summary.dat | 5,717,172 | custom | N/A | summary | 1,648,018 | 246.91% |
| pl_hist_dt.dat | 74,658,725 | seekable_zstd | N/A | pl_hist_dt | 56,996,116 | 30.99% |
| pl_hist_id.dat | 2,573,767 | seekable_zstd | N/A | pl_hist_id | 4,124,656 | -37.60% |
| pl_hist_index.dat | 3,840,647 | zstd | N/A | pl_hist_index | 3,081,975 | 24.62% |
| non_pl_hist_dt.dat | 31,398,008 | seekable_zstd | N/A | non_pl_hist_dt | 27,607,915 | 13.73% |
| non_pl_hist_id.dat | 1,870,301 | seekable_zstd | N/A | non_pl_hist_id | 5,972,352 | -68.68% |
| non_pl_hist_index.dat | 4,173,352 | zstd | N/A | non_pl_hist_index | 4,153,253 | 0.48% |

语言库两档合并对比：FM24 `lang_update_db` + `lang_db_2400` = 76,065,622 B（704 成员）→ FM27 `lang_db` + `lang_db_general` = 91,231,052 B（800 成员）。`lang_db_general` 是新增独立档，不单独与 FM24 比。

### 1.2 关键格式变化

- `pl_hist_id.dat` / `non_pl_hist_id.dat`：FM24 为未压缩 `tad.`；FM27 为 `03 01 tadc <tag u16>` + 4096 B Zstd 帧 + `0x184D2A5E` seek table，footer magic `0x8F92EAB1`。
- `lang_db*`：FM27 Zstd `level=16` 流式帧（带 checksum/content_size），成员版本 `0x0EA9`；FM24 成员版本 `lang_db_2400 = 0x0DEF`、`lang_update_db = 0x0DF1`。
- `pl_hist_dt` / `non_pl_hist_dt` 两代均为 `tadc` Seekable Zstd；FM27 将 ID 档也纳入该格式。
- `summary.dat` 仍为自定义壳（FM27 头版本 3），不是 FMF。

## 2. `editor.exe` 引擎架构演进

- 表工厂 `0x1406fcab0`（FM24 对应 `0x140F49530`），跳转表 `0x141cf1f30`，共 **74 个 case / 61 个 dedicated 类**（mapped 63 + default 11）。
- RTTI：266 类，244 类带虚表，276 个虚表；归档读取主槽 `17`（调用点 `0x1406e5374`），相对 FM24 的 `slot[19]` 整体偏移 **-2**；`slot[2]` 合并 get+set 属性处理器。
- 与 `game_plugin.dll`：`DATABASE_TABLE` RTTI **61/61**，完全一致表 61 个，editor-only/plugin-only 均 0；`DATABASE_SUMMARY` 单例两侧均存在。结论：L3 部分同源：DATABASE_TABLE RTTI 表集合完全一致; DATABASE_SUMMARY 单例 RTTI 两侧均存在。（精确 slot17 等价 held（未在 game_plugin.dll 定位同名符号；vtable 调用习语计数见上文，精确等价需进一步机器码比对））。
- EXT-2 静态规模：422 个 `.?AV…@db@@` 类（+RGB = 425 个 vtable 条目），1308 个反编译函数，2074 个 distinct 4CC / 2895 条 resolved 映射。

## 3. 79 张编号表：规模与步长

分类：`fixed_exact` 47、`variable` 28、`empty` 4；FM27 编号表总行数 **3,301,147**。
其中 server 59 表 / 3,069,925 行 / 50 表变化；client 20 表 / 231,222 行 / 15 表变化。

### 3.1 4 张定长表 stride 变化

| 库 | 表号 | 实体 | FM24 stride | FM27 stride | Δ | 行数 |
|---|---|---|---|---|---|---|
| client | 19 | REGION | 45 | 77 | 32 | 28 → 28 |
| server | 6 | INJURY | 40 | 48 | 8 | 115 → 136 |
| server | 19 | REGION | 46 | 79 | 33 | 28 → 28 |
| server | 29 | STARTING_LOAN | 51 | 79 | 28 | 13,278 → 11,796 |

### 3.2 Top 15 增长

| # | 库 | 表号 | 实体 | FM24 | FM27 | Δ | Δ% |
|---|---|---|---|---|---|---|---|
| 1 | server | 49 | STARTING_PERSON_HISTORY | 792,149 | 1,038,650 | +246,501 | 31.12% |
| 2 | server | 37 | STARTING_TEAM_LEAGUE_HISTORY | 465,712 | 558,864 | +93,152 | 20.00% |
| 3 | server | 30 | STARTING_INJURY | 72,473 | 104,712 | +32,239 | 44.48% |
| 4 | server | 26 | COMP_HISTORY_RECORD | 90,128 | 111,809 | +21,681 | 24.06% |
| 5 | server | 24 | NATIONAL_TEAM | 84,507 | 100,930 | +16,423 | 19.43% |
| 6 | client | 3 | CLUB | 84,259 | 100,432 | +16,173 | 19.19% |
| 7 | server | 3 | CLUB | 84,259 | 100,432 | +16,173 | 19.19% |
| 8 | server | 45 | STARTING_RECORD | 84,477 | 99,066 | +14,589 | 17.27% |
| 9 | server | 12 | STARTING_AWARD_HISTORY | 28,597 | 33,608 | +5,011 | 17.52% |
| 10 | server | 62 | STARTING_RESERVE_TEAM | 37,214 | 41,414 | +4,200 | 11.29% |
| 11 | client | 21 | STADIUM | 48,413 | 52,406 | +3,993 | 8.25% |
| 12 | server | 21 | STADIUM | 48,413 | 52,406 | +3,993 | 8.25% |
| 13 | server | 70 | STARTING_VISION_OBJECTIVE | 10,075 | 13,408 | +3,333 | 33.08% |
| 14 | server | 33 | STARTING_CLUB_DEBT | 32,409 | 35,522 | +3,113 | 9.61% |
| 15 | client | 2 | CITY | 56,293 | 58,475 | +2,182 | 3.88% |

### 3.3 Top 10 缩减

| # | 库 | 表号 | 实体 | FM24 | FM27 | Δ | Δ% |
|---|---|---|---|---|---|---|---|
| 1 | server | 71 | STARTING_PAST_TRANSFER | 616,665 | 581,205 | -35,460 | -5.75% |
| 2 | server | 31 | STARTING_CONFIDENCE | 37,283 | 27,632 | -9,651 | -25.89% |
| 3 | server | 38 | STARTING_BAN | 5,241 | 3,577 | -1,664 | -31.75% |
| 4 | server | 29 | STARTING_LOAN | 13,278 | 11,796 | -1,482 | -11.16% |
| 5 | server | 32 | STARTING_FUTURE_TRANSFER | 315 | 144 | -171 | -54.29% |
| 6 | server | 67 | STARTING_NEWGEN_PARAMETER | 6,826 | 6,767 | -59 | -0.86% |
| 7 | client | 7 | MEDIA_SOURCE | 208 | 180 | -28 | -13.46% |
| 8 | server | 7 | MEDIA_SOURCE | 208 | 180 | -28 | -13.46% |
| 9 | server | 51 | STARTING_MLS_GENERAL_ALLOCATION_MONEY | 59 | 31 | -28 | -47.46% |
| 10 | server | 61 | STARTING_ITALIAN_SERIE_A_CLUB_THAT_FREED_UP_NON_EU_SLOT | 16 | 0 | -16 | -100.00% |

### 3.4 `table_9` NTC 拆分

| 库 | FM24 行 | FM27 行 | FM24 stride | FM27 stride | FM27 分类 |
|---|---|---|---|---|---|
| client | 251 | 502 | 58 | None | variable |
| server | 251 | 502 | 383 | None | variable |

251 → 502 行不是单纯扩容，而是每个国家一套男足容器 + 一套女足容器：男足 UID 沿用国家 ID，女足 UID 落在 `>= 2,000,000,000` 段。

具名绑定基线：79/79 表、44 条原 FK 边；2,043 个语法路径中 579 named / 389 ambiguous / 1075 held，字节链 `diff=0`。

## 4. 女足数据结构专题

- Schema：FM27 有 33 个实体 XML（FM24 32），新增 `national team container.xml`。`nation.xml` **63** 字段 + NTC **377** 字段；`entity_move_summary` 记录 nation → NTC 迁移 **353** 字段。nation.xml 63 + NTC 377 是 FM27 拆分后两文件口径；353 是字段跨 XML 移动统计口径，两者不可互换。
- `server/9` = 502 行 = 251 男足 + 251 女足；`summary.dat` 双容器链接 251/251，性别子记录 497 条。
- `lang_db` table 3 布局：FM24 `SBSBSSSBSVH` → FM27 `SBSBSSSBSVBHS`；FM24 布局在 25/25 被测成员失败，FM27 布局 50/50 闭合。
- 新槽 10 `B` 女队标志（**L2/held**）：英语成员 8,212 行为 1，其中 8,013 行 DBID ≥ 2e9；`lang_db_general` 394 行中 184 行为 1；与简体中文交叉：`B=1` 中 524 行含「女」，`B=0` 的 92,220 行仅 36 行含「女」。统计相关而非反汇编确证，不写成硬语义。
- 槽 11 `H` 国家序号：非 `0xffff` 2,464,675 个值全在 0..249；槽 12 `S` 简短名仅 2,418 行非空（0.05%）。

代表样本（`showcase_entities.json`，男女同名俱乐部同国家/不同联赛）：

| 俱乐部 | UID | 国家 | 联赛 | 联赛 UID | 主场 |
|---|---|---|---|---|---|
| Example Club A | `<uid_a>` | Example Nation A | Example Competition A | `<comp_uid_a>` | Example Stadium A |
| Example Club B | `<uid_b>` | Example Nation A | Example Competition A | `<comp_uid_a>` | Example Stadium B |
| Example Club C | `<uid_c>` | Example Nation B | Example Competition B | `<comp_uid_b>` | Example Stadium C |

| 国家 | 国家 UID | 男足 NTC UID | 女足 NTC UID |
|---|---|---|---|
| Example Nation A | `<nation_uid_a>` | `<men_ntc_uid_a>` | `<women_ntc_uid_a>` |
| Example Nation B | `<nation_uid_b>` | `<men_ntc_uid_b>` | `<women_ntc_uid_b>` |

成立年 `Cyfn` 只在 `+216` 子对象上定位，wire 字段未验证，样本 `year_founded = null`，保持 held。

## 5. 4CC 字段与枚举演进

字段总账：同码同型 2,951、类型变更 2、新增 354、删除 56、低置信 rename 候选 5。EXT-2 的 412 项差异 100% 定级：

| verdict | 条数 |
|---|---|
| rule_or_format_only | 169 |
| not_in_editor | 137 |
| removed_verified | 56 |
| persisted | 25 |
| people_db_computed | 13 |
| computed_or_ui | 11 |
| people_db | 1 |

新增字段按已解析实体类 Top：

| 实体类 | 新增数 |
|---|---|
| CLUB | 15 |
| HUMAN_NON_PLAYER | 13 |
| PLAYER | 6 |
| COMP | 4 |
| INJURY | 2 |
| AWARD_BONUS_INFO | 2 |
| PLAYER_BUY_BACK_INFO | 2 |
| AWARD | 1 |
| CONTINENT | 1 |
| LOCAL_REGION | 1 |
| STARTING_LOAN | 1 |
| ACTUAL_PLAYER_AND_NON_PLAYER | 1 |

类型变更：

| 4CC | 类 | 变化 | mem_off | cite |
|---|---|---|---|---|
| Nfrp | NATION | integer -> real | 0x274 | 0x140adcea0:3326 |
| lpnd | None | string -> date (not in editor) | N/A | N/A |

枚举：共同枚举表 284，FM27-only 40，FM24-only 20，ambiguous table id 61；15 个硬枚举中 5 个提取到二进制 int 映射，10 个仅确证运行时注册。

| 硬枚举 4CC | L3 int 值 |
|---|---|
| afms | 2 |
| dfms | 3 |
| foms | 0 |
| pfms | 0 |
| sfms | 1 |

Wire Join：EXT-2 基线 12,498/12,930=96.66%；EXT-3 补齐 432 条未匹配读取（36 个表/偏移簇、31 个 caller VA），最终 **12,930/12,930 = 100.00% 全账本 resolved**；注意字面 4CC 匹配率仍是 96.66%，差额为带负证据的内部持久槽注释，不是凭空命名。

大三主表 279 soft 终局：closed_mem_off 28 + closed_subobj 4 + confirmed_computed_or_ui 43 + delegated_or_empty 204 = 279，ambiguous 0。

| 实体 | db 码 | EXT-3 闭合总数 | 净覆盖率 |
|---|---|---|---|
| club | 453 | 216 | 47.68% |
| nation | 36 | 16 | 44.44% |
| national_team_container | 205 | 137 | 66.83% |
| comp | 266 | 121 | 45.49% |

## 6. 语言库 / 历史库 / 人物库 / summary.dat

### 6.1 语言库：22 → 25 语种

- FM27 成员 800（2 档 × 25 语种 × 16 表），记录 6,411,068、字符串 12,577,229、空串 13,084,095、变体串 115,738；800/800 `diff=0` 且 byte-exact，容器重建 exact。
- FM24 成员 704，704/704 `diff=0`、byte-exact=True。
- 新增/拆分语种 ID：58, 78, 1000002, 1000003, 1000004（泰语、印尼语、简繁中文拆分、美式英语）。
- 记录数最多的 5 个语种（按 `lang_db`）：

| 语种 ID | 标签 | 记录数 | 字符串数 |
|---|---|---|---|
| 1000002 | Chinese Simple | 827,414 | 1,758,539 |
| 1000003 | Chinese Traditional | 260,758 | 511,248 |
| 12 | Greek | 253,739 | 531,987 |
| 17 | Korean | 232,545 | 445,854 |
| 7 | Dutch | 229,787 | 431,932 |

### 6.2 历史库

| 指标 | FM27 | FM24 | Δ% |
|---|---|---|---|
| 总历史行 | 9,245,944 | 7,728,246 | 19.64% |
| 球员历史行 | 5,718,899 | 4,515,803 | N/A |
| 非球员历史行 | 3,527,045 | 3,212,443 | N/A |

- 两组索引/行链明细：

| 数据集 | index 记录 | id 对 | dt 行 | closure diff | 行/UID 均值 | chain closed |
|---|---|---|---|---|---|---|
| pl_hist | 646,036 | 646,036 | 5,718,899 | 0 | 8.852 | True |
| non_pl_hist | 746,641 | 739,120 | 3,527,045 | 0 | 4.772 | True |

`pl_hist` dt stride 44、`non_pl_hist` dt stride 24；closure diff [0, 0]，chain closed [True, True]。
- 回写：FM27 overall block-lossless=True、file-exact=True；FM24 block-lossless=True、file-exact=False（FM24 重压缩后 SHA 不同，不能写作 exact）。

### 6.3 人物库

- `basic_people_db`：FM27 **701,095** 行 vs FM24 **658,011** 行，+43,084（6.55%）。
- 类型与 wire 宽度直方图：

| 维度 | 取值 | 行数 |
|---|---|---|
| type | 1 | 171,034 |
| type | 2 | 517,459 |
| type | 3 | 4,041 |
| type | 4 | 6,917 |
| type | 5 | 1,644 |
| type | 6 | 0 |
| width | 84 | 692,534 |
| width | 34 | 6,917 |
| width | 22 | 1,644 |

payload SHA-256 `67595fb9c254cb75aa50d9ca72929a64129613ddbd87fcaea7e4c8fb4c04c13c`；FM24 原生 payload SHA-256 `21686a985e32ebaf8ced73478058e69720be061d08be499be89e4d441f0f2fbd`。
- 701,095/658,011 为 basic_people_db 行数；people_db.dat 仅容器级体量，不做行级推断。 FM24 类型/宽度直方图未在已验收 JSON 中逐项落盘，标 N/A。

### 6.4 `summary.dat`

- FM27：5,717,172 B，version 3，`diff=0`，SHA-256 `b58640737e781146e8f104acb6472522b66a2310838ce38aaa13b5b7c2d6a841`；L3 字段级可读（field_schema 13 类 + 22 种记录计数）。
- FM24：1,648,018 B，字段解析率 0.00%（docs/BASELINE.md: summary.dat 字段 0%（b51 逐槽穷尽负结果））。
- 交叉核对：club UID 96170/96170、city UID 55180/55180、player summary 40985/52719（distinct 30837）；国家字段 +156 与 `server/10 0/39` 相等 248/251，语义 population-like; exact accessor/meaning held。

## 7. 证据等级与边界

| 结论 | 等级 | 边界说明 |
|---|---|---|
| 13 档字节闭合、79 表行链、历史/语言/人物重建 | L1 | `diff=0`，不靠启发式跳字节 |
| FM24 对照、语言 B10 女队标志、国家字段 +156 | L2 | 跨版本/跨档统计相关，B10 标 held |
| 工厂/RTTI/槽位/4CC/硬枚举/summary 字段 | L3 | `editor.exe` 静态反汇编，注明精确 VA |
| 真机完整加载 | L4 | **L4=0**，未启动进程，未伪称 |

本报告不修改 `<configured drive>\`、`<FM27_FM24_DB_DIR>`、`<FM27_EXTERNAL_DIR>/schema` 任何一个字节；不触碰其他并行输出目录；全部数字由上游 JSON 重算，可用 `--selftest` 复核。
