# FM24 容器规格统一文档（CONTAINER_SPEC）

状态：汇总本工作区已实证的 FM24 容器家族规格。只收录有字节证据的内容；未确认处标"未解"并链接对应报告章节。本文是对外文档（开源候选），措辞按 opensource/repo/docs 同等严谨度：不把自家复读升格为"验证通过"，不把观察升格为定义。

证据等级口径沿用 [README"证据等级口径"](../README.md)（L1 构造字节/自家解码器复读、L2 与独立参照等值、L3 exe 静态证据 VA、L4 游戏或编辑器实际加载）。**本文所有条目均无 L4**（工作区 L4 当前为 0 项，见 README"用户实测清单"）。

- 普查基线：`reports/qa/CONTAINER_CENSUS.md` / `.json`（游戏 `data/` 3,861 文件按首 9 bytes 魔数归类 + 1,092 个存档成员；b24）。
- 复跑入口：`scripts/run_regression.py`（一键回归套件，基线 `reports/qa/REGRESSION_BASELINE.json`，己23）。
- 普查/自检脚本：`scripts/modding_census_containers.py`、`scripts/modding_census_selftest.py`（只调用，不修改）。

## 0. 家族总览（魔数按首 9 bytes，普查口径）

| # | 家族 | 首 9 bytes 魔数 | data/ 中文件数 | 典型位置 | 用途 |
|---|---|---|---:|---|---|
| 1 | `fmf.` 资源包 | `02 01 "fmf." 08 00 00` | 34 | `comp editor.fmf`、`game/graphics.fmf`、`sitoolkit.fmf` 等 | 未加密资源归档（XML/图片/模板等） |
| 2 | `afe.` editor-data 档案 | `02 01 "afe." 08 00 00` | 2（`Stadium improvements.fmf`、`game/ads.fmf`） | 游戏官方档案 + 用户 editor data | 每成员 AES-128-CTR 加密的档案容器 |
| 3 | `afe.` block-Zstd 变体 | `02 01 "afe." 08 00 00` | （ ads.fmf，归入上行的 2 个之一） | `game/ads.fmf` | 加密 AFE，但目录/成员为长度前缀 Zstd block 序列 |
| 4 | `fmf.` 存档容器 | `02 01 "fmf." 08 00 00` | 0（仅用户存档 `.fm`） | `Documents/.../games/*.fm` | 未加密存档外壳，成员为 `.dat`/`.cmt` Zstd 帧 |
| 5 | `cbd.` DBC | `03 01 "cbd." vv mm` | 35（散装）+ FMF 成员若干 | editor data、`data/db/*/dbc/`、`sicomps/comps.dbc` | 数据库变更/预设容器（多版本多 mode） |
| 6 | `tad.` 数据库档案 | `03 01 "tad." vv vv` | 44 | `database/db/*/2430_fm/*.dat`、存档成员 | 数据库表/元数据/存档成员（多版本） |
| 7 | `tadc` 历史流 | `03 01 "tadc" 03 00` | 10 | `pl_hist_dt.dat`、`non_pl_hist_dt.dat` | 串联 Zstd 帧的人物历史载荷 |
| 8 | `tmc.` 变更记录 | `03 01 "tmc." vv vv` | 0（仅存档成员） | 存档 `person_db_changes.cmt`、`*_dt.cmt` | 存档侧数据库变更记录 |
| 9 | `moa.` AOM 成员 | `03 01 "moa." 04 00` | （FMF 成员，非独立文件） | 档案内 `_data/details.aom` | editor-data 档案显示名元数据 |
| 10 | `mkp.` 比赛包 | `03 01 "mkp." 00 00` | 1 | `game_simulation/test match/match.pkm` | **未解**（仅魔数已知） |

魔数公共形状观察：`byte0` = `02`（资源/档案容器族）或 `03`（数据容器族），`byte1` = `01`；两者语义未解（观察分组，L1）。`byte2..5` = ASCII 4CC 家族标签（`fmf.`/`afe.`/`cbd.`/`tad.`/`tmc.`/`moa.`，`tadc`/`mkp.` 无点）；`fmf./afe.` 后为 `u16le 版本 8 + 00`，`cbd./tad./tmc.` 后为 `u16le 版本` 再接 `u8 mode` 或直接连 payload。**不要以扩展名推断家族**：`.fmf` 扩展名同时覆盖家族 1/2/3/4（[AFE_FORMAT.md](editor_fmf/AFE_FORMAT.md)）。

