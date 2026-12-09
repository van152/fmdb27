# .edt / .ddt 明文编辑器数据格式（FM24 2430/2400 官方语料）— 解码报告

任务来源：`prompts/b30_edt_histdt.txt` A 部分。
工具：`scripts/modding_edt.py`（parse / emit / roundtrip / selftest / demo，只读游戏目录，`python -I` 可重跑）。
自检机读结果：`reports/editor_data/edt_selftest.json`；emit 样本：`reports/editor_data/edt_emit_demo/ssds_corner_add_proxy.edt`。

证据等级口径遵循 README（L1/L2/L3/L4）。本文所有等级标注按该口径收紧。

---

## 1. 语料范围（L1 普查）

| db 版本 | `edt/` 目录 | 文件 |
|---|---|---|
| 2300 / 2330 / 2340 | **不存在** | — |
| 2400 | `edt/permanent/` | 12 个（11 .edt + 1 .ddt） |
| 2430 | `edt/permanent/` | 13 个（11 .edt + 2 .ddt，比 2400 多 `japan.ddt`） |

- 本机安装中 `data/database/` 下只有 `db/2400` 与 `db/2430` 含 `edt`；2300/2330/2340 只有 `{ver}_fm/`、`dbc/`、`lnc/`（与 b24 普查一致）。任务书写的 `{2300,2330,2340,2400,2430}/edt` 与实机不符，如实更正。
- 所有文件都在 `edt/permanent/` 子目录下；未发现任何非 `permanent` 的 edt 目录。
- 2400 与 2430 的 11 个同名文件**逐字节相同**（cmp 验证）；版本差异只有新增 `japan.ddt`（1,776 条 `"SET_CLUB_PLAYER"`，UTF-8 BOM）。

## 2. 文法（全部有字节证据，L1）

文件为**行式明文文本**，记录形状：`"COMMAND" "arg1" "arg2" ...`。

### 2.1 编码与行终止

| 特征 | 证据 |
|---|---|
| 行终止 = 单个 `\n`（0 个 CRLF） | 全语料 25 文件扫描（edt_selftest.json） |
| UTF-8 无 BOM（11 文件） | `not_registered.edt` 等原始字节 |
| UTF-8 + `EF BB BF`（stadium_templates.edt、japan.ddt、SI_team_holland.ddt） | 文件头 3 字节 |
| **UTF-16LE + `FF FE`**（transfer_embargo.edt） | 文件头 2 字节；census 魔数 `fffe23002300200054` |

### 2.2 行分类

| 类型 | 语法 | 证据 |
|---|---|---|
| 空行 | 空/纯空白 | 各文件记录间分隔 |
| 注释 | 行首 `#` 起，**整行**有效 | `## Sugar Daddy ##`（标题）、`#  Sugar Daddy parameters:`（文档）、`#Hearts are ID 1573`（无边距） |
| 被注释的记录 | `#"CMD" ...`（即行首为 `#`） | `fake.edt` 前两行 `#"CHANGE_PLAYER_NAME" "xx" "Jan" "" "Jansen"`；transfer_embargo.edt 中 7 条 `#"TRANSFER_EMBARGO"...` |
| 记录 | 非注释非空行 | `"SUGAR_DADDY" "FRONT_END" "Manchester City" "0"` |

- 未观察到**行中注释**（`#` 只在行首截断一行）；token 后的 `#` 属于字符串内容。
- 注释行按原文保留（emitter 不规范化注释）。

### 2.3 Tokenizer（读者/写者核心）

空白（空格 `\x20`、制表 `\t`）分隔 token；token 两类：

1. **带引号**：`"..."`，内部**没有转义机制**（未见 `\"`、`""` 内嵌义的证据）。
2. **裸 token**：不含引号的非空白串。

语料内的边界用例（全部真实字节）：

| 用例 | 文件:行 | 说明 |
|---|---|---|
| 相邻引号 = 两个 token | `fake.edt` 第 3 行 `"1277"\t"Jens""" "Freund"` | `"Jens"` 后紧跟 `""`（空名 token），与同文件第 4 行 `"884970" "Hans-Dieter" "" "Flick"` 的显式空参一致 → **相邻引号串是独立 token** |
| 裸数字 token | `japan.ddt` 全部 1,776 条 `"SET_CLUB_PLAYER" 2000092161\t107339`；`transfer_embargo.edt` 注释里 `"..." ... 17` | 数字可不带引号 |
| 未闭合引号 = 行尾兜底 | `SI_team_holland.ddt` 5 条 `"SET_INTERNATIONAL_PLAYER" "37001813" "Marten de Roon`（缺右引号） | 解析器容忍，串延伸到行尾 |
| 裸 token 后跟孤立引号 | `transfer_embargo.edt` 注释 `... "31/01/2014" 21"` | 尾部 `"` 为未闭合空引号 token |
| 行尾尾随空白 | `sugardaddy.edt` 2 条记录尾有空格 | 对语义无影响 |
| **缺 `#` 的注释残行** | `alliteration_adjectives.edt` 文档第 5 行 `in the in-game Preferences.` | 以裸词开头 → 会被当记录解析（命令 `in`）。官方文件自身也有畸形行；fm.exe 对未知命令宽容（字符串 `'Invalid change type'`，见 §4） |

