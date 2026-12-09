# T13 深度报告 — 官方 `example.zip`(.ltf) ↔ `languages.fmf`(.ltc) 双向编解码与引擎文案 Token DSL 全量逆向

## 0. 范围与验证基线

- 工作区 `<fm27game>`；源 `<steam-lib>\steamapps\common\Football Manager 27\data\game_simulation` **全程只读**；纯离线 `py -V:3.12 -B`，未运行游戏、未触碰反作弊、无任何网络请求。
- 官方模板 `example.zip`（11,060,253 字节）唯一成员 `example#2.ltf`（156,702,018 字节），解压件 CRC32=`961db737` 与 zip 目录一致，sha256=`38e9571cb865307b…`。156MB 模板全程**流式逐行解析**，未整文件载入上下文。
- `languages.fmf`（209,319,196 字节）FMF v8 外层 + TOC 字节级往返成立；21 个 `.ltc` 成员为多帧 zstd，用 `lib/ltc_codec.py` 顺序解帧。
- 全部结论由 `scripts/t13_verify.py --build` 计算、`--selftest` 复算交叉校验；产物：`example_zip_spec.json` / `ltc_roundtrip_spec.json` / `template_dsl_grammar.json`。

## 1. 官方 `example.zip` 全量解构（任务 1）

zip 内**仅 1 个文件** `example#2.ltf`（deflate，11,060,093 → 156,702,018 字节），无说明文档/语言配置。它是翻译工作模板：源文为英语，所有 `STR-1:` 译文槽为空。

### 1.1 文件头与指令

```
# Language Text File Generated for Football Manager   (UTF-8 BOM)
LANGNAME: Example Language
GENDERS: 0
BASESTRINGS: 0
```

`GENDERS: 0` / `BASESTRINGS: 0` 表示英语模板不启用语法性别词形表与基础词串表（对照：法语/德语/俄语等 `.ltc` 尾部携带大量变格表，见 §3.4）。

### 1.2 块结构与 Key/ID 编码

- 空行分隔块；每块一个键。键行 `KEY-<id>: <源文>`，id 为十进制整数，范围 **227312…721829**，文件内升序、无重复。
- 实测 **197,994 个键**、561,574 行 KEY、432,837 行 STR（`STR-1` 恒为唯一槽号）、210 行物理续行（以 LF 连接）、197,995 个块。
- 中性单串键 69,257；带性别变体键 128,737；变体文本总数 **363,580**。STR 行 432,837 = 变体数 + 无变体键数：每个变体 KEY 行与每个无变体键各带一个空 `STR-1:` 槽，有变体键的中性 KEY 行不带 STR。
- 转义仅 3 种：`\n`→LF（16,644 次）、`\"`→`"`（377）、`\'`→`'`（4）。
- 编译时剥离的尾部注记：`[COMMENT …]`/`[COMMENT: …]`（541,580 处）、`[COMMENT_ON_FINAL_DAY: …]`（110）、以及 `[short for home]`、`[(goalkeeper)]`、`[e.g.Scotland B]` 等非 `[%token]` 方括号注记（含源文件拼写错误 `[COMEMNT- …]`）。

### 1.3 性别/球队语法性别变体掩码（核心发现）

变体键行 `KEY-<id>-<MASK>:`，MASK 每字符对应一个**按出现顺序**的性别化实体槽：

| 字符 | 含义 | 出现次数 |
|---|---|---:|
| `M` | 人物男性 | 277,687 |
| `F` | 人物女性 | 277,687 |
| `A` | 球队语法性别 A (male_team) | 22,241 |
| `B` | 球队语法性别 B (female_team) | 22,241 |

N 个槽生成 2^N 个变体（每变体各带一个空 `STR-1:` 槽）：

| 变体数/键 | 0 | 2 | 4 | 8 | 16 | 32 | 64 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 键数 | 69,257 | 86,604 | 37,037 | 4,978 | 102 | 8 | 8 |

实例（`example_zip_spec.json → samples`）：`KEY-233216` 人物 1 槽 → `-M`/`-F`；`KEY-624319` 人物+球队 2 槽 → `-MA/-MB/-FA/-FB`（`[%male_team#1-hidden]` vs `[%female_team#1-hidden]`）；`KEY-276530` 5 槽 → 32 个 `-MMMMM…-FFFFF` 变体。中性串用 `[%person#N]`/`[%team#N]`，变体串替换为 `[%male#N]`/`[%female#N]`/`[%male_team#N]`/`[%female_team#N]`。

