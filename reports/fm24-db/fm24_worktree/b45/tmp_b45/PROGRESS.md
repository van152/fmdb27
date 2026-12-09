# b45 进度检查点

任务：lsop 2/4/5 语料搜捕（主）+ opensource 脚本清单核对（次）
分支：work/b45-lsop-corpus，起点 a5047bd
任务书：<work-root>\fm24\prompts\b45_lsop_corpus.txt

## 状态

- [x] 读 AGENTS/README/LSOP_SEMANTICS/HANDOFF_B39/editor_lsop_census.py
- [x] 阶段 1：统一普查脚本 `scripts/lsop_corpus_census.py` 六范围全绿（exit 0）
- [x] L2 交叉核对 `scripts/lsop_xml_crosscheck.py`：9/9 档案二进制↔XML 直方图完全一致
- [x] 阶段 1b：普查口径三处不一致已闭合（见下“口径修正”）
- [x] 阶段 2：语义对照文档（LSOP_SEMANTICS.md 本 worktree 副本更新 §7）
- [x] 阶段 3：子目标 B 脚本清单核对（审计器 + 清单更新 + §D/§E）
- [x] 阶段 4：收尾（回归 **12/12 PASS** 189.3s + `reports/editor_gen/HANDOFF_B45.md`）
- [x] 两条验收线均达成：普查 JSON+MD 六范围全覆盖可复现；清单核对报告+更新版清单+抽查可重跑

## 续跑复核（2026-11-17，压缩后续跑）

按续跑要求以任务书为准做实证复核，不是只看记录：

1. **交付物齐全**：6 个验收文件 + 4 个新脚本全部在位。
2. **回归实证**：`py -V:3.12 -I scripts/run_regression.py` → **12/12 PASS（158.0s）**；
   产生的 `reports/qa/` 三文件仅 `generated_at` 时间戳抖动，已 `git checkout` 还原、未提交。
3. **普查可复现性复核 → 发现并修掉一个真实归类 bug**：
   - 全量重跑与 HEAD 提交的直方图有 6 处差异，**总量 51,276 逐字节相同**。
   - 定位：HEAD 版把 **7 条 `nwvl=id,lsop` 记录误并进 `nwvl=lsop` 桶**
     （`lsop=3|...|prty=CSrs` 2558 → 应为 2551）。取证在 `China(D6)` 与
     世界 0.25/0.25a/0.26/0.26.1/0.26.2/0.3/0.3.1–0.3.6 等档案。
   - 修复后关键结论不变：lsop 直方图 `2=2,549 / 4=32 / 5=0` 不变；
     **「lsop=2/4 均无 `valu`」0 例外**（重新验证）；`nwvl` 组合仍只有两种。
   - **确定性验证**：全量连跑两次输出逐字节一致，此前疑似的“非确定性”排除
     （早先差异来自 `compact_summary` 修复前的旧口径快照，非随机）。
4. 提交 `7ac0626`。

## 第二轮续跑（2026-11-17）：范围 3 盲区闭合

上一轮我诚实标注了「范围 3 有 20 个官方 dbc 无法解析、属穷尽性盲区」。本轮把它闭合了。

**做法**：把「容器展开」与「记录解码」拆成两个失败域。原先记录流一失败就把整个文件记为
`failed`，连带丢掉了**已经解出的明文 payload**——负结果因此没有字节级覆盖。

**结果**：

| 指标 | 之前 | 现在 |
|---|---|---|
| 容器展开失败（真盲区） | 20 | **0** |
| 明文 payload 已获 + 字节扫描 | 15 | **35 / 35** |
| `posl` 命中（20 个 payload-only 文件） | 未测 | **0** |

**`comps.dbc` 也解决了**：它是 `cbd. v4 mode2` 内嵌 `fmf.` 归档，解出 **1,220 个 zstd 帧
/ 5,727,668 字节**，`posl` 命中 0。帧数恰等于预设库条目数 → 结构上就不是 `db_changes` 表。
新增 `dumps_fmf_frames()` 处理该变体。

