# W1-05 — FM27 语言库 `lang_db.dat` + `lang_db_general.dat` 零误差解码与双向回写

| 项目 | 值 |
|---|---|
| DB 版本 | `0xfa0`（容器壳）|
| 成员版本 | `0xea9`（FM24 为 `0x0def`）|
| 语种 | 25 |
| 表类型 | 15 个数字表 + `person_names` = 16 |
| 成员总数 | **800** = 2 档 x 25 语种 x 16 表 |
| `diff == 0` | **800/800** |
| 成员级逐字节重编码一致 | **800/800** |
| 整档容器重建一致 | **2/2** |
| 记录行 | 6,411,068 |
| 非空字符串 | 12,577,229 |
| 空串 / NULL 槽位 | 13,084,095 / 0 |
| 变体字符串 | 115,738 |
| 压缩 / 解压字节 | 91,223,507 / 333,468,452 |

## 1. 归档总览

| 归档 | 文件字节 | SHA-256 | 成员 | diff=0 | 容器重建 | data_base | TOC | 目录帧 / 目录明文 |
|---|---:|---|---:|---:|---|---:|---:|---|
| `lang_db.dat` | 90,962,133 | `16433fc61fb192d3…` | 400 | 400/400 | ✅ 逐字节一致 | 38 | 90,957,234 | 4,890 / 23,205 |
| `lang_db_general.dat` | 268,919 | `5eef5d78546ff3a3…` | 400 | 400/400 | ✅ 逐字节一致 | 38 | 266,349 | 2,561 / 23,213 |

两个归档的目录预留字段 `(t1, t2)` 在全部 400 个成员上恒为 `0xfffffff1886e0900`，本工程原值保留（语义 held）。壳内 `data_base` 前 1 字节在 FM27 为 `0x03`（FM24 为 `0x00`），原值保留并逐档断言。

## 2. 25 个语种

语种名取自 **`client_db/table_8.dat`**（126 条语言记录，独立参照 L2），并用 t9 国家名的文字系统分布交叉校验（L1 数据 + L2 标签）。

| ID | `client_db/table_8` 名称 | 主文字系统 | `lang_db` 行数 | `lang_db` 字符串 | `lang_db_general` 行数 |
|---:|---|---|---:|---:|---:|
| 2 | Arabic | Arabic 100.0% | 229,589 | 435,428 | 622 |
| 6 | Czech | Latin 100.0% | 229,555 | 433,202 | 622 |
| 7 | Dutch | Latin 100.0% | 229,787 | 431,932 | 622 |
| 8 | English | Latin 100.0% | 229,304 | 528,881 | 622 |
| 10 | French | Latin 100.0% | 229,586 | 432,893 | 622 |
| 11 | German | Latin 100.0% | 229,585 | 436,671 | 622 |
| 12 | Greek | Greek 99.2% | 253,739 | 531,987 | 622 |
| 15 | Italian | Latin 100.0% | 229,555 | 432,380 | 622 |
| 16 | Japanese | Kana 92.3% | 229,565 | 429,482 | 622 |
| 17 | Korean | Hangul 99.8% | 232,545 | 445,854 | 622 |
| 18 | Polish | Latin 100.0% | 229,583 | 433,222 | 622 |
| 19 | Portuguese | Latin 100.0% | 229,587 | 432,530 | 622 |
| 21 | Russian | Cyrillic 100.0% | 229,560 | 438,640 | 622 |
| 22 | Norwegian | Latin 100.0% | 229,583 | 434,795 | 622 |
| 24 | Spanish | Latin 100.0% | 229,593 | 435,155 | 622 |
| 25 | Turkish | Latin 100.0% | 229,583 | 430,093 | 622 |
| 30 | Swedish | Latin 100.0% | 229,585 | 433,674 | 622 |
| 32 | Danish | Latin 100.0% | 229,583 | 434,697 | 622 |
| 58 | Thai | Thai 100.0% | 229,583 | 429,133 | 622 |
| 78 | Bahasa Indonesia | Latin 100.0% | 229,583 | 429,142 | 622 |
| 1000000 | Latin American | Latin 100.0% | 229,587 | 435,100 | 622 |
| 1000001 | Brazilian | Latin 100.0% | 229,575 | 431,601 | 622 |
| 1000002 | Chinese Simple | Han 100.0% | 827,414 | 1,758,539 | 622 |
| 1000003 | Chinese Traditional | Han 100.0% | 260,758 | 511,248 | 622 |
| 1000004 | Usa | Latin 100.0% | 229,551 | 527,855 | 622 |