## 2. `.ltf` ↔ `.ltc` 1:1 对照（任务 2）

对齐方法：LTF 中性文本（去注记 + 反转义）按 key_id 与 `english.ltc` **tag=1** 词条逐项比对：

- 公共键 **197,912**，逐字节相同 **197,829**（**99.958%**）。
- 内容漂移 **83** 条（模板快照与发行版差异，全部列出在 `ltc_roundtrip_spec.json → ltf_ltc_alignment.content_drift`）：货币更名（Peruvian Nuevo Sol→Peruvian Sol、Rp.→Rp、S/.→S/）、token 拼写修复（`[%team#1--nickname…]`→单横线、残缺 `[comp#1-short]`→删除）、`[%person]`→`[%male]` 调整、战术描述多行文本删节等。
- 模板独有键 **82** 个（发行版已删除，如 227949、252522…）；发行版独有键 **287** 个（模板后新增，如 270128、338079…）。
- 结论：`.ltc` tag=1 词条即 `.ltf` 中性源文的编译产物，**1:1 对应关系成立**；差异全部可解释为版本漂移而非格式歧义。

## 3. `.ltc` 二进制格式精确规范（修正 T05）

```
0x00  8B   magic = 03 01 63 74 6c 2e 10 00  ("ctl." v0x10)
0x08  u32  data_size      索引起点 = 8 + data_size
0x0C  u32  flags          21/21 = 0
0x10  u32  name_len + UTF-8 语言自述名
数据区 @20+name_len:
      u32  version = 1001 (21/21)
      连续记录 [u8 nstr][nstr×([u32 len][UTF-8])]，与索引同序、无间隙
      nstr = 内联字符串数(性别/数变体去重后内联; 英语恒 1); 索引文本 = 首串
索引 @8+data_size:
      u32  count
      count × [u32 id][u32 offset]
      id = (tag<<28) | key_id;  offset = (记录起点-8) | (flag<<31)
      按 key 非降序；offset 去标志后升序
尾部: 2 个变格表块 [u16 ntables] + ntables×([u8 flag=1][u16 npairs]
      + 2·npairs×[u32 len][UTF-8])
```

**对 T05 的修正**：T05 把索引读作 `[offset][id]` 对（首项 off=198791 实为 count 头），导致 id↔串错位一条；正确布局为 `[u32 count]` + `[id][offset]` 对，记录起点 = offset+8。id 高 4 位是**变体 tag** 而非哈希：tag 1=默认（20/21 语言各 198,199 个且键集 sha256 一致；indonesian 缺 key 551928 `Controller Remapping`），tag 2/3/4/5/6=上下文/平台变体（如 key 227314：tag1 `National` / tag5 `Country/Region` / tag6 `National`；key 231478：tag3 内存不足 / tag5 主机存储不足文案）。

**内联变体串（新发现）**：记录首字节是**记录内字符串数 nstr**，不是不透明标志——性别/数变体在编译期去重后**内联**存于同一记录：`[u8 nstr][nstr×([u32 len][UTF-8])]`，索引指向首串。英语 nstr 恒 1（无语法性别）；中文 nstr 分布 {'1': 172284, '2': 19459, '3': 773, '4': 5349, '5': 80, '6': 36, '7': 26, '8': 433, '9': 2, '10': 1, '16': 7}，总串数 **239,319** = 索引 198,450 + 内联变体 40,869。实例 key 257784（中文）：首串 `[%team#2-short]的[%male#2]屈…而[%team#3-short]的[%female#3]排名第三。`，次串仅 `[%female#3]`→`[%male#3]` 与连词差异——即 LTF 的 2^N 性别变体在 `.ltc` 中的存储形态。

### 3.1 五语言解码→重编码闭环（`lib/ltc_codec.py`）

| 语言 | 自述名 | 明文字节 | zstd 帧 | 索引项 | 内联变体串 | tag1 键 | offset flag | 字节级闭环 | 语义闭环 |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| english | English | 23,726,034 | 5,793 | 198,791 | 0 | 198,199 | 1009 | ✅ | ✅ |
| chinese | 简体中文 | 32,952,768 | 8,046 | 198,450 | 40,869 | 198,199 | 1010 | ✅ | ✅ |
| french | Français | 42,243,720 | 10,314 | 198,822 | 94,596 | 198,199 | 1012 | ✅ | ✅ |
| german | Deutsch | 41,935,461 | 10,239 | 198,758 | 93,860 | 198,199 | 1013 | ✅ | ✅ |
| russian | Русский | 62,889,907 | 15,354 | 198,737 | 101,334 | 198,199 | 1009 | ✅ | ✅ |