`modding_edt.py` 的 `tokenize_record()` 按上述规则实现；`""` 合法（空参，`support_staff.edt` 12 条 × `"MALE" ""`）。

### 2.4 记录形状与寻址语义

- 首 token = 命令；第二 token 可为子命令（`"BAN" "DONT_REGISTER" ...`）；其余为参数。
- 参数寻址三种形态（同语料共存）：
  1. **名称匹配**：`"SUGAR_DADDY" "FRONT_END" "Manchester City" "0"`、`"BAN" "DONT_REGISTER" "Pedro León" "Pedro León" "Sánchez Gil" "Getafe C.F., SAD" "02/09/2014"`（名/常名/姓 + 出生俱乐部 + 日期的复合键）；
  2. **纯数字 ID**：`"BAN" "DONT_REGISTER" "" "8153988" "" "1871" "1/1/2015"`（人物 unique id + 国籍/俱乐部 id + 日期）；
  3. **`"ID-Name"` 复合**：`"STARTING_EPPP_CATEGORY" "602-Arse" "1"`（前导整数即 ID，名称为可读缀）。
- 日期格式：`DD/MM/YYYY`，允许单位数（`"1/1/2015"`、`"15/2/2015"`）；`future_chairmen.edt` 文档示例用 `"01.01.1980"`（点分）——注释内示例，非活跃记录。
- 布尔/枚举参数直接用字符串：`"0"/"1"`、`"MALE"/"FEMALE"`、`"FRONT_END"/"BACK_END"/"UNDERWRITER"`。

## 3. official 文件 × 命令清单（L1）

| 文件 | 命令 | 条数（2430） | 说明 |
|---|---|---|---|
| alliteration_adjectives.edt | `POSITIVE_ADJECTIVES`/`NEGATIVE_ADJECTIVES` | 84/39 | 媒体标题用语（含 1 条畸形 `in` 记录） |
| eng_youth_grades.edt | `STARTING_EPPP_CATEGORY` | 93 | 英格兰青训分级，`"ID-Name"` 形态 |
| fake.edt | `CHANGE_PLAYER_NAME` | 2 (+2 注释) | 假名替换 |
| future_chairmen.edt | （0 条，纯注释文档） | 0 | 教程文件：`"BOARD_TAKEOVER"` 用法 |
| not_registered.edt | `BAN` + `DONT_REGISTER` | 6 | 禁止注册（转会禁令） |
| SI_team_holland.ddt | `SET_INTERNATIONAL_PLAYER` | 25 | 国家队人选（含 3 条未闭合引号） |
| japan.ddt | `SET_CLUB_PLAYER` | 1776 | 裸数字 ID 形态 |
| start_in_admin.edt | `START_IN_ADMIN` | 1 | 文档 + 1 条活跃记录 `"START_IN_ADMIN" "136007"`（尾注 CF Puebla de la Franja） |
| sugardaddy.edt | `SUGAR_DADDY` | 14 | 金主类型 FRONT/BACK/UNDERWRITER |
| stadium_templates.edt | `FORCE_STADIUM_TEMPLATE` | 2 | 强制球场模板（UTF-8 BOM） |
| support_staff.edt | `STARTING_SUPPORT_STAFF` | 12 | 开档职员（PLAYER_LIAISON_OFFICER 等） |
| transfer_embargo.edt | （0 条活跃，7 条注释） | 0 | `TRANSFER_EMBARGO(_AGE_RESTRICTION)`、`ATTACHED_PLAYER_EMBARGO` 文档 |
| valid_takeovers_only.edt | `NO_RICH_INDIVIDUAL_TAKEOVER` 等 5 种 | 68 | 国家级收购类型禁用 |

完整统计（含 2400）见 `reports/editor_data/edt_selftest.json`。

## 4. 命令词汇表与加载语义（L3，fm.exe 静态证据）

### 4.1 命令 enum 表