FM27 相对 FM24 的 22 个语种新增 3 个：**58 Thai**、**78 Bahasa Indonesia**、以及把 `Chinese` 拆成 **1000002 Chinese Simple** / **1000003 Chinese Traditional** 后保留的 **1000004 Usa**。实测 `lang_db` 里 `1000002` 为 **简体**、`1000003` 为 **繁体**（同一 UID 765 分别为 `英格兰` / `英格蘭`）。

## 3. 字节文法

```
文件      = tad_shell(12B) + FMF_MAGIC(9B) + u64 dir_len + u64 base_delta(17) + u8 flag(0x03)
          + member_frames... + FMF_MAGIC(9B) + dir_frame
tad_shell = 03 01 'tad.' + u16 0x0FA0 + a9 0e 09 00          # DB 版本 4000
dir_frame = zstd(level=2, checksum, content_size) of dir_blob
dir_blob  = str folder + u32 n + n*(str name + str ext + 5*u64) + u32 subdirs(0)
member    = zstd(level=16, checksum, content_size, 流式) of raw_member
raw_member= 03 01 'tad.' + u16 0x0EA9 + body
body(数字表)   = u32 n + n*(u32 DBID + slots)              # 无文件尾，恰好到 EOF
body(person)   = (S S S S + u32 qualifier_id + u16 qualifier + u8 form)* + u32 0
S = u32 byte_len + 严格 UTF-8        # 0=空串，0xffffffff=NULL
B = u8     H = u16     V = u8 count + count*(S, u16 field_type, u8 form)
```

帧参数是**反推得到并逐档验证**的：`level=16 + checksum + content_size + 流式写出` 对 800/800 成员复现原始字节；目录帧为 `level=2`。成员版本号 `0x0EA9` 与 DB 版本 `0x0FA0` **不同**，两者不可混用。

## 4. 16 个表类型与 FM27 布局 diff

| 表号 | 实体 | 核心表 | FM24 布局 | FM27 布局 | 变化 | 每成员行数 |
|---:|---|---:|---|---|---|---|
| 0 | AWARD | 0 | `SBSBV` | `SBSBV` | 不变 | 3,902 |
| 2 | CITY | 2 | `SBV` | `SBV` | 不变 | 58,475 |
| 3 | CLUB | 3 | `SBSBSSSBSVH` | `SBSBSSSBSVBHS` | **已变** | 100,432 |
| 5 | CONTINENT | 5 | `SBSSSBSBV` | `SBSSSBSBV` | 不变 | 7 |
| 6 | INJURY | 6 | `SBSBV` | `SBSBV` | 不变 | 136 |
| 7 | MEDIA_SOURCE | 7 | `SB` | `SB` | 不变 | 180 |
| 9 | NATION | 10 | `SBSBSSV` | `SBSBSSV` | 不变 | 251–502 |
| 18 | DERBY | 18 | `SSSSBBBBV` | `SSSSBBBBV` | 不变 | 1,681 |
| 19 | REGION | 19 | `SV` | `SV` | 不变 | 0–28 |
| 21 | STADIUM | 21 | `SSBBV` | `SSBBV` | 不变 | 52,406 |
| 23 | STAGE_NAME | 23 | `SBSBSBV` | `SBSBSBV` | 不变 | 288 |
| 25 | COMP | 25 | `SBSBSV` | `SBSBSV` | 不变 | 8,084–8,093 |
| 35 | PLAYER_TYPE | 35 | `BBV` | `BBV` | 不变 | 924 |
| 47 | LOCAL_REGION | 47 | `SBSBV` | `SBSBV` | 不变 | 2,532 |
| 56 | AGREEMENT | 56 | `SBSBB` | `SBSBB` | 不变 | 6 |
| person_names | PERSON_NAME_LEXICON | — | `same` | `SSSS + u32 qualifier_id + u16 qualifier + u8 form` | 不变 | 0–597,824 |