---

## 1. `fmf.` 资源包（未加密 resource FMF）

**魔数**：`02 01 66 6d 66 2e 08 00 00` = `02 01 "fmf." 08 00 00`（L1，34/34 普查样本）。

**结构**（L1，`modding_editor_fmf_crypto.parse_archive` / `modding_read_fmf.DirectoryReader` 对 34 个官方包全部目录解析成功）：

| 偏移 | 大小 | 内容 |
|---|---:|---|
| `0x00` | 9 | 文件头（见上） |
| `0x09` | 8 | u64：`9 + value` = 尾部目录 marker 绝对偏移 |
| `0x11` | 8 | u64：`9 + value` = 成员数据区基址（data_base） |
| 数据区 | … | 成员原样字节（**无加密、无逐成员信封**；成员可为 Zstd block 压缩序列） |
| 尾部 | 9 + 帧 | 第二个 `02 01 "fmf." 08 00 00` marker + 单个 Zstandard 目录帧（延伸到 EOF） |

目录 wire 格式：递归目录节点 = `u32le 名称长度 + UTF-8 目录名`、`u32le 文件数`、文件条目、`u32le 子目录数`、子节点。文件条目 = `u32le 名称长 + UTF-8 名称`、`u32le 扩展名长 + UTF-8 扩展名`、40 字节固定区 `u64le offset（相对 data_base）/ packed_size / size / time1 / time2`。资源包成员因 block 压缩 `packed_size ≠ size`（L1；资源包目录/成员边界校验全部通过）。

已知变体：**无加密层**；成员本身可为 `u32` 长度前缀的 Zstd block 序列（如 `simatchviewer_uncompressed.fmf` 则为未压缩成员）。普查到 34 个（最大 `game/graphics.fmf` 37,227 成员、`sitoolkit.fmf` 15,508 成员）。

读写器：`scripts/modding_read_fmf.py`（DirectoryReader）、`scripts/modding_editor_fmf_crypto.py`（外层 parser 接受 `fmf.`，只解析校验目录/成员边界）、`scripts/modding_extract_xml_packs.py`（批量抽文本资源）。**无写入器**。

证据报告：[CONTAINER_CENSUS.md](qa/CONTAINER_CENSUS.md)（34 个逐一成员数）、[AFE_FORMAT.md](editor_fmf/AFE_FORMAT.md) §"fmf. 资源包变体"。

## 2. `afe.` editor-data 档案（AES-128-CTR 加密）

**魔数**：`02 01 61 66 65 2e 08 00 00` = `02 01 "afe." 08 00 00`（L1，12 份用户档案 + 官方 `Stadium improvements.fmf`）。

**文件头**（L1）：

| 绝对偏移 | 大小 | 含义 |
|---|---:|---|
| `0x00` | 9 | AFE 签名/版本字段 |
| `0x09` | 8 | u64：`9 + value` = 尾部 TOC 绝对偏移 |
| `0x11` | 8 | u64：`9 + value` = 成员数据区基址（观测 26） |
| `0x19` | 1 | 选项字节，语义未解（观测 `00`） |

**尾部 TOC**：绝对偏移处不是 `afe.` 而是 `02 01 "fmf." 08 00 00` + 单个 Zstandard 目录帧（到 EOF）；目录 wire 格式与资源包相同。

**成员**：每成员 40 字节明文信封 + 密文 body：

| envelope 偏移 | 大小 | 含义 |
|---|---:|---|
| `0x00` | 4 | u32le key 长度（观测恒 16） |
| `0x04` | 4 | u32le IV 长度（观测恒 16） |
| `0x08` | 16 | AES-128 key |
| `0x18` | 16 | AES-CTR 初始 counter/IV |
| `0x28` | size | AES-128-CTR 密文 body |

要点（L1 解密 36/36 成员 + 12 份 JPEG 完整图像解码；L3 exe 侧例程）：密钥就在文件里，**无全局密钥**；CTR 不改变长度、无 padding；头部无 tag/MAC，格式本身不提供可验证完整性。目录每项精确满足 `packed_size = size + 40`（AFE_FORMAT：12 份用户样本 ×3 项全部满足）。写侧 key/IV 由 exe 内 64 位 LCG/PCG 风格递推生成（`sub_1415F7F50`，乘数 `0x5851F42D4C957F2D`、增量 1），seed 熵源未解（[AFE_FORMAT.md](editor_fmf/AFE_FORMAT.md) §静态证据）。