`fm.exe` 的解析器是一段巨型字符串比较链（函数 `0x1423046f0`–`0x14230684f`，`.sdata` 中命令串，比较 helper `0x141930bc0`），命中后写入命令 enum（`mov dword ptr [r14+0x50], imm`）。按字节模式（`48 8D 15` + `41 C7 46 50`）成对提取，**112 个 enum 赋值**全部恢复，区间 `0x142300000`–`0x142350000`：

```
3 FUTURE_TRANSFER … 8 BAN, 9 STADIUM_MOVE, 10 SWAP_TEAMS, 11 BOOST_TEAM,
12 RETAIN_PLAYERS, 13 CANNOT_FLY, 14 RETIRED_SQUAD_NUMBER, 15 RETAIN_NATION_PLAYERS,
16 STADIUM_CHANGE_FOR_COMP, 17 TRANSFER_EMBARGO, 18 TRANSFER_EMBARGO_AGE_RESTRICTION,
19 START_IN_ADMIN, 20/21/97/98 FUTURE_REGEN 家族, 22 BOARD_TAKEOVER,
23-27 NO_*_TAKEOVER ×5, 28 STADIUM_CAPACITY_CHANGE, 29 NAME_CHANGE, 30 GENDER_CHANGE,
31 FAKE_NATIONAL_TEAM, 32 CHANGE_PLAYER_NAME, 33/34 LONG/SHORT_NAME_CHANGE,
35 COLOUR_CHANGE, 36 AVERAGE_POINTS_1/2/3, 37 WEIGHTING, 38 POTENTIAL_TARGET,
39 MANAGER_PLAYER_PREFERENCE, 40 JOB_WEIGHTING, 41 MATCH_BAN, 42 RANDOMISE_TEAM,
43 SET_INTERNATIONAL_PLAYER, 44 PLAY_COMPETITION, 45 STADIUM_CHANGE_FOR_MATCH,
47 DRAFT_TRANSFER, 49/50 POSITIVE/NEGATIVE_ADJECTIVES, 51 NEW_CLUB_LINK,
52 CLUB_CUP_YEAR_POINTS, 53 STADIUM_CHANGE_FOR_COMP_AND_YEAR/BETWEEN_DATES,
54 STADIUM_MOVE_WITH_TEMP_STADIUM, 55 DEBUG_MODE, 56 DISABLE_PLAYER_PICS,
57 SUMMED_POINTS_1, 58-60 MLS_* , 61 OTHER_DIVISION_LAST_POSITION,
62 STADIUM_MOVE(RENT), 63 LIKELY_PRE_SEASON_FRIENDLY, 64 POST_COMPETITION_VACATION,
65/81/53 STADIUM_CHANGE_FOR_* 组合, 66 PLAY_BEHIND_CLOSED_DOORS,
67 STADIUM_CHANGE_FOR_MATCH_BETWEEN_DATES, 68 STARTING_PLAYER_UNHAPPINESS,
69 STARTING_EPPP_CATEGORY, 70/71 PERSON_*_NAME_END_CHANGE,
72 SPECIAL_SEASON_TICKET_PRICE, 73 STADIUM_MOVE_LIKELIHOOD, 74 OTHER_NATION_CAPS,
75 FFP_STARTING_AMOUNT_TO_INCLUDE, 76/77/118 3/6/ALT_3LETTER_NAME_CHANGE,
78 FFP_EMBARGO, 79 ATTACHED_PLAYER_EMBARGO, 80 BLOCKED_NAME,
82 FORCE_STADIUM_TEMPLATE, 83 FFP_CONTINENTAL_FINE, 84 FFP_BOARD_TAKEOVER,
85 PLAYER_ON_LOAN_WITH_SPECIAL_CONTRACT_TYPE, 86 FAMOUS_SQUAD_NUMBER,
87/88/89 TRAINING/YOUTH/RESERVE_STADIUM_CHANGE, 90 MLS_TARGETED_ALLOCATION_MONEY,
91 BLOCKED_TEAM_NAME, 92/95 FANTASY_DRAFT_MANAGER(_HAIR), 93/94/96/115 ITALIAN_SERIE_A_*,
99 STARTING_SUPPORT_STAFF, 100 SWEAR_WORD, 101 CRT_DEFAULT_TEAM_TO_MANAGER,
102 SAVED_TEAM_FROM_RELEGATION, 103 NATION_COMPETITION_REPUTATION_OVERRIDE,
104 PLAYING_TIME, 105 PLAYING_HISTORY, 106/107/113 *_GENDER_CHANGE, 108 DELETE_PERSON,
109 CONTINENTAL_NAME_CHANGE, 110 PLATFORM, 114 ESC_PLAYER_INFO,
116 ROLL_BACK_TRANSFERS_TO_DATE, 117 SET_CLUB_PLAYER
```