**唯一变化是表 3（CLUB）**：FM24 `SBSBSSSBSVH`（11 槽）→ FM27 `SBSBSSSBSVBHS`（13 槽），即在原尾部国家序号 `H` **之前插入一个 `B`**、并在**末尾追加一个 `S`**。用 FM24 布局解析 FM27 的 50 个表 3 成员时有 **25/25** 个立刻越界或 UTF-8 失败（首个失败行见 JSON `t3_fm24_layout_divergence`），换成新布局后 50/50 逐字节闭合。

新增 3 个槽位的证据（全部来自 25 个语种 x 2 档的完整行集合）：

- **槽 10 `B`**：取值仅 `0`/`1`。仅在 `lang_db` 的**英语成员**中非零（8,212 行），其中 8,013 行 DBID ≥ 2,000,000,000；`lang_db_general`（女足二队联赛名称档）394 行里 184 行为 `1`。与简体中文成员交叉比对：`B=1` 的 8,212 行中 524 行中文名含「女」，而 `B=0` 的 92,220 行仅 36 行含「女」（均为「女王公园」等专名）。故按 **女队标志（1=女队）** 记录，证据级别 L2（统计相关性），非反汇编确证，标 `held`。
- **槽 11 `H`**：**国家序号**，索引 t9 NATION 的行序（英语 251 条）。全部 2,464,675 个非 `0xffff` 取值 **100% 落在 0..249**；俱乐部 679/602 → 序号 139 → England(765)，1736 → 170 → Spain(796)，915 → 145 → Germany(771)，与人工核对一致。`0xffff` 出现 46,125 次（=无国家）；英语成员 100,432 行中 98,587 行非 `0xffff`。
- **槽 12 `S`**：**次要显示名**。`lang_db` 的 25 语种合计仅 2,418 行非空（占表 3 全部 5,021,600 行的 0.048%），其余为空串。例：`SC Preußen Münster` → `Preußen Münster`、`Hellas Verona FC` → `Hellas Verona`、`RSC Templeuvois` → `RSC Pâturageois`。语义按 **备用/简短展示名** 记录，标 `held`。

## 5. 重点实体中/英/日/韩/西/德/法/俄 译名抽样（语义闸门）

下表每个单元格都是解码出的原值，并与人工核对的期望值做硬断言（`EXPECT` 表）。

