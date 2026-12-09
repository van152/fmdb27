# HANDOFF_B45 — lsop 2/4/5 语料搜捕 + 开源包清单核对

**分支**：`work/b45-lsop-corpus`（起点 `a5047bd`）
**任务书**：`prompts/b45_lsop_corpus.txt`
**回归**：`py -V:3.12 -I scripts/run_regression.py` → **12 / 12 PASS**（189.3s）
**检查点**：`tmp_b45/PROGRESS.md`

---

## 一句话结论

**lsop=2 与 lsop=4 的真实语料找到了，lsop=5 的负结果是穷尽性的。**
静态语义判定（b39）**4/4 被数据印证，0 处推翻**。L4 仍为 0（本轮没有也不可能有真机加载证据）。

---

## 子目标 A：语料搜捕（主目标）

### A.1 交付物

| 文件 | 内容 | 入库 |
|---|---|---|
| `scripts/lsop_corpus_census.py` | 六范围统一普查器（`--scope/--output/--markdown/--summary`，退出码 0/1/2） | 是 |
| `scripts/lsop_xml_crosscheck.py` | 二进制 ↔ XML 直方图 L2 独立对照 | 是 |
| `reports/editor_gen/LSOP_CORPUS_CENSUS.md` | 六范围逐项方法 + 条数 + 直方图（可读报告） | 是 |
| `reports/editor_gen/lsop_corpus_census_summary.json` | 机读汇总（23 KB） | 是 |
| `reports/editor_gen/lsop_corpus_census.json` | 全量明细（2.6 MB） | **否**（.gitignore，可重跑） |
| `reports/editor_gen/lsop_245_records.json` | 2,581 条目标记录（1.5 MB） | **否**（.gitignore，可重跑） |

重跑：`py -V:3.12 -I scripts/lsop_corpus_census.py`（约 4 分钟，退出码 0）。

### A.2 六范围结果（全部 exit 0）

| # | 范围 | 容器 | 记录 | lsop 分布 | 2/4/5 |
|---|---|---|---|---|---|
| 1 | `reports/editor_fmf/dbc_decoded/` | 14 | 105,501 | 0=1,081 1=15,704 3=40 | **0** |
| 2 | 用户 `Documents/.../editor data/` | 36 | 277,184 | 0=20,838 1=19,884 **2=2,503** 3=8,019 **4=32** | **2,535** |
| 3 | 游戏 `data/`（35 dbc + 36 fmf，69,719 成员） | 71 | 4,779 | 0=6 1=16,086 **2=46** | **46** |
| 4 | `reports/save_decode/samples/`（8 存档 / 107 cmt） | 107 全解压 | 140,986（12 可解析成员） | 无 `lsop` 字段 | **0** |
| 5 | `reports/editor_presets/`（1,220 JSON + 5 txt + **`preset_field_map.json`**） | 1,220 | 675,345 节点 | 无 `lsop` 字段 | **0** |
| 6 | `reports/strongai_save/`（119 文件） | 119 | — | 无 `posl` 记录 | **0** |

全二进制来源合计：**0=21,925 / 1=51,674 / 2=2,549 / 3=8,059 / 4=32 / 5=0**。

范围 4 的口径说明：8 个存档共 107 个 `.cmt` 成员**全部成功解压**，且**每一个都单独记了
`posl` 字节数（107/107）**；其中只有 12 个的 `tmc.` 头部符合
`version@6 + count@8 + rows@12` 布局可当记录流遍历，其余 95 个是不同头布局——
这 95 个**各自也带 `posl_byte_hits = 0` 与 `member_size`**，不再是只往总数里一折了事。

### A.3 与静态语义逐条对照（L1/L2 印证）

| 静态判定（b39，L3） | 实测 | 结论 |
|---|---|---|
| lsop=2 必需 `olvl`，不需 `id`/`valu` | 2,549 / 2,549 带 `olvl`；`valu` 命中 0 | **印证** |
| lsop=4 必需 `olvl`，不需 `id`/`valu` | 32 / 32 带 `olvl`；`valu` 命中 0 | **印证** |
| `nwvl` 形状只有 `{lsop,olvl}` 与 `{id,lsop,olvl}` 两种 | 2,504 条前者 + 31 条后者，无第三种 | **印证** |
| lsop=2 = 按快照定位后 erase 单项 | `olvl` 规模集中：**2,282 / 2,503 只有 1 个字段**（其中 2,278 条 `prty=ctms` 只含 `Ttea`）——快照足够唯一命中 | **一致**（结构侧证据） |
| lsop=4 = 从 `olvl` 取字段合并 | 32 条 `olvl` 均为多条字段的**完整旧行**（4 字段 18 条、12 字段 6 条、21 字段 7 条、34 字段 1 条）；最大者含 `year`/`pla1..3`/`plwn`/`host`/`yror`… | **一致**（结构侧证据） |
| lsop=5 = list prune | **0 条**，六范围全空 | **负结果**（见 A.5） |