完整 enum→命令表（机器可读）内置于 `scripts/modding_edt.py` 的 `FM_EXE_COMMAND_ENUM`。另有 `FUTURE_BOARD_TAKEOVER`、`RETIRED_PERSON_NAME_STRINGS`、`STARTING_PERSON_HISTORY`、`FAN_BAN`、`ALTERNATIVE_STADIUM`、`SPECIAL_SEASON_TICKET_PRICE_INFO`、`STADIUM`、`TRANSFER`、`PRESS_OFFICER`/`PLAYER_LIAISON_OFFICER`（STARTING_SUPPORT_STAFF 子枚举）等字符串在命令表尾部（`0x5a56bf9`–`0x5a56c94`），未入上面的主 enum 链（属于另一层调度）。

官方 shipped 文件只用到词汇表的约 14 个命令——**词汇表远大于语料**，即官方默认不开启这些命令，但格式支持全部 enum 命令。

### 4.2 何时被加载（fm.exe）

- 数据库装载阶段的字符串表（`.sdata` `0x5a583c0` 起，含源路径 `..\..\code\database.cpp`）：`load_person_table`, `create_basic_comps`, `current_db_language`, `womens_football_enabled`, **`edt errors`**, `RECOMMENDED_RULE_GROUPS_LOG`, **`lnc`**, `person pictures`, **`database_changes`**, `flag`, **`pl_hist`**, **`non_pl_hist`**, `apply_database_change`, `download_dbc_files`…
  → .edt 是**新开档数据库装载**的一等阶段（`edt`/`edt errors`），与 `lnc`、`dbc`、`pl_hist/non_pl_hist`（tadc 历史库，见 HIST_DT.md）、`database_changes`（编辑器 db_changes 落库）并列。
- 文件选择/勾选面板：字符串 `'game/preferences extra files panel'`（`0x57c7fb3`，VA 0x1457c8bb3）旁并列 `'.edt'`、`'SI_'`、`'.ddt'` → 偏好设置的 "Extra Files" 面板按扩展名 `.edt`/`.ddt`（`SI_` 前缀）枚举这些文件。
- 各 shipped 文件头注释自述（L1 文本）："Please ensure the 'future_chairmen' box is ticked in the 'Extra Files' section of Preferences. **You must then start a new game** for these changes to take effect." → **开档生效、存量存档不受影响**。
- editor.exe 也带同一命令名表（`CHANGE_PLAYER_NAME`/`STADIUM_CAPACITY_CHANGE` 等在 editor.exe `0x192f9fc` 一带出现）与 SET_CLUB_PLAYER 校验文案（`0x18e169b`：`Set club player: player [%person#1] ... is not set set to be at this club in the edt`），说明编辑器侧同样消费/校验该格式（联动校验）。

### 4.3 `permanent` 目录语义

- 数据库树内三类扩展目录：`dbc/permanent`（b24 已解：永久编译 DBC）、`lnc/{all,greek,platform}`（语言/平台覆盖）、`edt/permanent`。
- 本机语料中 edt 只有 `permanent` 一个子目录；`dbc` 有 `permanent` 与（2430）`current_extraction`。命名与 DBC 家族对齐：`permanent` = **不随语言/平台变化、开档必载**的基线；对照 `lnc/` 按语言/平台分支。fm.exe 没有出现 `edt/` 非 permanent 变体的路径证据（`edt/permanent` 字面串 0 命中——路径多半由 `"edt"` 目录串 + 子目录枚举动态拼接，`0x1b835b15` 的独立 `'edt'` 串是路径段证据）。结论按证据边界表述：**permanent 子目录为本机唯一观测形态，语义与 dbc/permanent 同型（开档必载基线），无官方反例**。

## 5. 与 4cc 词表 / schema 3,009 字段的对齐（如实报告）

- **直接对齐数：0**。.edt 命令集与 schema 的 4cc 字段码（`Ssds`/`capc`/`indx`…，property=四字符码大端，见 PROPERTY_MAP.md）是**两个独立层**：.edt 命令是 fm.exe 内部 enum（§4.1），不是 4cc；3009 个 schema 字段码与 112 个 edt 命令名无一字面重合（grep 验证）。
- **语义重叠（不是字段对齐）**：