成员类型：`.dbc`（解密后为家族 5 的 DBC）、`.jpg`、`.aom`（家族 9）。官方 `Stadium improvements.fmf` 同构，16,024 条 `db_changes` 全部消费（L1，[DBC_FIELD_ROOTCAUSE.md](editor_fmf/DBC_FIELD_ROOTCAUSE.md)）。

读写器：读 `scripts/modding_editor_fmf_crypto.py`（`parse_archive`/`decrypt_body`）；写 `scripts/modding_editor_fmf_write.py`（随机 key/IV 重打包，自校验复读 3/3 成员逐字节相同 = L1；`--generate-aom` 可从零造 AOM 成员）。

证据报告：[AFE_FORMAT.md](editor_fmf/AFE_FORMAT.md)、[CONTAINER_CENSUS.md](qa/CONTAINER_CENSUS.md)、验证清单 `reports/editor_fmf/index.json`、`reports/editor_fmf/repacked/*.verification.json`。

## 3. `afe.` block-Zstd 变体（仅 `game/ads.fmf`）

**魔数**：文件头仍为 `02 01 "afe." 08 00 00`；但目录帧与成员 body 都是 **`u32` 长度前缀的 Zstandard block 序列**，不是普通 AFE 的单一目录 Zstd 帧 / 等长密文。每成员仍带 40-byte AES 信封（L1，b24 内存方式解密+解块验证，未落盘）。

定位：**加密资源包例外**——不应归入普通未加密 `fmf.` 资源包，也不入普通 AFE 单帧目录路径。普查中由 `modding_census_containers.py` 内置的独立只读 block reader 处理（2 个成员解密解块成功，不含 `chcd/db_changes`）。

读写器：`scripts/modding_census_containers.py`（只读，内存验证）。**无独立提取器/写入器**（未解：block 目录的完整 wire 规格未单独建档）。

证据报告：[AFE_FORMAT.md](editor_fmf/AFE_FORMAT.md) §"fmf. 资源包变体与 game/ads.fmf"、[CONTAINER_CENSUS.md](qa/CONTAINER_CENSUS.md)。

## 4. `fmf.` 存档容器（save `.fm`）

**魔数**：`02 01 "fmf." 08 00 00`，与资源包同魔数；区分依据是成员内容（`.dat`/`.cmt` Zstd 帧）与无 AES 信封（L1，4 份真实存档 4,460 成员全通过）。

**结构**（L1，[SAVE_FORMAT.md](save_decode/SAVE_FORMAT.md)）：

| 位置 | 内容 |
|---|---|
| `0x00` | 9 字节头（同资源包） |
| `@9` u64 | `9 + value` = 尾部目录 marker 绝对偏移（观测 25,263,319） |
| `@17` u64 | `9 + value` = data base（观测 26） |
| `@25` byte | 观测 `0x03`；**不是**叶成员数（目录 1,092 项），语义未解 |
| 成员区 | 每成员一个直接 Zstd 帧（checksum flag 开、`window_size=1,048,576`、`dict_id=0`、content size 未声明）；无 AES 信封 |
| 尾部 | `02 01 "fmf." 08 00 00` marker + Zstd 目录帧延伸到 EOF（marker 前 9 bytes 属于末成员帧尾部，不是独立 footer） |

目录 wire 格式与资源包一致；成员数据区无空洞、无重叠（4/4 样本）。**外层无 archive 级 hash**；帧 checksum 只是内容校验，不是签名（改档风险边界见 SAVE_FORMAT.md §完整性与改档风险）。

成员：1,092 项（`.dat` 1,082 + `.cmt` 10），成员内部多为家族 6/8 的 `tad.`/`tmc.` 载荷。

读写器：`scripts/modding_read_save.py`（`--list`/`--toc`/`--extract`；`--toc` 全成员解压校验，4,460/4,460 通过）。**无存档写入器**。

证据报告：[SAVE_FORMAT.md](save_decode/SAVE_FORMAT.md)、`reports/save_decode/toc/*.toc.json`、[CONTAINER_CENSUS.md](qa/CONTAINER_CENSUS.md) §大连人存档成员。

## 5. `cbd.` DBC —— editor-data 变更容器（v6 mode0 为主）