证据等级：**L1**（自家回环，二进制自解）+ **L2**（9 个有同目录 XML 的档案，二进制↔XML 直方图 9/9 逐值相同）。
**没有 L4**（未真机加载编辑器验证产物）。

### A.3b 逐单元字节交叉验证（本轮新增，把「穷尽」变成可核对）

仅靠解析器数出来的 lsop 数量，只能证明「**解析到的行里**有多少个 lsop」，证明不了
「**文件里**有多少个」。这两者差一层：解析器可能没走到末尾。现在给每个单元都配上
它自己的 `b"posl"` 字节数，再把「解析数 = 字节数」当作一条可核对的断言：

| 范围 | 逐单元字节核查 | 偏差 | 剩余不可核查 |
|---|---|---|---|
| 1 `dbc_decoded` | **12 / 14** | **0** | 2（`japan wages 1` / `Stadium improvements` 无展开件） |
| 2 用户 editor data | **36 / 36** DBC 成员 + **72 / 72** 非 DBC 成员 | **0** | 0 |
| 3 游戏 `data/` | **15 / 15** 已解码 dbc | **0** | 20 个 payload-only（明文已字节扫 = 779） |
| 4 存档 samples | **107 / 107** cmt 成员 | **0** | 0（95 个 tmc. 变体也有自己的字节计数） |
| 6 strongai | **100 / 100** cmt 成员 | **0** | 0 |

最关键的一条：范围 2 的 **解析数 51,276 = 逐成员 `posl` 字节数 51,276**，
且 36 个成员全部 `fully_consumed = True`、**逐个成员 0 偏差**。
这意味着解析器没有跳过任何一段 payload——lsop=2/4 的 2,535 条是**全量**而非采样。

### A.4 三个真实格式变体（不是我们造数据，是解析器缺类型）

1. **wire type `0x05` = float64**（8 字节 IEEE-754）。`modding_decode_dbc.KNOWN_TYPES` 缺此类型，
   导致 `China(D6) V24.4` / `The FMUpdate` 解析中途失步、整包失败。实测值 8575.0 / 10000.0 / 1.0 / 0.0（工资类金额）。
   已在**普查脚本内局部补丁**，未改共享模块；补丁后 12 份回归用户 payload 逐字节 0 差异。
2. **cbd. v6 mode0 + block-framed zstd**（`backup/Piramide V3.fmf`）：offset 9 的 u32 是首个 block 长度
   而非 payload 长度。新增 `expand_dbc_blockframed()`。
3. **AFE block-zstd 变体成员解密后即明文**（同 Piramide）：按 declared size 判定，解出长度等于声明即明文。

> 第 1 项建议后续正式并入 `modding_decode_dbc.KNOWN_TYPES`（本轮按纪律不改共享模块）。

### A.5 lsop=5 负结果（一等交付）

**搜了哪**：上述六个范围，含 36 个用户 fmf + **6 个用户 XML 快照件** + 35 个官方 dbc + 36 个官方 fmf（69,719 成员 / 6.37 GB）
+ **`data/` 下 3,790 个其他类型文件（2.17 GB）**
+ 8 个存档（107 个 cmt 成员，全部解压）+ 1,220 个预设 JSON + 5 个 `.txt` 树 +
  `preset_field_map.json`（1.18 MB，任务书点名）+ 119 个 strongai 文件（含 8 个 `.fm` 存档，
  100 个 `.cmt` 成员全部解压后扫描）。

**怎么搜**：二进制 = 完整解码后读 `nwvl` 内嵌记录的 `lsop` 字段（wire 0x11）；
外加**无条件 `b"posl"` 字节扫描**做交叉检查——字节扫描不依赖解析成功，所以
「解析不了的成员里会不会藏 5」这种质疑也已被排除（存档 95 个 `tmc.` 变体成员正是这样覆盖的，0 命中）。