`decode_ltc(raw)` 全量结构断言（magic/连续性/排序/UTF-8/表闭合），`encode_ltc(obj)` 重建后与原始明文**逐字节相等**；`pack_ltc` 复刻 4096B 分块 + skippable 帧索引格式，重压→解压语义等价，且重压件的帧索引同样通过尺寸+XXH64 校验。游戏原始压缩流无法用本机 zstd 1.5.7 字节级复刻（编码器版本/参数未知，已扫描 level 1–22 × window_log=12 × target_length 组合），故压缩层按任务要求采用语义等价闭环。

**帧索引发现（修正 T05 的"0 字节尾帧"）**：每个成员尾部并非空数据帧，而是一个 zstd **skippable 帧**（magic `0x184D2A5E`），载荷为随机访问帧索引：`N×[u32 压缩长][u32 明文长][u32 XXH64低32位(明文)] + [u32 N][u32 0x92EAB180][u8 0x8F]`。english 实为 **5,793 个数据帧**（T05 计 5,794 是把 skippable 帧误当空帧）。全部 26 个成员的索引逐项尺寸+校验和验证通过（`member_plain` 内置断言）。

### 3.2 offset 最高位标志（诚实结论）

各语言 flag 数：english 1009 / chinese 1010 / french 1012 / german 1013 / russian 1009。观测相关：english 1000 个去重 flag 键中 999 个在 `preload.ltp`；flag 串含换行 0 条（全体含换行 3219 条）；内容多为短 UI 标签/属性名/比赛解说。**语义未确认**，不臆断；编码时原样保留该位以保证字节级往返。

### 3.3 跨语言 tag1 覆盖

20/21 语言 tag1 键集 sha256 与 english 完全一致（198,199 键）；例外：indonesian 缺 [551928]、多 []。zh/fr/de/ru 相对 english 的缺失/新增均为 0。各语言总词条数差异来自 tag2–6 变体数量与内联变体串数量不同。

### 3.4 尾部变格表（语法性别/数/格/省音引擎数据）

每语言尾部恰 2 块。块 1 为功能词/形容词词形表，块 2 为短语级性数配合/省音表：

| 语言 | 块1 表数×对数 | 块2 表数×对数 | 样例 |
|---|---|---|---|
| english | 0 表 (—) | 0 表 (—) | — |
| chinese | 0 表 (—) | 0 表 (—) | — |
| french | 7 表 (19/21/21/21/21/21/18) | 7 表 (120/120/120/120/120/120/120) | FIXen→en  / FIXla→en  |
| german | 5 表 (248/258/258/258/255) | 5 表 (895/894/894/895/894) | Aus→Aus  / Bedauernswerter→Bedauernswertes  |
| russian | 8 表 (320/320/320/319/320/239/239/239) | 8 表 (321/322/322/321/322/268/268/268) | , которому→, которому  / , представляющий→, представляющий  |

法语块 1 七表对应 7 种性数/省音上下文（`Un→Une `、`ce→cette `、`au→à l'`…）；俄语 8 表中后 3 表键带 `_и/_в/_р` 格后缀（主/宾/属格变格：`Кубок мира_в→Кубка мира `）；德语 5 表（性/格形容词词尾：`Der abstiegsbedrohte→Das abstiegsbedrohte `）；波兰语块1 [1493, 1493, 1493, 1493, 1493] 对、块2 [1494, 1494, 1494, 1494, 1494] 对。**11 语言两块皆空**（arabic, chinese, danish, english (us), english, indonesian, japanese, korean, norwegian, swedish, turkish；`[u16 0][u16 0]`）。这些表与 LTF `BASESTRINGS` 指令对应，是 `{an}`/`{s}` 等 A 类指令与 B 类 `{词形键}` 查找的运行时数据（§4.2）。

### 3.5 辅助成员