**魔数**：`03 01 "cbd." vv mm`；editor-data 主形态 `03 01 63 62 64 2e 06 00 00`（v6 mode0）。

### 5.1 外壳（v6 mode0）

| 偏移 | 大小 | 内容 |
|---|---:|---|
| `0x00` | 2 | `03 01`（DBC 头标记，内部意义未完全确定） |
| `0x02` | 4 | ASCII `cbd.` |
| `0x06` | 2 | u16le 版本 = 6 |
| `0x08` | 1 | mode = 0 |
| `0x09` | … | 单个 Zstandard frame → `chcd` payload |

### 5.2 `chcd` payload 顶层（L1：12/12 样本完整消费至 EOF）

```text
u32 root_count_or_version_word（观测 5–8，语义未解）
"chcd" 01 18
u32 db-change 记录数（与末尾扁平记录表相等）  u32 reserved（观测 0）
根属性区（record/list + 标量；self = 文件记录列表）
… 版本/描述/标志/规则元数据等根属性 …
u32 记录数（重复）
每条 db_changes 记录：u32 field_count + 有序字段（4 字节字段码 + 0x01 + 类型化值）
```

record/list 边界显式：wire `0x0a`=record（u32 字段数）、`0x0b`=list（u32 项数）。字段码为 4 字节（小端存储、语义名 = 大端 ASCII 解释；短码右补空格）；`property` = 字段四字符码大端打包（`0x53736473="Ssds"`，L1/L2 见 [PROPERTY_MAP.md](editor_gen/PROPERTY_MAP.md)）。值类型表（0x01 标记后 1 字节类型码）：`0x00` null、`0x01` int32、`0x02` uint32、`0x03` boolean、`0x04` opaque4、`0x0a` record、`0x0b` list、**`0x0d` opaque4（语义未解；官方散装 game DBC 语料 15 个文件共 3,735 处按 4-byte 读取后全部完整消费）**、`0x0f` 64-bit、`0x11` compact byte、`0x12` uint16、`0x13` byte、`0x15` u32、`0x18` u64、`0x19` float32、`0x1a` UTF-8 string（u32 长度+字节）、`0x20` opaque4 日期打包（`u32 = 2*year<<16 | 闰年感知 day_of_year<<8 | time_code=(分钟-345)/15`，L1+L2 见 [FMEDIT.md](FMEDIT.md)）。未解：header 首 u32、root prefix indices、`0x04/0x13/0x18` 完整语义、`database_table_type` 全局映射（[DBC_FORMAT.md](editor_fmf/DBC_FORMAT.md) §6）。

### 5.3 已知外壳/成员变体

- **v6 mode1**（`data/db/*/dbc/permanent/*.dbc`，25 个散装）：40-byte AES-128-CTR 信封 + Zstd；部分样本 Zstd 前另有 4-byte 前缀。payload 仍是 `chcd`（`japan wages 1.dbc` 13 条记录 payload 字节级复刻成立；容器层不声称 byte-exact，因源为 mode1、验证输出为 mode0）。**信封 key 来源未解**（非 AFE 的 in-file envelope）。
- **v5 mode0**（9 个散装）：偏移 9 为 zlib。payload 结构未解，不支持。
- **v4 mode2**（`sicomps/comps.dbc`）：普查/探测按 9-byte 窗口归类为 `03 01 "cbd." 04 00 02`（version=4、mode=2，见 `dbc_probe.json`）；实测字节显示偏移 8 起即为完整内嵌 `02 01 "fmf." 08 00 00`（家族 1），1,219 个成员——即该 "mode" 字节与内嵌 fmf. 魔数首字节物理重叠，v4 外壳是否真有独立 mode 字节未解（成员级 v4 头 `03 01 "cbd." 04 00 <mode>` 的 mode 字节在偏移 8、payload 自偏移 9 起，与此外壳布局不同）。
- **成员级 DBC v4 字段流**（comps.dbc 内 `comp_*/nation_*.dbc` 成员，头 `03 01 "cbd." 04 00 <mode>`）：payload = `flags(3B) + root value + [u32 字段数 + 字段…]`；文法与 v6 同族但有差异（`0x05`=float64、`0x0c`=路径字符串、`0x0d/0x11/0x13`=int8——与 v6 的 `0x0d`=opaque4 解释不同，按家族分开处理）。1,178/1,178 字段流成员全字节耗尽（L1）；`ftye`=成员 kind（mode 复述）、`XSvC`=`comps.txt` 第三列 count（L1/L2）。41 个 mode9 `fixtures_*.dbc` = `u32 fixture_index + u32 record_count + 25B 赛程行`。
- 部分散装 DBC 属"不支持的 v5/mode2、压缩或非标准 `chcd` 形状"（20 个，不据此推断）。