> **范围 2 的可见性补强**：任务书把 `preset_field_map.json` 点名写进范围 2，但它位于
> `presets_semantics/` 的**上一层**、且不是成员 dump，原先的 `*.json` glob 扫不到它。
> 现已单独纳入：1,176,589 B，JSON 可解析，**结构游走（键与值均查）`lsop`/`posl` 节点数 = 0**，
> 字节 `posl` 命中 = 0。至此范围 2 的三类输入（成员 dump / trees 渲染 / 侧车映射）全部有据。

> **范围 2 的 XML 快照件补强**：用户 `editor data/` 里除了 37 个 `.xml` / 36 个 `.fmf`，还有
> **6 个快照件**（`.bak` / `.bak2` / `.bak_sched_*` / `.pre_*.bak` / `.tmp`），原先的
> `rglob("*.xml")` 完全扫不到它们（它们以 `.xml.bak` 结尾，不是 `.xml`）。已全部纳入并逐件记录：
> **4 个与正式文件计数完全相同**（副本，不增证据）、**1 个分流**（`世界0.3.3.xml.bak`
> 为 164/37/6，与当时的 36/421/6 不同，是**独立历史版本**）、1 个无 lsop。
> 快照合计 `lsop=2` 仅 2 条，均已被正式文件覆盖，**不重复计入**。

**为什么没有**（L3 推断，**明确标注为推断、非证据**）：lsop=5 走 `sub_1414313E0` 做 list prune，
看起来只在**编辑器 GUI 内部重排/裁剪列表**时产生，这类操作不会落成 db_changes 行。
要证实必需 L4 真机产物。

### A.6 范围 3 盲区：已全部闭合（dbc 容器 0 / fmf 归档 0 / 其他格式已扫）

**范围 3 的 `.dbc` 侧**：35 个官方 `.dbc`，**19 个完整解码，16 个 `payload-only`（明文已拿到并字节扫描），
容器展开失败 = 0**。

> **本轮修正了一个会吞掉 76% 明文的缺陷。** 原先 `cbd.v6.mode1` 分支用
> `decompressobj().decompress()`，它只解**第一帧**就返回，剩下几十 KB 丢在 `unused_data` 里
> 被静默丢弃。四个真实文件采用「首帧裸帧 + 后续 `[u32 len][frame]`」的混合格式：
>
> | 文件 | 修复前“明文” | 实际明文 | 漏掉 |
> |---|---|---|---|
> | `japan_fake.dbc` | 131,072 | **545,176** | **76%** |
> | `swear_words.dbc` | 131,072 | **270,274** | **52%** |
> | `j league non player.dbc` | 131,072 | 169,701 / 231,441 | 23% |
> | `1_japan_removed_clubs.dbc` | 131,072 | 131,575 | 0.4% |
>
> 触发线索是明文正好 **131,072 B = 128 KiB 整**——真实文件不会这么巧。
> 修复后这条判据已固化为脚本内的自动检查（`payload_pow2_exponent` 字段）：
> **全范围扫描 0 个 payload 落在 2 的整数次幂上**，今后再有截断会直接被暴露，
> 不必靠人眼看数字。
> 修复后 `dbc_records` 从 4,779 升到 **14,709**（多解出 9,930 条），两个文件从 `payload-only`
> 转为 `decoded`。**lsop 分布未变**（`2=46`），也就是说之前的负结果碰巧是对的——
> 但这只是运气，不是方法。

关键做法：把“容器展开”与“记录解码”拆成两个失败域。原先记录流一失败就整文件记为
`failed`，连带丢掉了已经拿到的明文。现在 16 个变为 `payload-only` 状态，仍计入
`posl` 字节扫描（`dbc_posl_byte_hits`），负结果因此有字节级覆盖。

| 记录流失败原因 | 条数 | payload | posl 命中 |
|---|---|---|---|
| `unsupported chcd header marker: 0102` | 9 | 已解出 | **0** |
| `excessive root properties before files` | 4 | 已解出 | **0** |
| `read outside payload at 0x1fffe` / `no field-code terminator` | 4 | 已解出 | **0** |
| `files/self list not found`（tiny 表） | 2 | 已解出 | **0** |
| `comps.dbc` cbd v4 mode2 | 1 | 已解出（1,220 个 zstd 帧） | **0** |