**两个易误报的巧合字节已排除**：`game/graphics.fmf`（JPEG 像素）与 `simatchviewer.fmf`
（动画二进制）各 1 个 `b"posl"` 命中，定位后确认不是 lsop 字段。

**结论未变**（这是关键）：lsop `2=2,549 / 4=32 / 5=0` 全部不变。变的只是**证据强度**——
范围 3 的负结果从「15 个实测 + 20 个推断」升级为 **35/35 字节级实测**。

**残余限制（不掩饰）**：那 20 个 payload-only 文件能做字节扫描，但做不了逐记录结构化计数。
即「确实不含 `posl` 字节」已证，「若有 lsop 会是什么形态」仍未知。不影响任何 lsop 2/4/5 结论。

回归：**12/12 PASS**（157.3s）；`reports/qa/` 抖动已还原未提交。

## 第三轮续跑（2026-11-17）：范围 3 的 .fmf 侧 + 范围 4 成员级盲区

第二轮闭合了范围 3 的 `.dbc` 侧。这轮用同样标准复查，又找到**两处此前完全没被发现的盲区**：

### 盲区 1：2 个官方 .fmf 归档整体失败（真盲区）

`shared.fmf`（238 MB）与 `simatchviewer_uncompressed.fmf`（185 MB）原先 status=`failed`：
**成员 0、`posl` 字节数也没有** —— 等于完全没有覆盖。

根因：它们 v8 头布局让 `DirectoryReader` 扫不出目录项。但文件名已声明**未压缩**，
文件体就是明文。所以字节扫描完全有效，只是旧代码把整包失败直接丢掉了。

修复：改为 `raw-only` 状态并保留 `raw_posl_byte_hits` / `raw_cbd_markers`。
**结果：两文件均 `posl`=0、`cbd.`/`chcd` marker=0。**

### 盲区 2：范围 4 的 95 个 cmt 成员没有成员级证据

上一轮说"107 个全部字节扫描"，总数是对的，但 95 个解析失败的成员**各自没有 `posl` 计数**，
只能靠一个汇总数。现在 **95/95 各自带 `posl_byte_hits` 与 `member_size`**（全为 0）。

### 顺带排除一个新巧合

`simatchviewer-pc.fmf` 原始字节有 1 个 `cbd.` marker，定位后确认在已解压成员的**二进制数据中间**
（前后是随机字节），无任何成员以它为容器头 —— 不是真的 DBC。

### 结果

| 指标 | 之前 | 现在 |
|---|---|---|
| 范围3 .dbc 容器失败 | 0 | 0 |
| 范围3 .fmf 归档失败 | **2** | **0**（34 walked + 2 raw-only） |
| 范围3 .fmf 成员级错误 | 未统计 | **0** |
| 范围4 失败成员带独立 posl 计数 | **0/95** | **95/95** |

**结论不变**：lsop `2=2,549 / 4=32 / 5=0`。变的只是覆盖完整性。

回归：**12/12 PASS**（155.6s）；`reports/qa/` 抖动已还原未提交。

## 第四轮续跑（2026-11-17）：验收线端到端验证 + 审计器自我一致性

这轮没有新的语料发现（该找的前三轮都找完了）。做的是**验收线端到端验证**，
以及由验证暴露出的两个自洽问题。

### 1. "条数可复现"—— 全量验证通过

此前只验证过 scope 2 单范围。这轮做了**六范围全量重跑**，与已提交产物逐字节比对：

| 产物 | 结果 |
|---|---|
| `lsop_corpus_census_summary.json` | **IDENTICAL** |
| `LSOP_CORPUS_CENSUS.md` | **IDENTICAL** |

所以"条数可复现"这条验收线现在是**全量**证据，不是局部抽样。

### 2. "抽查记录可重跑"—— 发现审计器自己不一致

重跑审计器发现 `unlisted_in_disk: 1`：**我上轮新增的 `opensource_unlisted_section.py`
自己没进清单**。已补入 §D.2，现 106/106 全部列入、遗漏 0。