| 实体 | 表 | DBID | English | 简体中文 | 繁體中文 | 日本語 | 한국어 | Español | Deutsch | Français | Русский |
|---|---|---:|---|---|---|---|---|---|---|---|---|
| 国家：英格兰 | 9 | 765 | England | 英格兰 | 英格蘭 | イングランド | 잉글랜드 | Inglaterra | England | Angleterre | Англия |
| 国家：西班牙 | 9 | 796 | Spain | 西班牙 | 西班牙 | スペイン | 스페인 | España | Spanien | Espagne | Испания |
| 国家：中国 | 9 | 110 | China PR | 中华人民共和国 | 中華人民共和國 | 中国 | 중국 | China | China | Chine | Китай |
| 国家：巴西 | 9 | 1651 | Brazil | 巴西 | 巴西 | ブラジル | 브라질 | Brasil | Brasilien | Brésil | Бразилия |
| 国家：阿根廷 | 9 | 1649 | Argentina | 阿根廷 | 阿根廷 | アルゼンチン | 아르헨티나 | Argentina | Argentinien | Argentine | Аргентина |
| 国家：德国 | 9 | 771 | Germany | 德国 | 德國 | ドイツ | 독일 | Alemania | Deutschland | Allemagne | Германия |
| 俱乐部：曼联 | 3 | 680 | Manchester United | 曼联足球俱乐部 | Manchester United | Manchester United | 맨체스터 유나이티드 | Manchester United | Manchester United | Manchester United | Manchester United |
| 俱乐部：利物浦 | 3 | 676 | Liverpool | 利物浦足球俱乐部 | Liverpool | Liverpool | 리버풀 | Liverpool | Liverpool | Liverpool | Liverpool |
| 俱乐部：皇家马德里 | 3 | 1736 | R. Madrid | 皇家马德里 | R. Madrid | R. Madrid | 레알 마드리드 | R. Madrid | R. Madrid | R. Madrid | R. Madrid |
| 俱乐部：巴塞罗那 | 3 | 1708 | Barcelona | 巴塞罗那 | Barcelona | Barcelona | 바르셀로나 | Barcelona | Barcelona | Barcelone | Barcelona |
| 俱乐部：拜仁慕尼黑 | 3 | 915 | FC Bayern München | 拜仁慕尼黑足球俱乐部 | FC Bayern München | FC Bayern München | FC 바이에른 뮌헨 | FC Bayern München | FC Bayern München | FC Bayern München | FC Bayern München |
| 俱乐部：阿森纳 | 3 | 602 | Arsenal | 阿森纳足球俱乐部 | Arsenal | Arsenal | 아스날 | Arsenal | Arsenal | Arsenal | Arsenal |
| 俱乐部：切尔西 | 3 | 630 | Chelsea | 切尔西足球俱乐部 | Chelsea | Chelsea | 첼시 | Chelsea | Chelsea | Chelsea | Chelsea |
| 俱乐部：尤文图斯 | 3 | 1139 | Juventus | 尤文图斯足球俱乐部 | Juventus | Juventus | 유벤투스 | Juventus | Juventus | Juventus | Juventus |
| 联赛：英超 | 25 | 11 | Premier League | 英格兰超级联赛 | Premier League | プレミアリーグ | 잉글랜드 프리미어 리그 | Premier League | Premier League | Premier League | Premier League |
| 联赛：西甲 | 25 | 67 | Spanish First Division | 西班牙足球甲级联赛 | Spanish First Division | スペイン第1ディビジョン | 스페인 프리메라 디비전 | Primera División española | Spaniens First Division | Première Division d'Espagne | Spanish First Division |
| 联赛：德甲 | 25 | 22 | Bundesliga | 德国足球甲级联赛 | Bundesliga | ブンデスリーガ | 독일 분데스리가 | Bundesliga | Bundesliga | Bundesliga | Bundesliga |
| 联赛：意甲 | 25 | 32 | Italian Serie A | 意大利足球甲级联赛 | Italian Serie A | イタリアセリエA | 이탈리아 세리에 A | Serie A italiana | Serie A | Italian Serie A | Italian Serie A |
| 杯赛：欧冠 | 25 | 1301394 | UEFA Champions League | 欧洲冠军联赛 | UEFA Champions League | UEFA Champions League | UEFA Champions League | UEFA Champions League | UEFA Champions League | UEFA Champions League | UEFA Champions League |
| 球场：伯纳乌 | 21 | 1056 | Santiago Bernabéu | 圣地亚哥·伯纳乌球场 | Santiago Bernabéu | Santiago Bernabéu | 산티아고 베르나베우 | Santiago Bernabéu | Estadio Santiago Bernabéu | Santiago Bernabéu | Santiago Bernabéu |
| 球场：诺坎普 | 21 | 1040 | Camp Nou | 诺坎普球场 | Camp Nou | Camp Nou | 캄프 누 | Camp Nou | Camp Nou | Camp Nou | Camp Nou |
| 球场：老特拉福德 | 21 | 680 | Old Trafford | 老特拉福德球场 | Old Trafford | Old Trafford | 올드 트래포드 | Old Trafford | Old Trafford | Old Trafford | Олд Трэффорд |
| 球场：安菲尔德 | 21 | 676 | Anfield | 安菲尔德球场 | Anfield | Anfield | 앤필드 | Anfield | Stadion an der Anfield Road | Anfield | Энфилд |
| 城市：曼彻斯特 | 2 | 100062 | Manchester | 曼彻斯特 | Manchester | マンチェスター | 맨체스터 | Manchester | Manchester | Manchester | Манчестер |
| 城市：伦敦 | 2 | 100023 | London | 伦敦 | London | ロンドン | 런던 | Londres | London | Londres | Лондон |
| 城市：马德里 | 2 | 341 | Madrid | 马德里 | Madrid | マドリード | 마드리드 | Madrid | Madrid | Madrid | Мадрид |