`comps.dbc` 也解开了：它是 `cbd. v4 mode2` 内嵌一个 `fmf.` 归档，里面是
**1,220 个 zstd 帧、共 5,727,668 字节，全部解压成功，`posl` 命中 0**。
这个数宇正好等于 `presets_semantics/` 的 1,220 个预设——它是**预设库**，
不是 db_changes 表，从结构上就不可能带 `lsop`。

**范围 3 的 `.fmf` 侧（本轮新补）**：36 个官方归档，**34 个 TOC 可遍历（69,719 成员），
2 个 `raw-only`（二进制未压缩，见下），归档级失败 = 0，成员级错误 = 0**。

那 2 个是 `shared.fmf`（238 MB）与 `simatchviewer_uncompressed.fmf`（185 MB）：
文件名就声明未压缩，**文件体就是明文**，但它们的 v8 头布局让 `DirectoryReader` 扫不出目录项。
原先它们被记为纯 `failed`（成员 0、`posl` 字节数也没有），是个真盲区；
现在改为 `raw-only` 并保留 `raw_posl_byte_hits`——两个文件分别 **0 个 `posl`、
0 个 `cbd.`/`chcd` marker**，而且因为是未压缩，原始字节扫描就是明文扫描，负结果有效。

> 另有一个容易误报的细节：`game/graphics.fmf` 和 `simatchviewer.fmf` 各有 **1 个** `b"posl"`
> 字节命中，但定位后一个是 **JPEG 像素数据**里的巧合字节（`...
cls\xe7+...posl\x1e...`），
> 另一个是**动画二进制**（`qrpoqqomplpmposlnomgrtjjtpqq`）。两者都不是 lsop 字段，已人工确认。

**范围 3 的“其他格式”侧（本轮新补）**：`data/` 下除了 `.dbc`/`.fmf`，还有 **3,790 个其他类型文件
共 2.17 GB**（`.tri` 1,170 / `.egm` 1,168 / `.fr3d` 1,167 / `.lnc` 96 / `.dat` 54 / `.jpg` 28 /
`.edt` 22 / `.xml` 17 / `.egt` 14 / `.fim` 11 / 其余杂项）。

原先这两个 glob 完全不匹配它们，属于**整个被漏掉的面积**。现已全量字节扫描：
**`posl` 命中 = 0**。

> 另有 1 个误报需要说明：`sifacegen/classifiers/model.yaml`（56 MB）含有 `chcd` 字节，
> 定位后是 **base64 编码的模型权重数据**里的巧合串（上下文 `...CbseVchcdv/u4jnlSF0W/...`），
> 不是 DBC 容器。

**范围 6 的盲区（本轮新补）**：`strongai_save/` 共 **119 个文件**，原先只扫 6 种扩展名（67 个），
**漏了 52 个**：8 个 `.fm` 存档、11 个 `.md`、18 个 `.py`、3 个 `.c`、2 个 `.pyd`、2 个 `.pyc`、
1 个 `.i64`（IDA 库）及 dist-info 元数据。

其中 **8 个 `.fm` 是关键遗漏**：存档是**压缩容器**，直接字节扫 `posl` 得 0 不能当证据（范围 4
的 107 个 cmt 成员正是这样才全解压）。现已改为**逐成员解压后扫描**：
8 个存档 → **100 个 `.cmt` 成员全部解压**，`posl` 命中 = **0**。

> 其中有 3 个 `.fm` 与范围 4 的样本**同名但内容不同**（sha256 不同，是旧版本），
> 属真实增量证据，不是重复。
>
> `files_with_posl: 1` 的唯一命中是 `references/schema/codec_tables.json` 里的
> `"lsop": "posl"` / `"posl": "lsop"` **双向字段码映射表**，属 schema 定义，不是记录实例。

### A.7 穷尽性的诚实边界

范围 3 现在是：**35/35 个官方 `.dbc` 明文已获并字节扫描**（15 完整解码 + 20 payload-only）
+ **36/36 个官方 `.fmf`**（34 个 TOC 可遍历共 69,719 成员，2 个未压缩的 raw-only 已字节扫）
+ **3,790 个其他类型文件（2.17 GB）字节扫描**。