- `config.xml`：`store_resource_list=true`、`cache=false`。
- `preload.ltp`（"ptl." v4）：头部 u32 [4790, 453574, 0]，4,789 个 (key_id, 序号) 对，序号恰为 1…n；4,786 键在 english tag1 中。
- `primary_id_mapping.txt`：41,206 行 `主ID,语言key`（41,206 个主ID → 19,199 键），键集⊆english tag1。
- `secondary_id_mapping.txt`：4,809 行 `次ID,<字面串>`（4,809 条尖括号包裹），如 `5,<Purchased [%number#1]>`。
- `thankyou_messages.txt`：39 行 CSV（列数分布 {'4': 38, '3': 1}），如 `USES_NAME,32,Tak,[%male#1-surname]`。

## 4. FM27 引擎文案模板 Token DSL 全量语法（任务 3）

全量扫描：LTF 中性+变体 561,574 串、21 语言 `.ltc` 5,538,469 串（含内联变体）、`media.fmf` 515 XML 的 81,698 条非空 translation 串。合计实体 token **11,017,491**、花括号指令 **1,259,421**、尖括号标记 **17,777**。

### 4.1 实体 token `[%entity#slot[-modifier]]`

实体类型 **179** 种，修饰符 **859** 种。Top 实体：

| 实体 | 频次 | 典型修饰符 |
|---|---:|---|
| `male` | 4,486,716 | hidden, (无), surname, I, first |
| `female` | 1,935,508 | hidden, (无), surname, I, first |
| `team` | 1,350,412 | short, (无), hidden, nickname, short2 |
| `person` | 655,858 | I, (无), surname, you, he |
| `number` | 585,301 | (无), text, nth, nth_text,  age |
| `comp` | 307,321 | short, (无), short2, long, short3 |
| `male_team` | 261,486 | hidden, short, nickname, (无), short3 |
| `female_team` | 171,727 | hidden, short, nickname, (无), short3 |
| `club` | 171,358 | short, (无), short2, long, short3 |
| `nation` | 140,613 | (无), nationality, nationality1, short, nationality2 |
| `date` | 104,721 | month, day, long_no_day, (无), month_and_year |
| `cash` | 90,331 | (无), roundlarge, long-roundlarge, short-roundlarge, long |
| `job` | 89,052 | (无), female, 2, lowercase, 3 |
| `stadium` | 79,545 | (无), short, 2, 3 |
| `position` | 79,158 | lowercase, sentence, (无), lowercase-female, lowercase2 |
| `fixture_name` | 50,073 | (无), long, nocomp, short, comp_only |
| `scoreline` | 48,426 | long, winner_loser, long_no_comp, home_away, (无) |
| `injury` | 34,244 | (无), 2 |
| `string` | 31,801 | (无),  list of teams,  score |
| `media_source` | 29,183 | (无), 2, 3 |
| `time` | 26,410 | (无) |
| `basic_goal_description` | 20,542 | (无), basic_pen_desc,  eg a powerful close range effort |
| `tactical_role` | 20,522 | (无), female, 3 |
| `person_list` | 20,356 | (无) |
| `team_list` | 19,426 | (无), short, 2 |

槽位：数字槽以 1…6 为主（频次前六：1(7,105,501), 2(2,707,594), 3(766,749), 4(109,962), 5(88,592), 6(23,235)；另有 0、7…26、33、4000 等，全表见 `numeric_slot_distribution`）+ 特殊槽 `author`(62,937)、`injured_player`、`unhappy`、`sender`、`referee`、`status_subject`、`manager`、`attending_manager` 等（`special_slots`）。特殊槽中还可见**串内注记**变体（如 `[%number#1 COMMENT: player's age]`）与土耳其语 `=` 形式（`[%number#1=hakem]`）。修饰符涵盖：称谓/姓名部件（surname/full/first）、代词主宾格与大小写（he/He/him/Him/she/Her/they/their/I/my/your）、长短形（short/long）、序数/文本数字（nth/text）、所有格语言特例（nickname_no_the_english_only）、隐藏性别标记（hidden）等。完整频次表见 `template_dsl_grammar.json`。

### 4.2 花括号指令 `{command}` —— 三大类（全量交叉验证）

**A 类：引擎词法指令**（与语言无关，引擎运行时解析）：