### 3. 审计器误报：把文档里的路径当成代码缺陷

补入后它又被标为含旧路径。查实是**误报**：审计器扫到了那行 markdown 表格
（记录"旧路径待修"的历史缺陷），把文档字面量当成脚本源码。

修复：扫描前先剔除 markdown 表格行（`| ... | ... |` 形状）。
误报消除后 `retired-root` 从 5 降回 **4**，且 4 个逐一核实**都是真实代码缺陷**：

| 脚本 | 位置 | 性质 |
|---|---|---|
| `editor_gen.py:344` | `--out` 的 `argparse` help | 真实 |
| `fmedit.py:24` | docstring | 真实 |
| `modding_rule_templates.py:922,984` | 子进程命令行 | 真实 |
| `run_regression.py:63` | 子进程命令行拼接（b44 独占，只记录） | 真实 |

`import cascade gaps` 由 1 变 0 也是**正确**的（不是被掩盖）：`lang_update_layer`、
`modding_ltf`、`modding_varlen_rows` 三个模块已在 §D.2 各自作为独立表格行分类。

### 数字更新

`scripts/` 实际 **106** 个（上轮 105，本轮新增 `opensource_unlisted_section.py` 已计入），
清单覆盖 106/106，遗漏 0。

回归：**12/12 PASS**（155.3s）；`reports/qa/`、`PROPERTY_MAP.md`、`property_map.json`
三处基线抖动已全部还原未提交。

## 第五轮续跑（2026-11-17）：范围 2 的 preset_field_map.json 纳入

对着任务书范围 2 原文逐项复核输入清单，发现一个**真实覆盖缺口**：

任务书写的是「主树 `reports/editor_presets/presets_semantics/`（1,221 件预设解码，绝对路径只读）
+ **preset_field_map.json**」。但 `preset_field_map.json` 位于 `presets_semantics/` 的**上一层**
（`reports/editor_presets/`），且不是成员 dump——普查脚本的 `preset_root.glob("*.json")` 从头到尾扫不到它。

即：前四轮的范围 2 结论虽然正确（0 命中），但**依据不完整**，漏了任务书点名的一个输入。

### 处理

新增侧车扫描：`preset_field_map.json`（1,176,589 B）
- **结构化游走**（不只数字节）同时检查 key 与 value 是否出现 `lsop`/`posl`
- 结果：JSON 可解析，**`lsop`/`posl` 节点数 = 0**，字节 `posl` 命中 = 0

范围 2 现在三类输入全部有据：1,220 成员 dump + 5 个 trees 渲染 + 1 个侧车映射。

### 结果

核心结论仍不变：lsop `2=2,549 / 4=32 / 5=0`。
回归：**12/12 PASS**（155.5s），基线抖动已还原。

## 第六轮续跑（2026-11-17）：用户 editor data 的 XML 快照件

任务书范围 6 要求「核对有无遗漏档案」。前五轮只用 `rglob("*.xml")` 扫用户目录，
这轮枚举了**全部扩展名**，发现漏了 6 个文件：

| 文件 | 大小 | 性质 |
|---|---|---|
| `世界0.3.6.xml.bak_sched_20261116_161038` | 4.53 MB | 与正式文件计数相同 |
| `世界0.3.3.xml.pre_random_times_20261115.bak` | 4.36 MB | 同上 |
| `世界0.3.3.xml.bak2` | 4.31 MB | 同上 |
| `世界0.3.3.xml.bak` | 4.02 MB | **与正式文件不同**（历史版本） |
| `世界0.26.1.xml.before_time_draw.bak` | 3.88 MB | 与正式文件计数相同 |
| `last_saved_rules.tmp` | 105 KB | 无 lsop |

关键：它们都以 `.xml.bak` 结尾，**不是 `.xml`**，所以 glob 从头到尾扫不到。

### 逐件核对结果