读写器：读 `scripts/modding_decode_dbc.py`（v6 mode0 payload；`analyze_editor_dbc.py --extract-expanded` 解外壳）、`scripts/modding_decode_presets.py`（成员级 v4 字段流/fixtures）；写 `scripts/modding_encode_dbc.py`（payload 字节级 12/12；`--reuse-source-frame` 整文件字节级 12/12；canonical 重压缩仅保证 payload 相等、整文件字节不同——同一 payload 可有多种合法压缩表示）。v6 mode1 信封解密/写入器：无（未解）。

证据报告：[DBC_FORMAT.md](editor_fmf/DBC_FORMAT.md)、[DBC_FIELD_ROOTCAUSE.md](editor_fmf/DBC_FIELD_ROOTCAUSE.md)、[PRESET_SEMANTICS.md](editor_presets/PRESET_SEMANTICS.md)、外壳探测 `reports/editor_fmf/dbc_probe.json`、解码索引 `reports/editor_fmf/dbc_decoded/index.json`、编码验收 `reports/editor_fmf/dbc_encoded/{canonical,byte_exact,user_regression_reuse,census_official_fixed,game_cbd_corpus}/index.json`。

## 6. `tad.` 数据库/存档载荷家族

**魔数**：`03 01 74 61 64 2e vv vv`（`03 01 "tad."` + u16le 版本）。**同魔数覆盖多种互不等价的子格式，不能只凭 `tad.` 推断表结构**。

### 6.1 v3569 档案（`client_db.dat` / `server_db.dat` / `lang_update_db.dat`）

偏移 8 起内嵌 resource FMF（家族 1 头 `02 01 "fmf." 08 00 00`）：client 31 项、server 77 项、lang_update 352 项（= 22 语言 × 16）；目录/Zstd 表项边界全部校验通过（L1）。表项解压后为 `03 01 "tad." f1 0d ...` 的表 payload：

- 固定步长表：14 字节 header（count 等）+ rows + 8 字节 footer。**table_21 stadium**：client 38B/行、server 181B/行，48,413 行全表 `rdui==row_index`、`duni` 两 u32 半部相等且唯一，server 行末 38B 与 client 对应行逐字节相同（L1）；server 行 +64 起 8 个 8-byte `Ssds` 槽 = `capc i32@+0 / sage i16@+4 / cond i8@+6 / flags u8@+7`（exis=bit0、seat=bit1、iuse=bit2 反相；L3 `sub_1449A06C0`）。**table_25 competition**：client `14 + 7,047×127 + 8` 精确成立，row+118 重复-u32 duni。table_10 变长未解。
- `name_table_{0,1,2}.dat`（12B metadata 行）/ `name_table_extra_{0,1,2}.dat`（`u32 string_id + u32 len + UTF-8`）配对结构全量验证（L1）；是 name-pool，不是 `(DBID,string)` 字典。
- 语言层行语法：payload `tad.` v3569、offset8 记录数、行首 `u32 DBID + u32 UTF8 len + primary string`；15 表中 14 表精确解码（308/308 文件整文件游走，L1），table18 用 LIS 回退。键空间 = 实体 duni/DBID（[LANG_LAYER.md](dbdat_decode/LANG_LAYER.md)）。
- `summary.dat`（editor 数据库摘要，`tad.` v3569 无内嵌 FMF）：`{u32 count=7, ids 1..7}` + block2（未解）+ 54,086 条 `-1` 分隔记录流（标准 17B 记录 + 扩展记录）+ 收尾段；字节记账精确覆盖 1,648,018B（L1），身份为 L3 静态证据链（`database_summary.cpp` 字符串簇）。字段语义未解。

### 6.2 其它 v3569 / 低版本文件