| .edt 命令 | 最近似 db_changes 语义 |
|---|---|
| `STADIUM_CAPACITY_CHANGE` | stadium 行 / `Ssds` 槽位的 `capc`（**只有整场容量，无槽位维度**） |
| `NAME_CHANGE` 家族（SHORT/LONG/3/6LETTER…） | competition/club 名称字段（NANA/SNAM/LNAM 一类） |
| `COLOUR_CHANGE` | kit/club 颜色字段 |
| `STARTING_EPPP_CATEGORY` | club 青训类别字段 |
| `FORCE_STADIUM_TEMPLATE` | 球场模板选择（编辑器 stadium.xml 模板机制） |
| `SET_CLUB_PLAYER`/`SET_INTERNATIONAL_PLAYER` | 人物-俱乐部关系行（people/club 关联） |

- 结论：**.edt 不是 schema 字段级更新格式**，而是"开档剧本命令"层。我们的 db_changes 写入器（AFE/DBC）与 .edt 写入器互不替代。

## 6. emit 可行性结论（关键问题）

**问题：能否把变更导出为 .edt？**

- **文法级：可行**（L1）。`scripts/modding_edt.py` 已实现 parse/emit/roundtrip：
  - 无损复读 **25/25 文件逐字节相等**（2400+2430 全部 13 文件 × 2 版本，含 UTF-16LE、BOM、畸形行原样保留）；
  - 规范化 emit 再解析 **25/25 结构等值**，其中 16/25 规范化字节也逐位相等（不等者全部因语料自带怪形态：tab 分隔的 japan.ddt、相邻引号 fake.edt、未闭合引号 SI_team_holland.ddt、尾随空白 sugardaddy.edt、畸形残行 alliteration_adjectives.edt——这些文件 canonical 化后语义不变）。
- **语义级：batch_corner_stands 的 1 条 Ssds 更新不可如实导出**（L3+外部文档佐证）。Ssds 目标是**槽位级**（indx=7 / exis / seat / capc 600），而 fm.exe 的 112 条命令里没有任何按槽位寻址球场的命令；最接近的 `STADIUM_CAPACITY_CHANGE` 是**整场容量 + 生效日期**（社区文档佐证：`"STADIUM_CAPACITY_CHANGE" "Stadium Name" "DD/MM/YYYY" Capacity`）。槽位维度数据必然丢失。
- **交付的样本**：`reports/editor_data/edt_emit_demo/ssds_corner_add_proxy.edt` = 意图注释块 + 1 条 `STADIUM_CAPACITY_CHANGE "23318212" "01/07/2024" "600"` 近似记录（ID 形态寻址，语料证明 ID/名称/ID-Name 三态皆可），**明确标注为近似而非等价**；读侧自解析回环通过（demo.self_parse_ok=true）。
- **游戏是否接受 = L4 = 0**：该 demo 文件从未被 fm.exe 加载（且按 verdict 本就不应作为 Ssds 替代发布）。若未来要发纯文本 mod，正确路径是**本就支持 .edt 的意图**（改名/禁赛/金主/青训分级等 112 条命令覆盖的场景）。

### 对 mod 发布的实际意义

- .edt 的优势（可 diff、可进版本控制、无需加密/容器）只对**命令层意图**有效；对**字段层意图**（Ssds 槽位、allow_add=false 的插入等）仍必须走 AFE/db_changes（现有 `modding_editor_fmf_write.py` + `modding_encode_dbc.py` 链）。
- .edt 与 db_changes 可以共存发布：.edt 管剧本层，编辑器 .fmf 管字段层；两者在新开档时由不同阶段（`edt` vs `database_changes`/`apply_database_change`）分别消费。

## 7. 遗留项

1. `STADIUM_CAPACITY_CHANGE` 等命令的**参数级**签名只确认了来源（命令串 + 外部文档），fm.exe handler 逐参数语义未逐条反编译（本轮 decompile 的 `0x144d29fc0` 证明是无关加权函数；命令 handler 的分发消费点未定位）。
2. 相邻引号（`"Jens"""`）的官方解析器行为是从语料形状**推断**的（与同文件显式 `""` 一致）；fm.exe tokenizer helper（`0x141937340`，UTF-8 aware find-codepoint）已定位但未逐指令重建整个分词循环。
3. `alliteration_adjectives.edt` 的畸形残行（缺 `#`）在 fm.exe 中的实际处置（忽略 or 报错）未验证。
4. 全部 112 条命令的**参数文档**未穷举（shipped 语料 + 注释覆盖 ~20 条）；如需全命令 emit 支持需补齐。
5. L4 实测（fm.exe 加载自产 .edt）= 0 项，遵循工作区口径如实登记。

## 8. 重跑

```powershell
python -I D:\tmp\fm24\scripts\modding_edt.py --stats --selftest --emit-demo --output D:\tmp\fm24\reports\editor_data\edt_selftest.json
```