- **4 个与正式文件计数完全相同** → 副本，**不增加证据**，不重复计数。
- **1 个分流**：`世界0.3.3.xml.bak` = `{0:164, 1:37, 3:6}`，而正式 `世界0.3.3.xml` = `{0:36, 1:421, 3:6}`
  —— 这是 XML 演化过程中的**独立历史版本**（正式版把 164 条 lsop=0 重写成了 421 条 lsop=1）。
  它**不含 2/4/5**，因此不影响结论。
- 快照合计 `lsop=2` 仅 **2 条**，全部已被正式文件覆盖。

### 实现

`xml_snapshots` 字段分别报告：`files=6`、`identical_to_live=4`、`divergent_from_live=1`、
`lsop_245={2:2, 4:0, 5:0}`。`xml_live_totals` 只汇总正式 XML，快照单列。

### 结果

核心结论仍不变：二进制 `2=2,503 + 游戏 46 = 2,549`、`4=32`、`5=0`。
回归：**12/12 PASS**（155.4s），基线抖动已还原。

## 第七轮续跑（2026-11-17）：data/ 的非 dbc/fmf 文件全量纳入

第六轮用「枚举全部扩展名」发现用户目录漏了 6 个快照件。这轮把同一手法用到**范围 3**，
发现更大的缺口：`data/` 下除了 35 个 `.dbc` + 36 个 `.fmf`，还有 **3,790 个其他类型文件**，
两个 glob 完全不匹配它们，属于整个被漏掉的面积。

| 类型 | 数量 | | 类型 | 数量 |
|---|---|---|---|---|
| `.tri` | 1,170 | | `.dat` | 54 |
| `.egm` | 1,168 | | `.jpg` | 28 |
| `.fr3d` | 1,167 | | `.edt` | 22 |
| `.lnc` | 96 | | `.xml` | 17 |

合计 **2.17 GB**，全量字节扫描：**`posl` 命中 = 0**。

其中 `.lnc`/`.edt`/`.ddt`/`.dat` 是与数据库编辑相关的格式，最值得扫——结果都是 0。

### 一个新误报

`sifacegen/classifiers/model.yaml`（56 MB）含 `chcd` 字节，查实是 **base64 编码的模型权重**
里的巧合串（上下文 `...CbseVchcdv/u4jnlSF0W/...`），不是 DBC 容器。

### 结果

核心结论仍不变：`2=2,549 / 4=32 / 5=0`。
回归：**12/12 PASS**（155.5s），基线抖动已还原。

## 第八轮续跑（2026-11-17）：strongai_save 的 8 个 .fm 存档

继续「枚举全部扩展名」检查，这轮查**范围 6**：`strongai_save/` 共 119 个文件，
普查只扫了 6 种扩展名（67 个），**漏 52 个**。

| 漏掉类型 | 数量 | 是否需扫描 |
|---|---|---|
| `.py` / `.md` | 18 / 11 | 否（源码/文档） |
| **`.fm`** | **8** | **是（存档，可能含 db_changes）** |
| `.c` / `.pyd` / `.pyc` | 3 / 2 / 2 | 否 |
| `.i64` | 1 | 否（IDA 库） |

其中 8 个 `.fm` 是关键。**存档是压缩容器**，直接 `b"posl"` 字节扫得 0 不能当证据，
必须逐成员解压——这正是范围 4 的教训（107 个 cmt 全解压才有效）。

### 逐成员解压结果

8 个存档 → **100 个 `.cmt` 成员全部解压**，`posl` 命中 = **0**。

其中 3 个 `.fm` 与范围 4 的样本**同名但 sha256 不同**（旧版本），属真实增量证据，
不是重复。

`files_with_posl: 1` 的唯一命中是 `references/schema/codec_tables.json` 里的
`"lsop": "posl"` / `"posl": "lsop"` **双向字段码映射表**，属 schema 定义，不是记录实例。

### 结果

核心结论仍不变：`2=2,549 / 4=32 / 5=0`。
回归：**12/12 PASS**（155.2s），基线抖动已还原。