| 文件 | 版本 | 观察状态 |
|---|---|---|
| `people_db.dat`、`basic_people_db.dat` | v3569 | offset 8 直接 Zstd；结构未解 |
| `pl_hist_index.dat` / `non_pl_hist_index.dat` | v3569 | offset 8 Zstd → `u32 count + (sorted_id,row_index) 对`；player 侧全量验证（515,581 对），non-player 有 sentinel/重复，未解 |
| `pl_hist_id.dat` | v1 | offset 8 起 raw u32 对（515,581 对，相邻范围间距恒 44B，L1） |
| 存档 `memory_pools.dat` | v0 | `u16le entry_count@8` + 重复 `u32 len + UTF-8 pool 名 + u32 value`，465/465 恰好消费到 EOF（L1，四份存档） |
| 存档 `financial_fair_play_manager.dat` | v2 | 10 bytes；仅魔数级观察 |
| 存档 `*_ls.dat`（若干） | v4 | 26 bytes 定形；语义未解 |
| 存档 `humans.dat` | v19 | 1,340 bytes；行格式未解 |
| 存档 `save_game_summary.dat` | v22 | 文本型 `[len][utf8]` 字段（`110,MALE,1,0`、`24.4.2`）；整体 serializer 未解 |
| 存档 `game_info.dat` | v42 | 版本/patch 标记文本；serializer 未解 |
| 存档 `rgman/comp_*.dat` | v498 | 285–17,696 bytes；结构未解 |

证据报告：[DBDAT_FORMAT.md](DBDAT_FORMAT.md)（含证据等级总注）、[LANG_LAYER.md](dbdat_decode/LANG_LAYER.md)、[VARLEN_ROWS.md](dbdat_decode/VARLEN_ROWS.md)（table_3/extra 变长行边界：强假设已证伪，候选片段 84,250/84,259 未闭合）、[SAVE_FORMAT.md](save_decode/SAVE_FORMAT.md)、`reports/dbdat_decode/*.json`。

读写器：`scripts/modding_read_dbdat.py`（`--list-tables/--scan/--lookup/--inspect`）、`scripts/modding_read_summary.py`、`scripts/modding_db_names.py`（DBID→本地化名，base∪update 合并）、`scripts/lang_update_layer.py` + `scripts/lang_layer_probe.py`（语言层）、`scripts/modding_club_stadium.py`、`scripts/modding_varlen_rows.py`。**无写入器**。

## 7. `tadc` 历史载荷流

**魔数**：`03 01 74 61 64 63 03 00` = `03 01 "tadc" 03 00`（8 字节头），偏移 8 起为**多个串联 Zstd 帧**（普查 9-byte 组键 `030174616463030028` 的末字节 `28` 即 Zstd magic 首字节）。全流可解压（`pl_hist_dt.dat` 5 份 + `non_pl_hist_dt.dat` 5 份，共 10 个文件；player 侧解压 198,695,332B，尾部余 44B 与 index/id 链条对齐，L1）。帧内 history record 字段语义未解；`tadc` 标签 helper 有 L3 候选（editor.exe `sub_144049A84` 比较 `tadc`），未追到载入调用链。

读写器：`scripts/modding_read_dbdat.py`（帧解压与 index/id/dt 链路验证）。**无写入器**。

证据报告：[DBDAT_FORMAT.md](DBDAT_FORMAT.md) §历史索引、[VARLEN_ROWS.md](dbdat_decode/VARLEN_ROWS.md)。

## 8. `tmc.` 存档变更记录（`.cmt`）

**魔数**：`03 01 "tmc." vv vv`；观测版本 v3569（存档内；`data/` 中为 0 个，仅存档成员）。payload 开头 `u32 header_count` 后是**与 DBC 共用编码族的记录流**：`0x01 0x0a record + u32 字段数`，每字段 4 字节码 + `0x01 + 类型化值`。`person_db_changes.cmt` 10,646/10,646 条完整消费到 EOF（L1）；统一外层字段序列 `yttd/inud/ytrp/lvwn/srev/CApU`（逻辑名 `dtty/duni/prty/nwvl/vers/UpAC`），`nwvl` 主要是 UTF-8 string。与 DBC `chcd` 变更信封的字段序列不同、magic 不同，**不能互换**；`UpAC` 含义未解；`.cmt` 的应用语义未解。

读写器：无独立脚本；解码经 `modding_decode_dbc.PayloadReader` 同族 typed-value 逻辑（SAVE_FORMAT 记录），成员提取用 `scripts/modding_read_save.py --extract`。证据：[SAVE_FORMAT.md](save_decode/SAVE_FORMAT.md) §person_db_changes、`reports/save_decode/integrity_cmt_assessment.json`。

