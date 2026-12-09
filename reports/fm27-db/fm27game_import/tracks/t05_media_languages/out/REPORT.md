# T05 深度报告 — FM27 媒体/对话树、隐藏设定、筛选器与多语言大包

## 0. 范围、边界与验证基线

- 工作区：`<fm27game>`；源数据 `<steam-lib>\steamapps\common\Football Manager 27\data\game_simulation\` **全程只读**。
- 工具：`lib/afe_codec.py` 的 `Archive(data)` 与 `w2_02_containers.py` 的 `decompress_region` / `parse_directory_tree`（纯离线静态解析，未运行游戏、未触碰反作弊）。
- Python：`py -V:3.12 -B scripts/t05_verify.py --build` / `--selftest`。
- **文件级校验**：`media.fmf`、`achievements.fmf`、`filters.fmf`、`settings.fmf`、`languages.fmf` 五个档案均完成解析；前四个满足 `Archive(data).build() == data` 字节级往返。`languages.fmf` 因成员采用**多帧 zstd**，`Archive()` 会在首帧后判定"多余字节"而拒绝，故按 FMF 容器格式手工解析 TOC + 逐帧解压（见 §5）。
- 全部结论由 `scripts/t05_verify.py` 重新计算并与三份 JSON 产物交叉校验；`--selftest` 输出 `T05 selftest OK: 6/6 archives verified, 3/3 JSON products consistent, RC=0`。

> 术语校正：任务描述称 `media.fmf` 为"651 个 XML"。实测 **651 个成员中 515 个 `.xml`、132 个 `.txt`、2 个 `.jsb`、2 个 `.sit`**；`515` 个 XML 全部通过 `ac.xml()` 解析。本报告与产物以实测为准。

## 1. `media.fmf` — 651 文件全量解析与逻辑图谱

### 1.1 规模与分类（证据：`media_logic_catalog.json` → `members` / `categories` / `member_extensions`）

| 一级目录 | 文件数 | 扩展名构成 |
|---|---:|---|
| `interaction`（对话/互动） | 256 | 全部 XML |
| `networks`（媒体网络） | 135 | 1 XML + 132 TXT + 2 SIT |
| `narratives`（叙事） | 112 | 全部 XML |
| `press conferences`（发布会） | 61 | 全部 XML |
| `interaction follow ons`（后续追问） | 55 | 全部 XML |
| `backroom advice`（助教建议） | 19 | 全部 XML |
| `alternative answers`（替代回答） | 5 | 全部 XML |
| `dynamic timeline`（动态时间线） | 2 | 全部 XML |
| `interaction appended comments` / `lookups` / `portal` | 各 2 | 后两者为 `.jsb`/`.xml` |

- 源档案 3,959,840 字节；成员 sha256 与逐文件 `kind`/`size` 已写入 `files[]`。
- XML 节点规模：182,162 个 `integer`、92,463 个 `record`、82,777 个 `translation`、54,624 个 `list`、19,092 个 `boolean`。
- **条件规则载体**：`rule` 列表出现 5,494 次、`rulf` 1,248 次、`timeline_event_conditions` 26 次；`alt_answer` 替代回答通过 `pcaa` 列表 + `ccon` 整数（如 `media/alternative answers/board and consortium ownership.xml` 的 `<integer id="ccon" value="2"/><!-- PROP_CLUB_RULE_CLUB_IS_CONSORTIUM_OWNED -->`）触发。

### 1.2 高价值隐藏触发器矩阵

`media_logic_catalog.json` → `high_value_triggers` 按关键词命中文件数排序（关键词正则同时匹配 XML 文本与翻译串）：

| 主题 | 命中文件数 | 总命中 | 代表文件（含触发符号） |
|---|---:|---:|---|
| 球员不满/闹转会 | 209 | 2,000+ | `interaction/conversation/own player/club/player happiness/chemistry based escalation.xml`（363 次；`PROP_OWN_PLAYER_RULE_IS_HAPPINESS_CATEGORY_SET`） |
| 媒体压力/换帅传闻 | 172 | 1,400+ | `press conferences/general questions/job speculation.xml`（`QID_MANAGER_SPECULATION_LINKED_WITH_HIGH_PROFILE_JOB`，`question_type=28`） |
| 董事会/主席 | 150 | 1,000+ | `interaction/conversation/board meetings/lost player support.xml` 等 |
| 更衣室化学反应/领袖 | 134 | 1,200+ | `backroom advice/chemistry.xml`（255 次）、`interaction/conversation/team meetings/club/happiness/group unhappiness chemistry comments.xml`（`DISLIKES_TEAM_MATE`、`LACK_OF_SQUAD_STRENGTHING`） |
| 续约/新合同 | 92 | 900+ | `interaction/conversation/agent/ask about client contract renewal.xml`（`PROP_RULE_PLAYER_AGENT_DEMANDS_CAN_CONTEST_LOCKS / ..._LONG_CONTRACT_LENGTH / ..._MULTIPLE_RELEASE_CLAUSE`） |
| 青训 | 72 | — | 青训预算/招募对话与新闻 |
| 球场新建/扩建 | 55 | 600+ | `interaction/fmc/conversation comments/board request/stadium requests.xml`（425 次；`CLUB_DOES_NOT_OWN_STADIUM`、`CLUB_SHARES_STADIUM`）；`job interview requests.xml` 含 `PROP_RULE_MANAGER_ASK_BUY_STADIUM` |
| 助教建议 | 50 | — | 19 份 `backroom advice/*.xml`，`chemistry.xml` 达 204,798 字节、含 528 条 translation |
| 转会报价/传闻 | 22 | — | `alternative answers/transfer bids.xml`、`press conferences/general questions/transfer rumours.xml` |
| 财团收购/换老板 | 8 | 63 | `alternative answers/board and consortium ownership.xml`（`PROP_CLUB_RULE_CLUB_IS_CONSORTIUM_OWNED`）、`press conferences/general questions/chairman relationship questions.xml`、`dynamic timeline/timeline_events.xml` |

**可直接用于改造的条件符号**（`condition_symbol_frequency` 中高价值项）：
`PROP_CLUB_RULE_CLUB_IS_CONSORTIUM_OWNED`（财团所有制）、`PROP_RULE_MANAGER_ASK_BUY_STADIUM`（要求买/建球场）、`PROP_CLUB_DOES_NOT_OWN_STADIUM` / `CLUB_SHARES_STADIUM`（球场产权）、`PROP_RULE_PLAYER_WILL_CAUSE_PROBELMS`（原文即含拼写错误 "PROBELMS"，333 次）、`INTERACTION_PROMISE_REQUIRED_TARGET`（承诺目标，339 次）、`PLAYER_HAPPINESS_CATEGORY` / `PROP_OWN_PLAYER_RULE_IS_HAPPINESS_CATEGORY_SET_CONCERN`（不满类别）、`PROP_RULE_PLAYER_AGENT_DEMANDS_*`（经纪人谈判要求族）。

### 1.3 效果/分支结构

- 发布会回答采用 5 档情绪分支：`very_positive_answer` / `positive_answer` / `neutral_answer` / `negative_answer` / `very_negative_answer`（各约 2,100 条），配合 `reaction_data.expected_answer` 与 `scale_by_pressure` / `scale_by_interviewee_media_handling`（708 次）做动态缩放。
- 替代回答：`alternative_answers` 列表 195 次，`alt_answer_id` + `alt_answer_replace` 可替换指定负面回答（如 `job speculation.xml` 用 `alt_answer_id=21` 替换 `very_negative_answer`）。
- 承诺系统：`new_promises` 66 次、`broken_promises` 174 次、`prom` 1,232 次；与 `INTERACTION_PROMISE_REQUIRED_TARGET` / `_FAILED_REASON` 联动。
- 叙事后续分支：`follow_on_questions` 357 次、`response_questions` 428 次、`cant_be_asked_together` 42 次；`dynamic timeline/timeline_events.xml` 内联 26 条 `timeline_event_conditions`。

## 2. `achievements.fmf` — 52 个成就及精确条件

- 档案 5,906 字节；唯一成员 `achievements/achievements.xml`（77,755 字节），`/record/list[@id="items"]` 下 58 个顶层记录：**6 个统计分组**（`career_earnings`、`manager_of_the_month_awards`、`seasons_at_one_club`、`consecutive_matches_unbeaten`、`consecutive_matches_won` 等）+ **52 个成就**。
- 类型分布：`competition` 21、`manager` 20、`player` 9、`other` 2。
- 平台映射：`steamworks` / `epicstore` 各 52 个字符串 ID；`ms_store` 52、`xbox_edition` 50、`playstation` 50、`game_center` 18 个数值/混合 ID — 证明多平台成就 ID 一一映射但编号体系不同。
- 精确达成条件直接写在 `description` 中，例如：
  - `Centurion`：*You won 100 competitive matches*（`max_value=100`）
  - `Top Form`：*Your team went undefeated for 30 competitive matches*（30）
  - `Money, Money, Money`：*You earned more than £20m in your career as a manager*（20,000,000）
  - `Part of the Furniture`：*You stayed at one club for 10 seasons*（10）
  - `Domination`：*You won three consecutive top division league titles*（3）
  - `Theory into Practice`：*You won 10 matches with an 'Excellent' or higher Tactical Effectiveness rating*（10）
  - `GOAT`：*You unlocked all achievements*（`type=other`）
  - `A Game of Two Halves`：*You won a competitive match after being two or more goals down at half time*
- 43 个成就 `max_value=1`（一次性），9 个为累计型。

## 3. `filters.fmf` — 人物筛选字段全集与隐藏维度

- 档案 14,221 字节；`filters/person_filter_metadata.xml` 266,718 字节，`/record/list[@id="items"]` 下 **443 个字段**。
- 标识体系：4 字符字段 ID（如 `duni`=Unique ID、`Pntm`=National Team、`PCAB`=Current Ability）+ `search_filter` 子 ID（`pftx`、`pntf`、`pf20`、`pftr`、`prep`、`pfST` 等）。
- `valid_type`：`play` 316、`staf` 101、`any` 26；`mode` 含 `invalid_for_versus_mode` 82、`invalid_for_fmt_tablet` 88、`invalid_for_fmt,invalid_for_versus_mode` 50 等 — 可据此判断字段在哪些模式被屏蔽。
- **真正隐藏的 28 个字段**位于 `category=Hidden`，含 `Is likely to complain`(`Pltc`)、`Is newgen`(`Preg`)、`Late Developer`(`PLAB`)、`Consistency`(`PCON`)、`Dirtiness`(`Pdir`)、`Important Matches`(`Pimp`)、`Injury Proneness`(`Pipr`)、`Versatility`(`Pver`)、`Adaptability`(`Pada`)、`Ambition`(`Pamb`)、`Loyalty`(`Ploy`)、`Pressure`(`Ppre`)、`Professionalism`(`Ppro`)、`Sportsmanship`(`Pspo`)、`Temperament`(`Ptem`)、`Controversy`(`Pcvy`)、`Preferred Job Rating`(`NIst`) 以及 CA/PA/声望类 (`PCAB`/`PPAB`/`PCRP`/`Ncra`…)。
- 注意：442/443 条记录的 name/category 含 `[%person#1-hidden]` 标记，这是**性别化本地化占位符**而非"该字段隐藏"；真正的隐藏维度应以 `category=Hidden` 与 `mode=invalid_for_*` 为准。

## 4. `settings.fmf` — 7 平台差异与 PC 默认关闭的引擎开关

- 档案 3,139 字节，9 个成员：`config.xml` + 7 平台 + `default/application_settings.xml`。
- **关键发现**：`windows`、`mac`、`ios` 三份 `application_settings.xml` 仅有空 `<record>`（0 项设置）；所有平台共用 `default` 的 66 项；仅 `fmt_console`(6)、`switch`(3)、`console`(1)、`handheld`(1) 有覆盖项。
- 平台差异（共 9 项，4 项覆盖 + 5 项 FMT 专属存储）：
  - `auto_save_interval`：default `2` → switch `7`
  - `enable_gamesight`：default `true` → switch `false`
  - `max_translated_strings_to_store`：default `5000` → console/handheld `3000`
  - `match_stats_max_total_size`、`storage_size_{competitions,drafts,fixtures,season_summaries,transfers}`：仅 `fmt_console` 存在（5 MB / 500 KB / 10 MB / 500 KB / 5 MB）
- **PC 默认关闭但引擎支持的 30 个布尔开关**（`default_off_boolean_switches` 全集，节选高价值项）：
  - `show_string_ids`（显示翻译字符串 ID —— 本地化/Mod 调试核心开关）
  - `show_genders`（显示性别化词形）
  - `set_specific_data_language`（指定数据语言）
  - `disable_importing`、`disable_subscribing_to_other_humans`、`disable_human_signing_players_from_other_human`、`disable_human_signing_staff_from_other_human`（多人/联网限制）
  - `disable_ai_managers_sackings`、`disable_human_managers_sackings`、`disable_control_of_friendlies`（NPC 行为与友谊赛控制）
  - `dynamic_timeline_for_ai_managers`、`show_dynamic_timeline_score`（AI 经理的动态时间线）
  - `force_assistant_press_conferences`（助教代答发布会）
  - `game_stats_enabled`、`process_stats_enabled`、`output_comp_stats`、`output_speed_info`、`store_all_player_form`、`enable_player_injury_stats`（统计/性能诊断）
  - `use_random_me_for_continental`、`use_random_me_for_internationals`、`allow_test_extractions`、`manage_all_stars`、`press_conference_flood`、`show_available_for_reserves`、`show_shirt_names_in_tactics`、`auto_open_must_respond_messages`、`forced_continue_enabled`、`use_auto_save_mode_for_manual_save`、`send_comments_to_all_humans`
- 这些开关存在于 `default/application_settings.xml`，说明引擎读取但 PC 默认关闭；改默认值即可在不改代码的前提下改变行为（**仅限自有存档/离线实验，勿用于联网**）。

## 5. `versus comps/` — 4 套轻量对战模板

| 模板 | 字节 | 结构要点 |
|---|---:|---|
| `group_stage_and_knockout.xml` | 50,316 | `stages`×2、`teams`×8、`sort_rules`×3、`fixture_dates`、`files` |
| `league_2_rounds.xml` | 21,891 | `stages`×1、`schedule`、`match_days`、`teams`×2 |
| `knockout.xml` | 14,192 | `stages`×2、`teams`×3、`rounds`、`first_leg_offset_dates`×5 |
| `head_2_head.xml` | 10,034 | `stages`×2、`teams`×3、`rounds`、`first_leg_offset_dates`×5 |

另有 `config.xml`（60 字节）。四者共享 `stages`/`teams`/`files`/`fixture_dates`/`first_leg_offset_dates` 骨架，差别仅在 `sort_rules`、`schedule`、`rounds`。

## 6. `languages.fmf` — 199.6 MB 容器结构与隐藏词条

### 6.1 为什么 `Archive()` 打不开它

- 文件 209,319,196 字节；外层仍是 FMF v8：magic `0201666d662e080000`，TOC 偏移 `209,318,463`，body 基址 `26`，TOC 帧 724 字节、解压后目录 1,600 字节（字节级往返成立）。
- **差异在成员帧**：每个成员是**多帧 zstd 流**（每帧解压恰为 4,096 字节，末帧更短并有一个 0 字节尾帧），而 `afe_codec.inflate()` 要求单帧 `used == len(blob)`，故拒绝。本报告用 `decompress_region` 顺序解帧，且**全程只在内存处理，不落盘转存 200MB 文本**。

### 6.2 成员清单与语言表（证据：`languages_fmf_spec.json` → `members` / `language_headers`）

26 个成员：**21 个 `.ltc`** + `config.xml` + `preload.ltp` + `primary_id_mapping.txt` + `secondary_id_mapping.txt` + `thankyou_messages.txt`。21 种语言（字段 `language` 为文件内自述名称）：

阿拉伯语 198,698 / 简体中文 198,450 / 丹麦语 198,781 / 荷兰语 198,790 / 英语(US) 198,783 / 英语 198,791 / 法语 198,828 / 德语 198,762 / 希腊语 198,771 / 印尼语 198,713 / 意大利语 198,796 / 日语 198,641 / 韩语 198,732 / 挪威语 198,768 / 波兰语 198,686 / 葡萄牙语 198,786 / 俄语 198,739 / 西语(拉美) 198,649 / 西语 198,818 / 瑞典语 198,719 / 土耳其语 198,875。
**合计 4,173,576 条词条索引**。

### 6.3 `.ltc` 二进制格式（逆向结论，均经脚本验证）

```
偏移 0x00  8B  magic = 03 01 63 74 6c 2e 10 00   ("ctl." v0x10)
偏移 0x08  4B  data_size  (字符串数据区长度；索引表起点 = 8 + data_size)
偏移 0x0C  4B  flags      (实测 21/21 均为 0)
偏移 0x10  4B  name_len + name_len 字节 UTF-8 语言名
索引表起点: 8 + data_size
  每项 8B: [u32 flags|offset][u32 id]
           offset 最高位为标志位（用 &0x7fffffff 去掉）
           词条字符串位于 (offset & 0x7fffffff) + 9 处的 [u32 len][UTF-8]
  终止: (offset, 0) 哨兵，或紧随其后的附加字符串数据
压缩: 多帧 zstd，帧边界 magic = 28 b5 2f fd，单帧明文 4096B
```

- 验证：英文 `english.ltc` 解压 23,726,034 字节、5,793 帧、198,791 条索引，**按上述偏移基准解码 198,790 条，解码率 100%**；中文 32,952,768 字节、8,047 帧、198,450 条索引。
- 为节省 IO，21 种语言均只解压索引所在尾部帧（`index_scan_mode=tail-frames`），英文/中文才做全文解压检索。

### 6.4 彩蛋/关键词检索结果（英文全文 + 中文全文；`keyword_search`）

| 关键词 | 英文命中 | 典型词条/结论 |
|---|---:|---|
| takeover | 425 | `[%team#1-short] receive takeover approach`；`could soon be the subject of a takeover bid` |
| tycoon | 22 | `Tycoon eyes [%team#1-short]`；`Takeover rumours at [%stadium#1]...` |
| son | 141 | 主帅之子/家族叙事相关（正则 `\bson\b`） |
| brexit | 5 | `Brexit Rules`；`A foreign player signed after Brexit without a wage of at least [%wage#1] cannot be registered`（脱欧劳工证规则确实内置） |
| super league | 2 | 仅命中 `Indian Super League`（印度超级联赛），**未发现欧洲"超级联赛"彩蛋** |
| women | 134 | `Female`、`Female Name` 等性别化词条；中文侧 `female` 标记高达 4,843 处 |
| world cup | 40 | `World Cup holders`、`You won the Club World Cup`、世界杯预选赛解说 |
| covid/pandemic | 0 | **英文/中文均无命中 —— 没有疫情彩蛋** |
| console/editor/fantasy | 10/23/9 | 编辑器、主机、梦幻选秀相关词条存在 |

## 7. 媒体/对话系统改造思路（基于以上证据）

1. **新增财团收购事件**：在 `media/alternative answers/board and consortium ownership.xml` 复制一条 `pcaa` 记录，把 `ccon=2`（`PROP_CLUB_RULE_CLUB_IS_CONSORTIUM_OWNED`）换成自定义条件符号，并同步 `translation_id` 到 `languages/*/config` 映射；新闻侧在 `press conferences/general questions/chairman relationship questions.xml` 增加对应问句。
2. **球场扩建触发器**：复用 `stadium requests.xml` 的 `CLUB_DOES_NOT_OWN_STADIUM` / `CLUB_SHARES_STADIUM` 与 `job interview requests.xml` 的 `PROP_RULE_MANAGER_ASK_BUY_STADIUM`，在 `dynamic timeline/timeline_events.xml` 加一条 `timeline_event_conditions` 即可让事件随时间线推进。
3. **更衣室叛变/领袖机制**：`backroom advice/chemistry.xml` 的 `barl` 列表 + `group unhappiness chemistry comments.xml` 的 `DISLIKES_TEAM_MATE` / `LACK_OF_SQUAD_STRENGTHING` 是现成规则模板；配合 `player happiness/chemistry based escalation.xml` 做升级链。
4. **改回答分支权重**：发布会 5 档回答与 `reaction_data.expected_answer` / `scale_by_pressure` 解耦，调 `alt_answer_replace` 可把"敷衍"回答替换为特定情境回答，无需新增翻译。
5. **界面调试**：把 `settings/default/application_settings.xml` 的 `show_string_ids` 改为 `true`，可直接看到每条 `translation_id`（如 489368/489369），便于把媒体 XML 与 `.ltc` 词条对齐；`set_specific_data_language` 可切换数据语言。
6. **多语言同步**：任何新增 translation 需在 21 种 `.ltc` 中各有对应条目（每种约 19.8 万条）；用本报告的 `[u32 len][UTF-8]` + `offset+9` 解码器可批量核对/回填 ID 表。

## 8. 交付物与验证

| 文件 | 内容 |
|---|---|
| `scripts/t05_verify.py` | `--build` / `--selftest`，6 个档案全量解析 + 3 份 JSON 交叉校验 |
| `out/media_logic_catalog.json` | 651 文件分类、条件/效果频率、高价值触发器矩阵、逐文件 sha256 |
| `out/hidden_events_and_settings.json` | 52 成就 + 443 筛选字段 + 7 平台设置差异 + 4 套 versus 模板 |
| `out/languages_fmf_spec.json` | 26 成员、21 语言头、`.ltc` 格式、4,173,576 词条、彩蛋关键词命中 |
| `out/REPORT.md` | 本报告 |
| `out/DONE.md` | 完成标记 |

最终验证命令与结果：

```
py -V:3.12 -B scripts/t05_verify.py --selftest
T05 selftest OK: 6/6 archives verified, 3/3 JSON products consistent, RC=0
```