## 第九轮续跑（2026-11-17）：逐单元字节交叉验证

前八轮都在补「扫了哪些文件」。这轮换角度：**解析器数出来的 lsop 数量，能不能证明
文件里就这么多个?**

不能。解析数只说明「解析到的行里有 N 个 lsop」，不说明「文件里只有 N 个」——
中间差一层：解析器可能没走到末尾。于是给每个单元配它自己的 `b"posl"` 字节数，
把「解析数 == 字节数」当成可核对断言。

### 逐单元结果（0 偏差）

| 范围 | 逐单元字节核查 | 偏差 | 不可核查 |
|---|---|---|---|
| 1 dbc_decoded | **12 / 14** | **0** | 2（无展开件） |
| 2 用户 editor data | **36 DBC + 72 非 DBC = 108 / 108** | **0** | 0 |
| 3 游戏 data/ | **15 / 15** 已解码 dbc | **0** | 20 payload-only（已字节扫 = 779） |
| 4 存档 samples | **107 / 107** cmt 成员 | **0** | 0 |
| 6 strongai | **100 / 100** cmt 成员 | **0** | 0 |

最关键一条：**范围 2 解析数 51,276 == 逐成员 posl 字节数 51,276**，
36 个成员全部 `fully_consumed=True`，逐个 0 偏差。
=> lsop=2/4 的 2,535 条是全量，不是采样。

### 修掉的三个证据缺口

1. 范围 4：12 个解析成功的成员原先**没有自己的** `posl_byte_hits`（只有汇总数）。已补。
2. 范围 2：72 个非 DBC 成员标 `skipped` 就算了事，无任何字节证据。已补（均为 0）。
3. 范围 2：36 个已解码成员只有解析数，无字节数。已补 `posl_byte_hits`。
4. 范围 1：原先完全没有字节交叉验证。新增 `--dbc-expanded` 指向主树的
   `dbc_expanded/`（12 个展开件），12/12 逐值相等。

### 结果

核心结论仍不变：`2=2,549 / 4=32 / 5=0`。
回归：**12/12 PASS**（157.5s），基线抖动已还原。

## 第十轮续跑（2026-11-17）：修掉吞掉 76% 明文的 zstd 多帧缺陷

上轮建好逐单元字节交叉验证后，我回头检查「payload-only 的 20 个文件是否真在
字节覆盖下」。过程中发现 `1_japan_removed_clubs.dbc` / `japan_fake.dbc` /
`swear_words.dbc` 的明文**正好 131,072 B = 128 KiB 整**——真实文件不会这么巧。

### 根因

`cbd.v6.mode1` 分支用 `decompressobj().decompress()`，它只解**第一帧**就返回，
剩下的丢在 `unused_data` 里被静默丢弃。而四个真实文件用的是
「首帧裸帧 + 后续 `[u32 len][frame]`」的混合格式。

| 文件 | 修复前"明文" | 实际明文 | 漏掉 |
|---|---|---|---|
| `japan_fake.dbc` | 131,072 | **545,176** | **76%** |
| `swear_words.dbc` | 131,072 | **270,274** | **52%** |
| `j league non player.dbc` | 131,072 | 169,701 / 231,441 | 23% |
| `1_japan_removed_clubs.dbc` | 131,072 | 131,575 | 0.4% |

### 修复

新增 `expand_zstd_block_chain()`：首帧裸解，后续按 u32 长度前缀逐块解，
直到剩余数据不足一个块。`mode1` 分支改用它。

### 效果

- `dbc_records`：**4,779 → 14,709**（多解出 9,930 条）
- `decoded`：15 → **19**；`payload_only`：20 → **16**
- 19/19 字节交叉验证 **0 偏差**
- 剩余 16 个 payload-only 的 `posl` 字节**全为 0**

**lsop 分布未变**（`2=46`）——也就是说之前的负结果碰巧是对的，
但这只是运气，不是方法。

### 结果

核心结论仍不变：`2=2,549 / 4=32 / 5=0`。
回归：**12/12 PASS**（164.8s），基线抖动已还原。