## 9. `moa.` AOM 成员（`_data/details.aom`）

**魔数**：`03 01 6d 6f 61 2e 04 00` = `03 01 "moa." 04 00`（8 字节，u16 version=4；无第 9 字节）。AFE/FMF 内的独立明文结构成员（外层仍被 AES 包装，L1）。

| 偏移 | 大小 | 内容 |
|---|---:|---|
| `0x00` | 6 | `03 01 "moa."` |
| `0x06` | 2 | u16le version = 4 |
| `0x08` | 4+31 | u32le handler 长度 + `LEAGUE_DATA_UPDATE_TYPE_HANDLER`（31B 固定串） |
| `0x2b` | 4+N | u32le 显示名长度 + 显示名（13/13 与 FMF 目录根名一致，L1） |
| 之后 | 10 | `00`×10 固定零值区（语义未解） |
| 之后 | 16 | `ff`×16 固定 sentinel（语义未解） |
| 之后 | 4+N | 作者/配置标签（观测 `VAN♂`/`priority76`/`ENOCH`） |
| 末尾 | 13 | `01 00 01 00 02 + u32le profile-ID 候选 + 01 00 10 01`（业务含义未解） |

长度公式 `90 + len(显示名 UTF-8) + len(作者标签 UTF-8)` 精确成立（L1，13/13 样本）。读写器：`scripts/modding_editor_fmf_write.py`（AOM parser + `--generate-aom` 从零生成，往返结构自洽）。证据：[AOM_FORMAT.md](editor_fmf/AOM_FORMAT.md)、`reports/editor_fmf/generated/aom-from-zero.fmf.verification.json`。

## 10. `mkp.` 比赛包（未解）

**魔数**：`03 01 6d 6b 70 2e 00 00 09`（普查唯一 1 个文件：`game_simulation/test match/match.pkm`）。解释为 `03 01 "mkp." + u16 版本 0 + byte 0x09`，仅魔数级观察；结构、payload、读写器**全部未解**。证据：[CONTAINER_CENSUS.md](qa/CONTAINER_CENSUS.md) `unknown_magic_groups` / `CONTAINER_CENSUS.json`。

---

## 11. 跨家族共性

- **Zstandard** 是所有压缩层的统一依赖：目录帧（fmf./afe./save）、成员帧（save）、payload 帧（cbd v6 mode0）、block 序列（资源包成员、ads.fmf、tadc）。工作区用 `tools/python` 的 zstandard 0.25.0 复现。
- **字段码/property 体系**：4 字符码小端存储、语义名大端 ASCII（`0x53736473="Ssds"`）；v6 chcd 与 v4 预设字段流同族但不等价（同名碰撞：`indx`/`cash`/`curr`/`date`）。
- **日期打包**：`0x20` opaque4 = `2*year<<16 | day_of_year<<8 | time_code`（闰年感知、月 1 基、15 分钟粒度 time_code 起点 03:45）。
- **同魔数不同家族**：`fmf.` 同时是资源包/存档外壳/AFE 尾部目录 marker；`cbd.` 版本+mode 组合决定 payload 解析路径；`tad.` 版本决定子格式。**任何解析都应先看 9B 魔数再看版本/mode，最后看 payload 自描述结构（`chcd`/内嵌 FMF/字段流）**。

## 12. 总对照表：家族 × 版本/mode × 读写支持矩阵