`person_names` 是**文本键**词典（首串为键，非 UID），不参与上表的 UID 联接；它承载人名转写（例：简体中文成员 597,824 行，繁中 31,203 行，日文 24,156 行）。

## 6. Roundtrip Stage 1 — 无损重编码

- 800/800 解压成员用解析值重编码后**逐字节等于**原解压字节（`rebuilt == raw`）。
- 800/800 成员 `diff = 游标 - 边界 = 0`（不跳任何字节，footer/终止符全部消费）。
- 2/2 归档的**整个 `.dat` 容器**（壳 + 数据区 + TOC + 目录帧）由成员帧重建后与原文件**逐字节一致**，含 SHA-256 相同。

## 7. Roundtrip Stage 2 — 变长中文译名修改 + 整档重打包

### `lang_db.dat`

- 源：`<game-root>\Football Manager 27 v27.0.1\shared\data\database\db\2700\2700_fm\lang_db.dat`（3 处补丁）
- 补丁档：`<fm27-db>\scratch\w1_05_lang\out\patched\lang_db_patched.dat`（90,962,247 B，较源 +114 B）
- 补丁档 SHA-256：`0346bf1fe34fb38f5bef9f6bfafa205d…`
- 独立回读：3/3 个补丁成员取值命中；397/397 个未改成员的压缩帧与源文件逐字节相同；全部 400 成员回读 `diff == 0` 且重编码一致。

| 语言 | 表 | DBID | 槽 | 修改前 | 修改后 | UTF-8 字节 | 成员字节 |
|---:|---:|---:|---:|---|---|---:|---|
| 1000002 | 3 | 680 | 0 | 曼联足球俱乐部 | 曼彻斯特联足球俱乐部（W1-05 变长回写测试） | 21 → 60 | 8,748,729 → 8,748,768 |
| 1000002 | 25 | 11 | 0 | 英格兰超级联赛 | 英格兰足球超级联赛（W1-05 变长回写测试） | 21 → 57 | 641,866 → 641,902 |
| 1000003 | 9 | 765 | 0 | 英格蘭 | 英 | 9 → 3 | 25,898 → 25,892 |

补丁覆盖了 **变长增长**（两次）与 **变长收缩**（`英格蘭` 9B → `英` 3B）两种方向；重打包后目录偏移、成员压缩尺寸、TOC 与目录帧全部按新尺寸重算，未改成员保持原压缩帧不变，因此可证明「只有目标行改变」。

## 8. 复算

```powershell
py -V:3.12 -B scripts/w1_05_lang_db.py --build
py -V:3.12 -B scripts/w1_05_lang_db.py --selftest
py -V:3.12 -B scripts/w1_05_lang_db.py --lookup 3 680
```

输入 `.dat` 只读；解压、重编码、重打包全部在内存/`scratch/w1_05_lang/out/` 内进行。
`--selftest` 重算全部行并比对已落盘产物，不写任何文件。