## 第十一轮续跑（2026-11-17）：把 128 KiB 判据固化为自动检查

上轮靠人眼发现「明文正好 131,072 B」才救回四个文件。这轮把它变成机制。

### 三处改造

1. **`unz()` 不再信裸帧**：原先直接 `decompressobj().decompress()` 返回，
   现在改走 `split_trailing_frames()`，若解完还有 leftover 就**报错**而不是静默丢弃。
   这是把「不报错的错误」变成「会报错的错误」。
2. **`split_trailing_frames()`**：统一处理「首帧裸帧 + 后续 `[u32 len][frame]`」，
   返回 `(decoded, leftover)`，由调用方决定 leftover 是错误还是可忽略尾巴。
3. **`zstd_power_of_two_length()`**：显式检查 payload 长度是否恰好是 2 的整数次幂，
   作为 `payload_pow2_exponent` 字段逐文件报告。这是**回归探针**，不是格式规则。

### 全范围复查

- payload 落在 2 的整数次幂上的：**0 个**（修复生效，缺陷是唯一的）
- 容器展开失败：scope3 dbc **0** / fmf **0**、scope2 **0**
- 字节交叉验证：19/19，**0 偏差**
- lsop 分布：完全不变

### 附加验证：输出确定性

本轮改完重跑，`lsop_corpus_census_summary.json` 与 `LSOP_CORPUS_CENSUS.md`
**内容零变化**（不在 git 修改列表里）——证明普查结果是确定性的，不是随机漂移。

### 结果

核心结论仍不变：`2=2,549 / 4=32 / 5=0`。
回归：**12/12 PASS**（171.3s），基线抖动已还原。

## 提交记录

| commit | 内容 |
|---|---|
| `f892277` | 六范围普查工具 + lsop 2/4 语料首次找到 |
| `462eefc` | 语义文档 §7 语料印证 |
| `8680895` | 清单核对：审计器 + 44 遗漏分类 + 5 处修正 + 普查口径闭合 |
| `f30dcd0` | 收尾：HANDOFF_B45 + 清单核对报告 + 口径实际核正 |
| `4f72ba1` | 检查点收尾 |
| `7ac0626` | 续跑复核：修 `nwvl` 键丢 `id` 的归类 bug（总量不变） |
## 口径修正（阶段 1b，2026-11-16）

三处摘要里挂着的“待验证不一致”全部查清，都是**统计口径**问题，不是语料判断问题。

1. **存档 .cmt 12 vs 107 → 12 是“解析成功数”，95 个解析失败被藏起来了。**
   `tmc.` 头部布局不唯一：只有 `version@6 + count@8 + rows@12` 这一种
   （实测仅 `person_db_changes` 等 12 个成员）能按记录流走；其余 95 个
   （`award_year_hist_dt` / `comp_history_dt` / `injury_histories_dt` /
   `starting_club_debt_db` / `tc_*` 等）偏移 8 的 u32 不是记录数，字节 12 不是
   0x01 值标记。
   **关键补强**：新增无条件 `b"posl"` 字节扫描，覆盖**全部 107 个已解压成员**，
   命中 **0**。所以“范围 4 无 lsop”这条负结果现在有 107/107 字节级证据，
   不再依赖 12 个解析成功的子集。
2. **预设 1,220 vs 1,221 → 1,220 个 `*.json` 是对的**；目录里另有 `trees/`
   子目录（5 个渲染 `.txt`，312,795 B）。任务书的 1,221 是把子目录本身
   算作一个条目。5 个 `.txt` 已字节扫描，`posl` 命中 0。
3. **scope_3 显示 35 容器 / 4,779 记录 vs MD 总表 71 容器 / 20,803 记录**
   → `compact_summary()` 只取第一个非空字段，把并存的 `dbc_*` 与 `fmf_*`
   吞掉了。已改为分源报告 + `containers_total`；`fmf_members_scanned`
   （69,719）单独列出，**不并入 records**（成员不是记录，不混算）。