因此 lsop=2 共 46 条（`italy.dbc` 40、`japan.dbc` 5、`germany.dbc` 1）、lsop=5 为 0，
在**字节级**上有全量覆盖，不再依赖“这些文件大概不含 db_changes”的推断。

残余限制（不掩饰，共两类）：

1. **20 个官方 `.dbc` payload-only**：能做字节扫描，但做不了逐记录结构化计数——
   “确实不含 `posl` 字节”已证，“若有 lsop 会是什么形态”未知。
2. **2 个未压缩 `.fmf` raw-only**：原始字节扫描等同于明文扫描（文件本身未压缩），
   但无法枚举成员，所以“`posl` 全局不存在”已证，“哪个成员不存在”未知。

两类限制都不影响 lsop 2/4/5 的任何一条结论，因为结论基于**字节存在性**。

---

## 子目标 B：脚本清单核对（次目标）

### B.1 交付物

| 文件 | 内容 |
|---|---|
| `scripts/opensource_inventory_audit.py` | 只读审计器 → `reports/editor_gen/opensource_inventory_audit.json` |
| `scripts/opensource_unlisted_section.py` | 把审计结果渲染成清单 §D（避免手抄） |
| `opensource/SCRIPTS_INVENTORY.md` | 补 §D（44 遗漏）+ §E（依赖矩阵）+ 统计重算 + 5 处修正 |
| `reports/editor_gen/SCRIPTS_INVENTORY_AUDIT_B45.md` | 独立核对报告 |

### B.2 数字

| 指标 | 数值 |
|---|---|
| `scripts/` 实际 | **105**（清单原覆盖 61） |
| 清单遗漏 | **44**（IDA 8 / PE 6 / 研究基建 30） |
| 清单有盘上无 | 0 |
| 进包/候选脚本 `--help` | **21 / 21 exit 0** |
| 硬编码旧路径 `D:\tmp\fm24` | **4** 个（`editor_gen` `fmedit` `modding_rule_templates` `run_regression`） |
| 硬编码绝对盘符 | 24（均非进包件） |
| 依赖标注错误 | **4** 处（已修正） |

### B.3 4 处依赖标注错误（最值得注意）

1. **`modding_db_names` 漏标 `lang_update_layer` + `modding_ltf`** —— 这两个模块都不在进包清单里，
   **进包版必然 ImportError**，是本轮发现的最实质缺陷。
2. `modding_club_stadium` 漏标 `modding_varlen_rows`（`club_row_candidate` 分支）。
3. `editor_id_provider` 标「纯算法」，实有 **`numpy` 硬依赖**（`np.arange` 等）。
4. `fmedit` 直接导入 **11 个**本地模块，传递闭包最大，改造量被低估。

### B.4 未越权

`editor_preflight.py` / `run_regression.py`（b44 独占）、`modding_people_fields.py`（b41 独占）
**只记录问题，未改一行代码**。本轮也未修改任何进包脚本的源码。

---

## 本轮改动的文件

**新增（4）**：`scripts/lsop_corpus_census.py` `scripts/lsop_xml_crosscheck.py`
`scripts/opensource_inventory_audit.py` `scripts/opensource_unlisted_section.py`

**改（3）**：`reports/editor_gen/LSOP_SEMANTICS.md`（补 §7 语料印证）
`opensource/SCRIPTS_INVENTORY.md`（§D/§E/统计）
`reports/editor_gen/LSOP_CORPUS_CENSUS.md` + `lsop_corpus_census_summary.json`（口径修正）

**未改**：任何进包脚本源码、任何共享解码模块、任何受约束模块。

---

## 给下一通道的建议

1. **lsop=5 只能靠 L4**：要闭合必须真机加载编辑器产物。这是全工作区 L4=0 的老问题，不是本通道能解的。
2. **wire type 0x05 该转正**：float64 已实测 3 个档案在用，建议正式并入 `KNOWN_TYPES` 并补回归项。
3. **官方 db 更新包的 20 个失败条目**：要彻底闭合范围 3 需解 `0102` marker 与
   `cbd.v4.mode2` 两个变体；收益不大（倾向不含 db_changes），但属已知盲区，HANDOFF 已列明。
4. **进包第一批的最小可行集**：`modding_editor_xml`（纯 stdlib、无耦合）→ `editor_data_common`
   → `modding_read_fmf`。`modding_db_names` 必须先解决 `lang_update_layer`/`modding_ltf` 的归属。