| 指令 | 频次(三源合计) | 语义（据上下文实证） |
|---|---:|---|
| `{s}` | 194,070 | 所有格 's（[%team#1]{s} = 球队的） |
| `{upper}` | 85,634 | 后续文本转大写 |
| `{lower}` | 60,183 | 后续文本转小写 |
| `{an}` | 15,183 | 不定冠词 a/an 自动选择 |
| `{a}` | 2,176 | 不定冠词 a |
| `{Upper}` | 891 | 后续文本首字母大写 |
| `{lowercase}` | 618 | 转小写（变体写法） |
| `{(空)}` | 600 | 空占位（运行时插入词，如 {}[%fixture_name#1]） |
| `{An}` | 332 | 句首大写不定冠词 An |
| `{UPPER}` | 11 | 转大写（变体写法） |
| `{Lower}` | 9 | 首字母大写（变体写法） |
| `{m}` | 2 | be 动词缩略（[%person#author-I]{m} going to = I'm going to） |

**B 类：变格表查找键** —— 花括号内容直接作为该语言 `.ltc` 尾部变格表（§3.4）的键，运行时替换为对应性/数/格/省音形式。逐语言命中率（token 内容 == 表键）：

| 语言 | 花括号 token | 命中表键 | 命中率 | 不同键数 | 表键总数 |
|---|---:|---:|---:|---:|---:|
| dutch | 42,476 | 12,227 | 28% | 4/18 | 4 |
| french | 136,561 | 129,635 | 94% | 116/156 | 141 |
| german | 125,883 | 96,415 | 76% | 1004/1071 | 1,155 |
| greek | 130,322 | 124,036 | 95% | 796/974 | 988 |
| italian | 107,388 | 105,303 | 98% | 224/300 | 302 |
| polish | 53,682 | 43,483 | 81% | 1313/1527 | 1,494 |
| portuguese | 115,491 | 107,647 | 93% | 21/57 | 38 |
| russian | 18,525 | 12,670 | 68% | 231/279 | 351 |
| spanish (latam) | 62,423 | 40,784 | 65% | 130/404 | 174 |
| spanish | 136,077 | 114,959 | 84% | 119/199 | 148 |

21 语言命中合计 **787,159** / 1,259,421。俄语键带格后缀 `_и/_в/_р/_д/_т/_п`（主/宾/属/与/工具/前置格），频次分布 `{'и': 73, 'в': 64, 'р': 59, 'п': 14, 'т': 13, 'д': 7, 'а': 2, 'ж': 2, 'ов': 1, 'ей': 1, 'ы': 1}`。未命中项主要是 A 类指令、大小写变体与含实体占位的复合键（如 `{à stadium}`），**不构成独立条件语法**。

**C 类：语法范畴选择符**（推断，引擎行为未直接证实）：`{pos}`(所有格)、`{loc}`/`{acc}`/`{dat}`/`{abl}`(处所/宾/与/夺格)、`{f}`/`{r}`/`{h}`/`{S}`/`{R}`/`{A}` 等语言学术缩写，频次见 `brace_grammar_selectors`。

高频花括号内容 Top 40（全部 4773 种频次见 `template_dsl_grammar.json → brace_commands`；B 类判定依据 `brace_table_key_union`）：

| 内容 | 频次 | 类别 |
|---|---:|---|
| `{s}` | 194,070 | A 引擎指令 |
| `{upper}` | 85,634 | A 引擎指令 |
| `{lower}` | 60,183 | A 引擎指令 |
| `{el}` | 56,297 | B 表查找键 |
| `{la}` | 51,329 | B 表查找键 |
| `{του}` | 43,465 | B 表查找键 |
| `{del}` | 42,286 | B 表查找键 |
| `{de la}` | 41,706 | B 表查找键 |
| `{do}` | 36,486 | B 表查找键 |
| `{o}` | 31,900 | B 表查找键 |
| `{στον}` | 29,097 | B 表查找键 |
| `{della}` | 27,445 | B 表查找键 |
| `{pos}` | 25,858 | C 语法选择符(推断) |
| `{τον}` | 24,637 | B 表查找键 |
| `{de}` | 22,713 | B 表查找键 |
| `{r}` | 20,427 | C 语法选择符(推断) |
| `{den}` | 17,893 | B 表查找键 |
| `{La}` | 16,605 | B 表查找键 |
| `{an}` | 15,183 | A 引擎指令 |
| `{à la}` | 14,616 | B 表查找键 |
| `{no}` | 14,376 | B 表查找键 |
| `{El}` | 14,280 | B 表查找键 |
| `{O}` | 13,764 | B 表查找键 |
| `{al}` | 13,462 | B 表查找键 |
| `{alla}` | 12,975 | B 表查找键 |
| `{que}` | 12,339 | B 表查找键 |
| `{f}` | 12,119 | C 语法选择符(推断) |
| `{ha}` | 12,051 | B 表查找键 |
| `{Der}` | 11,518 | B 表查找键 |
| `{des}` | 11,143 | B 表查找键 |
| `{d}` | 10,200 | B 表查找键 |
| `{dat}` | 9,998 | C 语法选择符(推断) |
| `{Ο}` | 8,604 | B 表查找键 |
| `{loc}` | 8,080 | C 语法选择符(推断) |
| `{acc}` | 7,339 | C 语法选择符(推断) |
| `{ο}` | 7,001 | B 表查找键 |
| `{het}` | 6,736 | B 表查找键 |
| `{ao}` | 6,523 | B 表查找键 |
| `{bei}` | 6,209 | B 表查找键 |
| `{nella}` | 5,601 | B 表查找键 |

### 4.3 尖括号富文本 `<…>`

仅见于 `.ltc`（LTF/media 无）：`<br>`×8070, `<b>`×4630, `</b>`×4569, `</color>`×232, `<color=#FFB82A>`×202, `<color=#B7B7B9FF>`×23, `<alpha=#A5>`×17, `<b/>`×15, `<%nation#1-nationality1>`×2, `<%number#1>`×2。即 `<br>`、`<b>/</b>`、`<color=#RRGGBBAA>/</color>`、`<alpha=#A5>` 富文本标记；另见极少数尖括号包裹的实体 token（`<%nation#1-nationality1>`、`<%number#1>` 各 2 次）。

### 4.4 条件分支与性别语法

- **未发现** `{if}`/`{cond}`/`[%a|b]` 之类串内条件语法；`|` 仅 5 处字面 UI 文本（`LOCAL | 1 PLAYER`、`[%date#1-long] | [%date#2-time]`）。
- 性别/数/格分支在**模板层**以 LTF 变体掩码表达（§1.3），**编译期**去重为 `.ltc` 内联变体串（§3），**运行时**由实体 token（`[%male#N]`/`[%female#N]`/`[%male_team#N]`…）+ 尾部变格表（§3.4）+ A 类 `{an}`/`{s}`/`{m}` 词法指令与 B 类 `{词形键}` 查找共同实现；`-hidden` 修饰符在显示串后附加隐藏性别标记供引擎追踪（`show_genders` 开关可显示）。
- 平台/上下文分支由 id 高 4 位 tag（2–6）选择不同编译串（§3）。

## 5. 引擎文案管线重建（综合结论）

```
翻译模板 example#2.ltf (KEY/STR + 2^N 性别变体 + 注记)
   └─ 编译: 去注记/反转义 → 中性模板 + tag 变体 → .ltc
        数据区[nstr][nstr×(len+UTF-8)] + 索引[count][id|tag<<28][offset|flag<<31]
        + 尾部 2 块变格表(性/数/格/省音)
   └─ languages.fmf: 每成员 4096B 分块多帧 zstd + skippable 帧索引(尺寸+XXH64)
运行时: primary/secondary ID 映射 → 取串(按性别选内联变体) → [%entity#slot-mod] 实体替换
        → {s}/{an}/{m}/{upper}… A类词法指令 + {词形键}/{词_格} B类变格表查找
        → <b>/<color> 富文本 → 显示
```

## 6. 交付物与自检

| 文件 | 内容 |
|---|---|
| `lib/ltc_codec.py` | `decode_ltc`/`encode_ltc`/`inflate_ltc`/`pack_ltc`/`parse_ltf_lines`/`decode_ltp` |
| `out/example_zip_spec.json` | zip/CRC/sha256、LTF 格式规范、全量统计与变体实例 |
| `out/ltc_roundtrip_spec.json` | 5 语言字节级+语义闭环、1:1 对齐与漂移清单、tag/变格表/辅助成员 |
| `out/template_dsl_grammar.json` | 三源全量 token 频次、实体/修饰符/指令/富文本语法 |
| `scripts/t13_verify.py` | `--build` / `--selftest` |

```
py -V:3.12 -B scripts/t13_verify.py --selftest
T13 selftest OK: 44 checks (zip CRC, LTF 197,994 keys, 3/3 byte-exact roundtrips, alignment 197,829, DSL totals), RC=0
```