## 关键结果（阶段 1，可重跑）

`py -V:3.12 -I scripts/lsop_corpus_census.py` → exit 0，六范围：

| 范围 | lsop 分布 | 2/4/5 |
|---|---|---|
| 1 dbc_decoded | 0=1081 1=15704 3=40 | 0 |
| 2 用户 Documents | 0=20838 1=19884 2=2503 3=8019 4=32 | 2535 |
| 3 游戏 data/ | 0=6 1=16086 2=46 | 46 |
| 4 存档 samples（.cmt tmc.） | 无 lsop 字段；ADDR=3264 DELE=32 | 0 |
| 5 presets_semantics | 1,221 件无 lsop 字段 | 0 |
| 6 strongai_save | 无 posl 命中 | 0 |

**lsop=2 合计 2,503 条、lsop=4 合计 32 条、lsop=5 仍 0 条。**

## 三个已诊断并绕过/修复的解析障碍（都是真实格式变体，不是我们造数据）

1. **wire type 0x05 = float64**：`modding_decode_dbc.KNOWN_TYPES` 缺 0x05，导致
   `China(D6) V24.4` / `The FMUpdate - August 2024` 解析中途失步整包失败。
   实测值 8575.0 / 10000.0 / 1.0 / 0.0（工资类金额）。在普查脚本内局部补丁，
   已核验 12 份回归用户 payload 逐字节不受影响。
2. **cbd. v6 mode0 + block-framed zstd**（`backup/Piramide V3.fmf`）：u32@9 是首个
   block 长度而非 payload 长度；新增 `expand_dbc_blockframed()` 识别。
3. **AFE block-zstd 变体成员已解密明文**（同 Piramide）：按 declared size 判定。

## 尚未解（既有已知残余，非本轮引入）

- 官方 db 更新包 `create a club.dbc` / `forbidden names.dbc` 用 `chcd` marker `0102`；
  `swear_words.dbc` / `japan_fake.dbc` 另有形状 —— 均已在 DBC_FIELD_ROOTCAUSE.md 记为未解。
- `spain.dbc` "files/self list not found"（index.json 中既有 failed 条目）。

## 子目标 B（脚本清单核对）结果

工具：`scripts/opensource_inventory_audit.py`（只读审计）+ `scripts/opensource_unlisted_section.py`
（把审计结果渲染成清单 §D 段落，避免手抄出错）。
机器产物：`reports/editor_gen/opensource_inventory_audit.json`。

| 指标 | 数值 |
|---|---|
| `scripts/` 实际脚本 | **105**（原清单只覆盖 61） |
| 原清单遗漏 | **44**（IDA/PE 工具链 14 + 研究/基建 30） |
| 清单里有但盘上无 | 0 |
| 进包/候选脚本 `--help` 失败 | **0**（21/21 exit 0） |
| 源码仍写旧路径 `D:\tmp\fm24` | **4**（`editor_gen` / `fmedit` / `modding_rule_templates` / `run_regression`） |
| 硬编码绝对盘符 | 24 |
| 进包脚本的本地依赖未进清单 | 1（`modding_db_names` → `lang_update_layer` + `modding_ltf`） |

5 处清单缺陷（均已在 `opensource/SCRIPTS_INVENTORY.md` 正文修正/标注）：

1. `modding_db_names` 漏标 `lang_update_layer` + `modding_ltf` 依赖 —— 这俩不随包，进包版直接 ImportError。
2. `modding_club_stadium` 漏标 `modding_varlen_rows` 依赖。
3. `editor_id_provider` 被标“纯算法”，实有 `numpy` 硬依赖（第 590 行 `np.arange`）。
4. `fmedit` / `editor_gen` 源码仍写旧路径（进包前必须清）。
5. 统计口径 61 vs 实际 105。

未改动：`editor_preflight.py` / `run_regression.py`（b44 独占）、`modding_people_fields.py`（b41 独占）
—— 只记录问题，不动代码。