| 家族 | 版本.mode | 观测样本 | 读（目录/成员） | 读（payload/记录） | 写 | 写字节级 | 证据等级 |
|---|---|---|---|---|---|---|---|
| fmf. 资源包 | 08 00 00 | 34 个官方包 | 全部可读（目录+边界校验） | 成员原样/解块按需 | 无写入器 | — | L1 |
| afe. editor-data | 08 00 00 | 12 用户 + 官方 Stadium improvements | 36/36 成员解密 | .dbc/.jpg/.aom 全解 | afe. 写入器（随机 key/IV） | 成员逐字节 3/3（L1）；整档 SHA 随 key/IV 变化，不追求 | L1（+L3 例程） |
| afe. block-Zstd 变体 | 08 00 00 | game/ads.fmf（2 成员） | 内存解密+解块通过 | 未建独立解析器 | 无 | — | L1（抽样 1 文件） |
| fmf. 存档 | 08 00 00 | 4 份真实存档 4,460 成员 | `--toc` 全成员解压校验 4,460/4,460 | 成员为 tad./tmc. 载荷（见各自行） | 无（改档风险未解） | — | L1 |
| cbd. v6 mode0 | 06.00 | 12 用户 + 官方 + 散装若干 | — | chcd 12/12 + 官方 16,024 条完整消费 | encode_dbc | payload 12/12 字节级；整文件 `--reuse-source-frame` 12/12；canonical 重压缩仅 payload 相等 | L1（+L2 XML 对照） |
| cbd. v6 mode1 | 06.01 | 散装 25 个（含 japan wages 1） | 外壳识别 | payload chcd（官方散装 15 个完整解析 + 附加样本 `japan wages 1`） | 仅 payload（输出 mode0） | payload 字节级 1/1；容器不 byte-exact（信封未解） | L1 |
| cbd. v5 mode0 | 05.00 | 散装 9 个 | 外壳识别（zlib） | 未解 | 无 | — | L1（外壳观察） |
| cbd. v4 mode2 外壳 | 04.02 | sicomps/comps.dbc | 内嵌 FMF 1,219 成员解出 | 见成员级行 | 无 | — | L1 |
| cbd. 成员 v4 字段流 | 04.mm | 1,178 字段流 + 41 fixtures | — | 1,178/1,178 全字节耗尽；fixtures 25B 行 | 无 | — | L1（文法）；L2（XSvC） |
| tad. v3569 内嵌 FMF 档案 | f1 0d | client/server/lang_update | 目录+表项全边界校验 | table_21/25 全表、name_table 全量、语言层 14/15 表；table_3/10/24 部分；people_db 未解 | 无 | — | L1（+L2 坐标/名称、L3 helper） |
| tad. summary.dat | f1 0d | 1 个 | — | 布局字节记账精确覆盖；字段语义未解 | 无 | — | L1（+L3 身份） |
| tad. 存档成员 v0/v4/v19/v22/v42/v498 | 各自 | 存档抽样 16 项 | — | v0 全量消费；v2/v4 仅定形观察；v19/v22/v42/v498 未解 | 无 | — | L1（v0）；其余魔数级 |
| tadc | 03 | pl/non_pl_hist_dt ×10 | — | 全流解压；record 语义未解 | 无 | — | L1 |
| tmc. | f1 0d | 存档 10 个 .cmt | — | person_db_changes 10,646/10,646 完整消费 | 无 | — | L1 |
| moa. | 04 | 13 个明文样本 | — | 结构 13/13 一致 | `--generate-aom` 内存生成 | 结构自洽（往返复读） | L1 |
| mkp. | 00 | 1 个 | 未解 | 未解 | 无 | — | L1（魔数观察） |

"读（payload/记录）"列中未解项即该家族的当前能力边界；所有"写"均为工作区自有写入器的构造字节（L1），无任何产物经过 L4（游戏/编辑器实际加载）验收。

## 13. 未解汇总（跨家族）

1. `02 01` / `03 01` 头两字节的语义；afe. 选项字节 `0x19`；AFE key/IV 的 seed 熵源（`sub_141758450` 间接指针）。
2. ads.fmf block-Zstd 目录的完整 wire 规格（仅内存验证 1 文件）。
3. chcd header 首 u32 与 root prefix indices；`0x04/0x13/0x18` 语义；`database_table_type` 全局映射；v6 mode1 信封 key 来源；v5 payload。
4. tad.：game_db（存档）表目录；table_10/3/24 及全部 extra 行 serializer；people_db；summary 记录字段语义；存档成员 v19/v22/v42/v498。
5. tadc 帧内 history record 字段；tmc `UpAC` 与应用语义；mkp. 全部；AOM 零值区/sentinel/trailer 业务含义。
6. 全部写入产物的 L4 验收（README"用户实测清单"）。

## 附：tmc. 家族的独立第二解码器（2026-11-15 收官合并）

§8 的 `tmc.` 变更记录另有一个独立实现：`reports/strongai_save/scripts/analyze_tmc_semantics.py`（输出 `reports/strongai_save/reports/cmt_decoded.jsonl` 10,646 条、`cmt_semantics.json`、`cmt_summary.json`），与本仓 `modding_read_save.py` 的 typed-value reader 互相印证；4 存档 CMT 解码哈希一致（版本级共享覆盖层）。两实现的字段切分/嵌套记录语义一致，可互为回归对照。
