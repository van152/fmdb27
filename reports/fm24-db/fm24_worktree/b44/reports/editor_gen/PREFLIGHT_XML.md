# PREFLIGHT_XML — editor_preflight.py XML 直入口（b44）

一句话：`scripts/editor_preflight.py` 现在可以直接吃用户编辑器 XML。9 条规则代码零分叉，
XML 与 DBC 两条入口跑的是**同一个** `inspect_decoded()`；对用户自己的 4 份真实档案，
XML 路线与游戏编译器为同一份 XML 产出的 DBC 解码结果，**逐条 verdict 全等**。

证据等级：本文全部结论是 **L1（自家链路）**。没有一项是 L4（编辑器/游戏真机加载）。
L4 计数仍为 **0**，本任务没有、也无法产生 L4 证据。

---

## 1. 做了什么（验收线逐项对照）

| 任务书验收线 | 状态 | 机读证据 |
|---|---|---|
| XML 入口可用 | ✅ 按扩展名自动识别，`--xml` 强制，混合输入同一次运行 | `scripts/editor_preflight.py --help`；`user_xml_runs.json` |
| XML 路线 vs DBC 路线 verdict 逐条等值 | ✅ **4/4 真实档案全等**（含 skip 统计） | `reports/editor_gen/preflight_xml/route_equivalence.json` |
| 9 条规则全覆盖测试（每条 ≥1 正例 1 反例） | ✅ 10 份 fixture：9 反例 + 1 干净基线；基线含 9 条规则的正例，且**自检强制断言每条规则候选数 >0** | `EXPECTED_MATRIX.json` + 自检输出 `evaluated` |
| `--self-test` 含新 XML 用例且全过 | ✅ 7 → **20 用例全 PASS**（7 DBC + 10 XML + 3 防线负向对照；干净基线额外强制断言 9 条规则正例均被执行，见 §4.4/§4.5） | `editor_preflight.py --self-test` |
| `run_regression.py` 13/13 PASS | ✅ **13/13 PASS**（158.9s，新增 `preflight_xml` 项） | `reports/qa/REGRESSION_BASELINE.json` |
| ≥3 份真实用户 XML 实跑报告 | ✅ 4 份（世界0.3.6 / 0.3.2 / 0.26.1 / 中国入欧洲） | `user_xml_runs.json` |
| 与 editor_validate 0 error/124 warning 口径交叉对照并解释 | ✅ 差异逐类解释，两套校验器不混称 | `validator_cross_check.json` |
| `HANDOFF_B44.md` 齐全 | ✅ | `reports/editor_gen/HANDOFF_B44.md` |

新增/修改文件：

| 文件 | 性质 |
|---|---|
| `scripts/editor_preflight.py` | 独占修改：XML 路由 + 别名表 + `--cross-check` + 每规则覆盖计数 + 20 用例自检（含 3 条防线负向对照） |
| `scripts/check_preflight_doc_numbers.py` | 新增：把本报告 112 个数字与机读 JSON 逐格核对（防止报告漂移，见 §4.6） |
| `scripts/preflight_xml_equivalence.py` | 新增：XML vs 游戏自身 DBC 的逐条等值证明 |
| `scripts/preflight_xml_rule_matrix.py` | 新增：把每条规则的违规行注入真实档案，验证规则在真数据上真的会响 |
| `scripts/make_preflight_xml_fixtures.py` | 新增：fixture 生成器（`--check` 保证提交内容与生成器一致） |
| `scripts/run_regression.py` | 独占修改：新增 `preflight_xml` 回归项（13 项） |
| `reports/editor_gen/xml_field_aliases.json` | 新增：2 个 XML 字面 id 的 wire code 证据 |
| `reports/qa/fixtures/preflight_xml/` | 新增：10 份手写 XML fixture + 期望矩阵（提交进 git） |
| `.gitignore` | `reports/qa/fixtures/*` + `!preflight_xml/`；`tmp_b44/` 中间产物排除 |

---

## 2. 设计决策：为什么是路线 (a)

任务书给两条路：(a) 把 XML 投影成 dbc_decoded 形状后复用同一套规则；(b) 直接在 XML 树上另写一套求值。

**选 (a)。** 判断依据不是"省事"，而是**证据强度**：

- 路线 (b) 的等值证明永远是"两个实现互相比对"。即使 100% 相等，也只能证明两份代码当前一致；
  规则一改就可能悄悄漂移，且每次改规则要改两处。
- 路线 (a) 只有一份规则实现。于是等值证明可以做得更有意义：**同一个引擎跑两份不同来源的输入**——
  用户写的 XML，与游戏编辑器为同一份 XML 编译出的 DBC。这两者不是同一份数据，相等才有信息量。

代价与边界讲清楚（see §5）：路线 (a) 的判定能力上限由投影层决定，投影层不认识的字段就无法参与规则。

### 2.1 投影层到底做了什么

```
editor-data XML  --(xml2dbc.FieldMap + xml_to_decoded)-->  dbc_decoded 形状  -->  inspect_decoded() 9 条规则
game .fmf        --(AES-CTR + zstd + parse_payload)--->  dbc_decoded 形状  -->  同一个 inspect_decoded()
```

投影复用 `scripts/xml2dbc.py` 的现有实现，**没有改 `xml2dbc.py` 一行**（任务书要求不动它）。
`editor_preflight.py` 里新增的只是一个 `FieldMap` 子类，用于叠加下面这 2 条字面 id 别名。

### 2.2 唯一需要外部证据的地方：2 条字面别名

`xml2dbc.FieldMap` 的两条解析路径（403 条 observed 对 + schema 反拼约定）覆盖了几乎所有 XML id，
但 `世界0.3.6.xml` 里有 2 个 id 它拒绝解析：

| XML 字面 id | 出现次数 | wire code | 证据 |
|---|---|---|---|
| `pitch_condition` | 384 | `dnoc`（0x02 unsigned） | 用户自己 `世界0.3.6.fmf` 解码后逐叶子位置+值对齐，384/384 吻合 |
| `Tldi` | 1 | `idlT`（0x00 null） | 同上，1/1 位置吻合（null 值无内容，仅证明码位） |

关键点：这不是猜的。`dnoc` 同时也是 schema 字段 `cond` 的反拼结果，所以别名只是**改名**，
没有引入 vocabulary 里不存在的新 wire code。证据写成 `reports/editor_gen/xml_field_aliases.json`，
里面有被拒绝的候选（`nochnoitidnoc`：长度不是 4 字节）与判定理由。

代码层面：`make_field_map()` 先查别名表，未命中才走 `FieldMap.code_for`。默认只 2 条；
`--aliases` 可换，缺省文件不存在时退化为 0 别名（不静默放过任何 id，未映射仍会报错）。

### 2.3 输入路由

| 输入 | 行为 |
|---|---|
| `*.xml` | 自动走 XML 投影 |
| 其它后缀 | 按 dbc_decoded JSON 读 |
| `--xml` | 强制所有输入走 XML 投影（后缀不参与判断） |
| 混合列表 | 支持，每份输入独立报 `input_route` |
| 未映射字段 id | 退出码 **2** + 一行可读原因（不 dump traceback） |
| 输入不存在 | 退出码 2 |

---

## 3. 等值证明（本任务的核心证据）

### 3.1 主证明：XML vs 游戏自己编译的 DBC

比较键：`sorted(record_index, rule_id, severity, details-json)` —— 顺序无关，且比到 violation 的完整
`details`，不是只比条数。复现：`python -I scripts/preflight_xml_equivalence.py`

| 档案 | XML 行数 | DBC 行数 | XML 违规 | DBC 违规 | verdict 全等 | 候选数全等 | 证据类型 |
|---|---|---|---|---|---|---|---|
| 世界0.3.6 | 10997 | 10997 | 1 | 1 | ✅ | ✅ | **非空**（规则真响过） |
| 世界0.3.2 | 10309 | 10309 | 0 | 0 | ✅ | ✅ | 空（0==0） |
| 世界0.26.1 | 10053 | 10058 | 0 | 0 | ✅ | ✅ | 空（0==0，比公共部分） |
| 中国入欧洲 | 217 | 217 | 4 | 4 | ✅ | ✅ | **非空**（规则真响过） |

**4/4 通过**，`all_equal: true`，且 `all_evaluated_equal: true`（见 `route_equivalence.json`）。

判据是三条而不是一条：verdict 序列相等 **+ 每条规则的候选数相等 + skip 统计相等**。
为什么后两条不是多余的：**两份空违规列表相等，跟“投影把整份档案丢了”无法区分**。
实测把 世界0.3.2 的投影砍到只剩 1 行，violations 仍是 0、verdict 序列仍然相等——
旧判据会判它“等值”。候选数才把这个差异暴露出来（8 条规则的候选数同时不匹配）。
所以本表里 2 条标“非空”的才是**规则真的在两侧都响过还给出同一结论**；
另外 2 条只能证明“两侧都没东西可报”。这个区分写在 JSON 的 `evidence_kind` /
`non_vacuous` 字段里，`pairs_non_vacuous_passing: 2`，不混算成 4 条强证据。
唯一非零违规是 `PREFLIGHT-DUPLICATE-CHANGE`（WARNING 级），落在 世界0.3.6 record 10754 与
中国入欧洲 record 110/177/196/207 —— 真实档案里确实有完全相同的重复变更。

### 3.2 世界0.26.1 的 5 行差：已知且有解释，不影响结论

XML 10053 行，游戏 DBC 10058 行，差 5 行在**尾部**（DBC 多）。这 5 行是
`dtty=10, duni=472446402670, prty=Necf/Nfap/Neu6/Neu7/Neu10`，`nwvl` 与 `odvl` 为标量。
同样的字段在 世界0.3 / 0.3.1 各出现 1 次，而 世界0.26 里没有。

判断：这是**编辑器保存 DBC 时自己补写的时间/内部状态字段**，用户 XML 里本来就不含。
等值证明基于 10053 行公共部分；尾差已在 `route_equivalence.json` 的
`record_count_delta: 5` + 本段说明中显式记录，没有掩盖。

### 3.3 第二证明：投影 → 编码 → 解码 → 再判定（`--cross-check`）

`--cross-check` 把投影后的树用 workspace 自己的编码器写成 DBC 字节，再解码回来重跑规则。
4 份真实档案全部 `passes=True`（verdict、候选数、行数三项都比）：

```
世界0.3.6 / 世界0.3.2 / 世界0.26.1 / 中国入欧洲  →  passes=True
```

**它证明什么、不证明什么（上一版这里写错了，现纠正）**：它证明 workspace 的编码器/解码器
能把这份投影**原样往返**，即投影 → 字节 → 树 这一环不丢东西。它**不能**证明投影本身忠实于
XML —— 因为它比的是“投影”与“投影的重编码”，**同一份截断在两个方向上一起截断**，
所以砍掉行的投影照样 `passes=True`。

这不是推断，是实测：把 `clean_archive.xml` 的投影砍到 1 行，`cross_check_roundtrip` 仍返回
`passes=True`。这条限制已经写成自检里的**固定负向对照** `guard:crosscheck_limitation_pinned`：
它断言“截断投影必须能通过 cross-check”，一旦有人想把这个检查的能力吹大，
对照就会失败。真正的投影忠实性证据是 §3.1（对着游戏自己写的 DBC 比）和 §3.4（叶子级 path 全等）。

### 3.4 第三证明：内联路线 vs 真正手工走 CLI 链（任务书 route (a) 的原话）

任务书对路线 (a) 的要求是「内联复用 xml2dbc→decode 链 … **证明与显式走链 verdict 逐条一致**」。
前两节证明的是另外两件事（对游戏 DBC 等值、编码往返自洽），都没有真正跑过命令行链。
`scripts/preflight_xml_cli_chain.py` 补上这一条：它把 `scripts/xml2dbc.py`（XML→.dbc）、
`modding_decode_dbc.py` 的解码器（.dbc→JSON）、`editor_preflight.py`（JSON→verdict）**当成三个
独立步骤依次执行**，再与内联投影的判定逐条比较。

结果（`cli_chain_equivalence.json`）：

| 档案 | 内联 | CLI 链 | 判定 |
|---|---|---|---|
| 世界0.3.2 | 10309 行 / 0 违规 | 10309 行 / 0 违规 | 相等（候选数亦相等） |
| 世界0.26.1 | 10053 行 / 0 违规 | 10053 行 / 0 违规 | 相等 |
| 中国入欧洲 | 217 行 / 4 违规 | 217 行 / 4 违规 | 相等 |
| 世界0.3.6 | 10997 行 / 1 违规 | **CLI 拒绝编码** | 不可比（见下） |

**世界0.3.6 这一格是本任务最有信息量的发现，不是失败。** 原因是确定的：

```
xml2dbc: error: Xml2DbcError: read-side field-code map missed output codes: ['idlT']
```

`pitch_condition` 与 `Tldi` 两条别名指向的 wire code（`dnoc`、`idlT`）**都不在
`reports/editor_gen/replicate/codec_tables.json` 里**（实测 `code_to_id` 与 `id_to_code` 均无）。
这两个 code 是从用户自己的 `世界0.3.6.fmf` 解码后反推出来的（§见别名证据），内联路线允许使用，
而 `xml2dbc.py` 会做一次回读校验（read-side map），拒绝写出**自己读不回来**的 code。

所以两条路线在这份档案上**确实不等价**，且不等价的方向是：内联能处理，CLI 不能。
这正好说明这条验证不是走过场 —— 只比较"内联 vs 编码往返"（§3.3）永远发现不了这一点。
要消除差异需要把这两个 code 补进 codec 词汇表（并带回读侧映射），那属于 `xml2dbc.py` /
codec 表的范畴，本任务按纪律**未修改** `xml2dbc.py`，故如实记为**已知能力差异**，
脚本输出中标 `[CLI-REFUSED]` 并给出原因，不计入"相等"。

另外记录两处环境事实（不修，只记）：
- `xml2dbc.py` 硬性要求 `reports/editor_presets/preset_field_map.json`，本工作区没有该文件，
  而内联路线把这张可选交叉引用表当空表处理 —— 这是又一处"CLI 比内联严格"的地方。
  脚本用 wrapper 传入空表，不改 `reports/` 下共享路径；
- `modding_decode_dbc.py` 的 `--output-dir` 被限制在 `reports/editor_fmf/` 内，而该路径在本
  worktree 中是**指向主仓的 junction**，写进去会违反只读纪律。脚本改为在进程内调用它的
  `parse_payload`（同一个解码器），输出写进 `tmp_b44/`。

### 3.5 叶子级保真度（为什么这 4 份能对齐）

规范化 path+value 逐叶子比较（XML 投影 vs 游戏 DBC 解码）：

| 档案 | 叶子数(XML/ref) | path 差 | 残值差 |
|---|---|---|---|
| 世界0.3.6 | 81058 / 81058 | **0** | 31（全为 compact 有符号/无符号表示差，`rati/olvl/nwvl` 的 -1 vs 255） |
| 世界0.3.2 | 70976 / 70976 | **0** | 8（同类） |
| 中国入欧洲 | 2048 / 2048 | **0** | 1（`odvl` -1 vs 255） |
| 世界0.26.1 | 68688 / 68723 | **0** | 8（同类） |

path 差为 0 说明**字段名/层级完全一致**。残值差全部是 `xml2dbc` 把整数统一写成 0x01、
而游戏用 0x11/0x12 compact 编码，以及 compact 无符号对 -1/-2 的表示差（255/254）。
这些字段不落在任何规则的值判定上（`rati` 无 enum/range 目标，或直接 skip），所以 verdict 不受影响——
这一点正是 §3.1 用逐条比较确认过的，而不是"应该不影响"。

---

## 4. 规则 × 样本矩阵

### 4.1 提交进 git 的 10 份 fixture

`python -I scripts/make_preflight_xml_fixtures.py --check` 保证磁盘内容 = 生成器输出。
重复度数：每份违规 fixture 只含 1 个违规变更，`caught_rules` 必须**恰好等于**期望集合（多报也算 FAIL）。

| fixture | 期望规则 | 说明 |
|---|---|---|
| `clean_archive.xml` | （无违规） | 同时作为 `--self-test` 基线；含 9 条规则各自的**真能被执行到**的正例。自检要求：0 违规 **且** `checks_skipped_or_gated` 为空 **且** 9 条规则候选数全 >0（见 §4.4） |
| `db_change_shape.xml` | DB-CHANGE-SHAPE | 缺 `version` 外层键 |
| `opcode_shape.xml` | DB-CHANGE-OPCODE-SHAPE | DELE 的 `new_value=false` |
| `lsop_shape.xml` | DB-CHANGE-LSOP-SHAPE | `lsop=1` 缺 `valu`/`olvl` |
| `duplicate_change.xml` | DUPLICATE-CHANGE | 同一变更出现两次 |
| `enum_out_of_range.xml` | ENUM-OUT-OF-RANGE | `club.Calt.cate=99`（schema 声明 0..5） |
| `schema_value_range.xml` | SCHEMA-VALUE-RANGE | `stadium.Ssds.capc=200000`（声明 0..100000） |
| `dangling_reference.xml` | DANGLING-REFERENCE | `club.Calt.cmid=999` 不在 `--known-ids` 的 competition 索引里 |
| `date_reversed.xml` | DATE-START-AFTER-END | `start_date=20251231 > end_date=20240101` |
| `ssds_add_forbidden.xml` | SSDS-ADD-FORBIDDEN（+ LSOP-SHAPE） | 对 `allow_add=false` 的 `Ssds` 送整条新项 |

`ssds_add_forbidden` 的两个规则是**结构耦合**：一个"给 allow_add=false 送新项"的载荷，
按定义就是 `lsop=1` 且缺 `olvl` 快照。这不是 fixture 写错，期望矩阵用 `also_caught` 显式记下。
（DBC 路由的既有用例 `Ssds_fixture_shaped_insert` 也是同样的双命中，两条路线行为一致。）

### 4.2 真数据矩阵：把违规注入真实档案

小 fixture 只能证明"玩具文档上会响"。`scripts/preflight_xml_rule_matrix.py` 把每份 fixture 的违规行
嫁接到真实档案上，看规则是否在**真实数据**上真的响，并同时复核两条路线仍相等。
复现：`python -I scripts/preflight_xml_rule_matrix.py`（基线 中国入欧洲）与 `--base 世界0.3.2.xml`。

| 规则 | 中国入欧洲基线 → 注入后 | 世界0.3.2 基线 → 注入后 |
|---|---|---|
| DB-CHANGE-SHAPE | 0 → 1 | 0 → 1 |
| DB-CHANGE-OPCODE-SHAPE | 0 → 1 | 0 → 1 |
| DB-CHANGE-LSOP-SHAPE | 0 → 1 | 0 → 1 |
| DUPLICATE-CHANGE | 4 → 5 | 0 → 1 |
| ENUM-OUT-OF-RANGE | 0 → 1 | 0 → 1 |
| SCHEMA-VALUE-RANGE | 0 → 1 | 0 → 1 |
| DANGLING-REFERENCE | 0 → 1 | 0 → 1 |
| DATE-START-AFTER-END | 0 → 1 | 0 → 1 |
| SSDS-ADD-FORBIDDEN | 0 → 1 | 0 → 1 |

**9/9 全 PASS**，且每次注入后 `verdicts_equal=true`（XML 路线 vs 编码-解码路线）。
两份归档都跑过：`rule_matrix.json`（中国入欧洲）/ `rule_matrix_世界0.3.2.json`。

### 4.3 真实档案实际覆盖到的规则（不可能靠构造）

`inspect_decoded` 现在对每条规则输出 `rule_candidates_evaluated`（同一代码路径内的计数，不是第二遍扫描），
所以"这条规则在这份档案上到底看了几行"是机读的。四份真实档案的完整数字（全部 9 条规则都出现，
没有出现 = 真的看了 0 行，不是报告时漏写）：

| 规则 | 世界0.3.6 | 世界0.3.2 | 世界0.26.1 | 中国入欧洲 |
|---|---|---|---|---|
| DB-CHANGE-SHAPE | 10997 | 10309 | 10053 | 217 |
| DB-CHANGE-OPCODE-SHAPE | 632 | 632 | 589 | **0** |
| DB-CHANGE-LSOP-SHAPE | 472 | 207 | 198 | 34 |
| DUPLICATE-CHANGE | 10365 | 9677 | 9464 | 217 |
| ENUM-OUT-OF-RANGE | 6004 | 5595 | 5397 | 206 |
| SCHEMA-VALUE-RANGE | 6004 | 5595 | 5397 | 206 |
| DANGLING-REFERENCE | 1679 | 1500 | 1312 | 128 |
| DATE-START-AFTER-END | **0** | **0** | **0** | 3 |
| SSDS-ADD-FORBIDDEN | 384 | 128 | 128 | 7 |

这两行的数字比早期版本大（世界0.3.6 曾报 4380 → 现 6004），不是规则变动，是 §4.6 那个
`_change()` 修复的**连带效果**：修复前凡走"成对字段码"形态的记录（`{id,DBID,Nnat}` 之类）
`value` 一律是 None，这些行连候选都不算；修复后它们被读出来，自然进入枚举/值域判定。
新增的主要来源实测为 `person.Ptyp / Pife / PCJO / PSJO / Pces`（各 544 行）与
`stadium.Ssds.capc`（128 行）、`club.Crep`（40 行）等。
**判定结论没变**（违规数仍是 1/0/0/4，skip 计数完全相同），
即这批行本来就该被看过，只是此前没看。

两个 `0` 都有确定原因，不是缺陷：

1. **中国入欧洲 的 OPCODE-SHAPE = 0**：这份档案只改国家/赛事属性，没有一条 `ADDR/COPY/DELE` 记录级
   操作（实测 `property` 分布：ADDR=0 / COPY=0 / DELE=0），所以操作码形状规则无可判。
2. **世界0.3.x 的 DATE-START-AFTER-END = 0**：三份"世界"档案基本只写球员字段（`Pdob/Pcex/Pcti...`）。
   唯一命中日期区间父字段的是 世界0.3.6/0.3.2 各 1 条 `club.Cafl`，而它是一条 `lsop=3` 的
   整项删除（载荷只有 `id`+`lsop`，无日期子字段），所以日期规则得不到可排序的起止值而 0 候选。
   换句话说：不是规则没跑，是这几份档案真的没有会产生日期候选的载荷。

反过来说明第三条：**中国入欧洲 的 DATE-START-AFTER-END = 3 是真的看了 3 行**（`nation.Nnfr` 的 `endt`
子字段），但这 3 行的新值在静态视角下不可排序（变更载荷里没有直接可读的日期标量），
因此全部计入 `date_opaque=3` 而不是判为合规。所以：
**该档案的日期规则是 "3 个候选全部不透明"，不是 "3 个候选均合法"。**

这些 `0` 都由 §4.2 的注入矩阵覆盖：把对应违规行注入真实档案后规则确实会响（1 违规），
所以"真实档案上 0" 与"规则坏了" 是两件事。

DANGLING-REFERENCE 那一栏此前被我解释成"没有完整索引，所以按设计 gated"。**这个解释是错的**，
真相是一个实现缺陷，见 §4.6。简要说：即使把完整索引喂进去，这条规则在真实档案上也判不了——
`_change()` 只从 `nwlv.valu` 取新值，而这几份档案里所有记录级外键编辑都把值放在
`DBID` 旁边的**目标字段自己的四字符码**下：

```
nwv = { id, DBID, Nnat }    person.Pnti -> nation
nwv = { id, DBID, comp }    award.AWmi -> competition
nwv = { id, DBID, Ttea }    person.Pcti -> team
```

于是 1679 个候选的 `value` 全是 `None`，规则"什么都没报"其实是"什么都没判"。
这与本通道反复修的形态完全相同，只是这次发生在**规则内部**而不是测试脚手架里。

### 4.4 一个已修正的真实缺陷："正例"曾经是空的

初版 `clean_archive.xml` 声称覆盖了每一条规则的正例。逐条查 `rule_candidates_evaluated` 后发现两处
**正例实际没被执行**，即断言与事实不符：

| 问题 | 表现 | 原因 |
|---|---|---|
| 日期正例无效 | `DATE-START-AFTER-END` 候选 2 个，但 `date_opaque=2` 两个全被 skip | 用了 `<date id="value" .../>` 写新值，投影后是 0x20 不透明线值，规则无法排序 → 只看不判 |
| 引用正例缺失 | `DANGLING-REFERENCE` 候选 **0** | 那条 `cmid` 原在 `cate` 的 `olvl` 快照里（快照不是变更值），没有任何一条变更真正把外键当 nwvl 写 |

修正后（9/9 规则候选全 >0，skip 为空）：

```
DANGLING-REFERENCE       1     DATE-START-AFTER-END     2
DB-CHANGE-LSOP-SHAPE     5     DB-CHANGE-OPCODE-SHAPE   2
DB-CHANGE-SHAPE          7     DUPLICATE-CHANGE         5
ENUM-OUT-OF-RANGE        4     SCHEMA-VALUE-RANGE       4
SSDS-ADD-FORBIDDEN       1
```

更重要的是**加了结构防线**，使同类错误以后不可能静默通过。`--self-test` 对干净基线不再只要求
"0 违规"（一个从未跑过的规则也满足这个条件），而是同时要求：

1. `violations == 0`；
2. `checks_skipped_or_gated` 为空（排除 opaque/gated 造成的假正例）；
3. **`RULES` 里每一条规则的候选数都 > 0**，否则输出 `unevaluated_rules` 名单并判 FAIL。

防线做过反向验证（故意退化 fixture）：

| 故意退化的方式 | 自检结果 |
|---|---|
| 日期正例改回 `<date>` 不透明值 | `pass=False`，`skipped={'date_opaque': 1}` |
| 删掉外键正例那条变更 | `pass=False`，`unevaluated_rules=['PREFLIGHT-DANGLING-REFERENCE']`（直接点名） |

这个缺陷值得写进报告而不是默默修掉，因为它的形状很有代表性：**"0 违规" 看起来是正面结果，
实际上可以被"根本没判"伪造**。同样的陷阱也存在于对外部数据的描述上（参见 §4.3 的两个 0）。

### 4.5 同一形状在等值判据上又出现了一次（已修）

§4.4 修完“正例可以是空的”之后，**同一个形状在更强的证据上复发**：等值证明原本只比
verdict 序列。两份空违规列表相等，与“投影一整份档案都丢了”完全无法区分 —— 实测把
世界0.3.2 的投影砍到 1 行，旧判据仍判“等值”。

修法与 §4.4 同构：判据从 1 条变 3 条（verdict + 每规则候选数 + skip 统计），并在报告表里
把 4 条配对拆成 **2 条非空**（规则真响过）+ **2 条空**（0==0），不把后者算成同等强度的证据。

**更该记的是第二层错误：我第一版"验证防线有效"的做法本身是假的。** 当时我把
`evaluated_equal` 硬编码成 `True` 再跑回归，结果 PASS，我据此宣布"退化测试证明防线有效"。
但那个断言只检查“上报字段是不是 True”，把字段写死当然还是 True —— 它**不可能**发现谓词被改弱。
真正的验证必须给防线喂一个**它应该拒绝**的输入（negative control）：现在的自检里有 3 条
固定对照，分别断言

| 对照 | 断言 | 退化后表现 |
|---|---|---|
| `guard:truncated_projection_detected` | 判据必须能区分完整投影与 1 行投影 | 判据退化成只看 verdict → **FAIL** |
| `guard:unevaluated_rules_detected` | 1 行投影必须留下未执行的规则 | 把遍历改成常数空表 → **FAIL** |
| `guard:crosscheck_limitation_pinned` | 截断投影必须能通过 cross-check（钉住其能力边界） | 吹大 cross-check 能力 → **FAIL** |

三条都已实测会响（改弱判据各自触发对应 FAIL），回归项 `preflight_xml` 也强制要求
`>=3` 条对照存在且全绿，删掉对照会直接 FAIL。

### 4.6 第四次：这次缺陷在规则内部——DANGLING-REFERENCE 在真实档案上从未真正生效

前几节的缺陷都在**验证装置**里（fixture、判据、报告数字）。这一次在**被测系统内部**：
9 条规则中的 DANGLING-REFERENCE 在四份真实档案上，从来没有真正判定过一行。

诊断路径（值得记，因为每一步都推翻了上一步的说法）：

| 我以为 | 实测 | 结论 |
|---|---|---|
| 缺索引所以 gated | 给了空索引：1679 候选全部 `reference_index_missing_table` | 保守行为正确，但仍是没判 |
| 那就给真实索引 | 给了全覆盖索引：仍然 1679 个候选全部 `value is null` | **不是索引问题** |
| 档案里没有外键值 | 1679 个候选的 `nwlv` 里有 `DBID`+`Nnat`/`Ttea`/`comp`/`stad` | 值**在**，只是没被读到 |

根因：`_change()` 只认 `nwv.valu`，而记录级外键编辑把值放在目标字段码下。修 `_change()`：
当 `valu` 缺失且 `nwlv` 里除簿记键外**恰好剩一个**字段码时，取它作为新值（`>1` 个不猜，保持保守）。

修复前后（同一份档案、同一套索引）：

| 指标 | 修复前 | 修复后 |
|---|---|---|
| 世界0.3.6 可解析引用 | **0 / 1679** | **1624 / 1679** |
| 世界0.3.2 | 0 / 1500 | 1500 / 1500 |
| 世界0.26.1 | 0 / 1312 | 1312 / 1312 |
| 中国入欧洲 | 0 / 128 | 128 / 128 |
| 删掉 1 个 competition ID 后的报出数（世界0.3.6） | 0（规则是死的） | **30 条 ERROR**，精确指向该 ID |

剩余的 55 个 null（0.3.6）是 `lsop` 删除载荷等无可读值的情形，规则如实不判。

**这条修复由新脚本 `preflight_xml_reference_index.py` 守住**：它用档案自身携带的外键值构造索引
（所以"干净"是真干净，不是假设），要求规则判完每个候选，然后**删掉一个索引 ID 要求它必须报出**
——"不能失败的规则不是检查"。接入回归后，把 `_change()` 退化回旧行为会立刻 FAIL 并点名四份档案
`DANGLING-REFERENCE cannot fire ... the rule is still effectively dead`。

顺带说明为什么此前三条证明都没发现它：§3.1 等值是"两条路线在同一个规则集下判得一样"，
而这条规则在**两侧同时失效**，等值依然成立；§4.2 注入矩阵用的是 fixture 形状，
fixture 里的外键行本来就是 `valu` 形态。**等值不能证明规则活着** —— 这是本通道最该记住的一条。

### 4.7 同一形状第三次出现：本报告里的数字没人核对过

前两节修的都是**代码**里的假证据。报告本身也是证据，而它由手写表格组成 —— 于是同一个问题
第三次出现：**没有任何东西核对这些数字**。改了 fixture、改了判据、换了数据，报告仍会印着旧数字，
而"报告看起来是对的"这件事无法由报告自身证明。

修法：`scripts/check_preflight_doc_numbers.py` 把报告里的表格解析出来，逐格与机读 JSON
（`route_equivalence.json` / `user_xml_runs.json` / `rule_matrix*.json`）+ 现场 `--self-test`
对比，**共核对 112 个数字**，任一不符即退出码 1。已接入回归项 `preflight_xml`。

写这个脚本时又踩了同一个坑，值得记下来：第一版用"表格里有 `中国入欧洲` 这个字样"来定位，
结果抓到的是 §1 的验收线对照表（它含同样的字样），§4.3 那张 36 格的候选数表**一格都没被检查过**，
脚本照样打印 PASS。定位改成"表头必须同时含 `规则/世界0.3.6/世界0.3.2/世界0.26.1/中国入欧洲`"后，
检查数字从 76 涨到 112 —— 也就是说前一版有 36 个数字是**假通过**。

反向验证（故意改错报告，确认能抓到）：

| 漂移位置 | 检查器输出 |
|---|---|
| §4.3 `DB-CHANGE-LSOP-SHAPE` 中国入欧洲 34→35 | `report says '35', data says 34` |
| §4.3 `DANGLING-REFERENCE` 中国入欧洲 128→129 | `report says '129', data says 128` |
| §4.3 `SSDS-ADD-FORBIDDEN` 中国入欧洲 7→8 | `report says '8', data says 7` |
| §6 世界0.3.6 违规 1→2 | `report says '2', data says 1` |
| §4.2 `DUPLICATE-CHANGE` 4→5 改成 4→6 | `report says '4→6', data says '4→5'` |

5 处全部抓到，恢复后回到 PASS。这个检查器本身也不依赖 `tmp_b44/`（移走后仍 PASS）。

---

## 5. 边界：XML 路线天然测不到什么

诚实列出，避免把"没报"当成"没问题"：

1. **DANGLING-REFERENCE 默认不生效**。需要 `--known-ids`（完整目标表 ID 索引）。缺索引时计入 skip。
   这条规则对 XML 与 DBC 路线同样受限——不是 XML 独有的短板。
2. **枚举/值域判定要求 schema 唯一定义**。同一字段码在多个实体下定义不同（或带歧义）时不猜，
   计入 `enum_ambiguous_or_opaque`（世界0.3.6 = 544 条）。XML 路线与 DBC 路线 skip 数完全相同，
   说明这个门槛来自 schema 而非投影。
3. **不透明 4 字节日期**（wire 0x20）无法排序 → 计入 `date_opaque`（中国入欧洲 = 3）。
   XML 里 `date` 元素带 year/month/day 属性，投影后仍按 0x20 原样保留，不额外解释。
4. **投影层不认识的字段 id 直接拒绝**，不进规则。这是刻意的：宁可退出码 2 明确报
   `unmapped XML field id ...`，也不做 raw-id fallback 静默塞进去。当前 vocabulary 覆盖
   403 observed 对 + 2249 schema 反拼候选（其中 40 个歧义已拒绝），实测 4 份真实档案只需 2 条字面别名。
5. **宿主侧执行语义（0x11/0x12 compact 编码、`is_client_field`/`is_language_field` 等
   编辑器簿记字段）不在 9 条规则范围内**。XML 有这些字段，投影也保留了，但没有任何规则读它们。
6. **非 UTF-8 文件不猜编码**。编辑器写的是 UTF-8；GBK 文件会直接失败（退出码 2）并给出
   "not valid UTF-8（首个坏字节偏移）"的提示，而不是按猜测的编码硬读——猜错会静默产生错误值，
   那比拒绝更危险。见 §5.1。
7. **一切结论止于 L1**。没有向编辑器/游戏加载任何产物。verdict 相等说明"这两份数据在同一个
   静态规则集下判定一致"，不等于"编辑器会接受这份 XML"。L4 仍是 0。

### 5.1 失败时要说人话（本段补的可用性修复）

规则算得对但报错看不懂，等于用户拿不到结论。此前所有输入失败都只印一行
`cannot project X via the editor_xml route: not well-formed (...)`，把"该怎么改"留给用户猜。
现在对最常见的三类误用给出定位到具体文件的提示（其余失败保持原样，不硬凑提示）：

| 场景 | 附加提示 | 实测退出码 |
|---|---|---|
| 文件不是 UTF-8（中文 Windows 常见，被 GBK 编辑器另存） | 报出**首个坏字节偏移**，说明编辑器写 UTF-8、建议另存为 UTF-8 | 2 |
| `.xml` 里其实是 JSON（导出文件改名改错） | "looks like JSON, not editor XML"，建议改成 `.json` 走 decoded 路线 | 2 |
| `--xml` 指向非 XML 文件 | 点名是 `--xml` 强制了 XML 路线，建议去掉该开关让各输入自己选路 | 2 |

三类都写进了回归项（`input diagnostics actionable`），并做过反向验证：删掉任一条提示文本，
回归立刻 FAIL 并指出是哪一类（`GBK input is rejected without an encoding hint` /
`JSON saved as .xml is rejected without saying it looks like JSON`）。

同类失败**不该**产生提示，也已验证不产生：未知字段 id（`unmapped XML field id`，本身够清楚）、
零字节文件、结构完整但 `<list id="db_changes"/>` 为空的档案（这是**合法**编辑器输出：
0 变更、0 违规、退出码 0，不是错误）。

---

## 6. 真实样本实跑：4 份用户 XML

复现：`python -I scripts/editor_preflight.py <xml...> --cross-check --output <json>`
（实际执行用的是复制进 `tmp_b44/fixtures/` 的副本，用户 Documents 全程只读。）

| 档案 | 变更行 | 违规 | 规则分布 | skip 统计 | cross-check |
|---|---|---|---|---|---|
| 世界0.3.6 | 10997 | **1** | DUPLICATE-CHANGE 1 | enum 歧义 544 / 引用 gated 1679 | 等值 ✅ |
| 世界0.3.2 | 10309 | 0 | — | enum 歧义 544 / 引用 gated 1500 | 等值 ✅ |
| 世界0.26.1 | 10053 | 0 | — | enum 歧义 544 / 引用 gated 1312 | 等值 ✅ |
| 中国入欧洲 | 217 | **4** | DUPLICATE-CHANGE 4 | 引用 gated 128 / 日期不透明 3 | 等值 ✅ |

唯一一类检出是**完全重复的变更**（WARNING）。没有任何 ERROR 级问题。
这些档案是用户在用、并且已经被编辑器保存过的，所以 0 ERROR 与"能保存成功"是一致的；
但**这不构成任何 L4 证据**，本轮没有做加载实测。

投影字段解析来源（每份档案独立计数）：

| 档案 | observed 直接命中 | schema 反拼命中 | 字面别名命中 |
|---|---|---|---|
| 世界0.3.6 | 84723 | 2727 | `pitch_condition` 384 / `Tldi` 1 |
| 世界0.3.2 | 76768 | 0 | — |
| 世界0.26.1 | 74174 | 0 | — |
| 中国入欧洲 | 11112 | 0 | — |

（schema 反拼只在 世界0.3.6 被用到，因为有 `pitch_condition`/`sage` 一类未观测拼写。）

---

## 7. 与 editor_validate.py 的口径差异（不许混称）

任务书提到 世界0.3.6 在 `editor_validate.py --tests db` 下是 0 error / 124 warning。本轮实测：

| 档案 | editor_validate 状态 | error | warning | 主要内容 |
|---|---|---|---|---|
| 世界0.3.6 | PASS_WITH_WARNINGS | 0 | **124** | field_code_not_in_schema 48 / dependency_not_satisfied 28 / enum_table_unavailable 21 / field_type_mismatch 18 / hidden_dependency 6 / debug_only 1 / unknown_list_op_shape 2 |
| 世界0.3.2 | PASS_WITH_WARNINGS | 0 | 119 | 同类分布 |
| 世界0.26.1 | PASS_WITH_WARNINGS | 0 | 118 | 同类分布 |
| 中国入欧洲 | PASS_WITH_WARNINGS | 0 | 178 | 同类分布 |

**为什么 preflight 是 0-4 而 validate 是 118-178：两者不是同一层，也不是同一件事。**

- `editor_validate.py`：**schema 结构校验**。逐个 XML 字段元素（世界0.3.6 = 83722 个 field element）
  查"这个码在 schema 里吗 / 类型对吗 / 枚举表在吗 / 依赖满足吗"。warning 数随文档体积线性增长。
- `editor_preflight.py`：**db_changes 行为预检**。只看会真正改写数据库的 change 行，
  且只在 schema 能唯一定位时才判定；歧义/不透明一律 skip 并计数。

所以：**validate 的 warning ≠ preflight 漏报；preflight 的 0 违规 ≠ validate 的 warning 是假阳性。**
两边都不引用对方的结论。机读对照见 `validator_cross_check.json`（含 `why_they_differ` 字段）。

---

## 8. 复现清单

```powershell
# 主证明：XML vs 游戏自身 DBC（4/4 等值）
python -I scripts/preflight_xml_equivalence.py

# 真数据规则矩阵（9/9 规则在真实档案上真的会响）
python -I scripts/preflight_xml_rule_matrix.py
python -I scripts/preflight_xml_rule_matrix.py --base 世界0.3.2.xml

# 自检 20 用例（7 DBC + 10 XML + 3 防线负向对照）
python -I scripts/editor_preflight.py --self-test

# fixture 与生成器是否同步
python -I scripts/make_preflight_xml_fixtures.py --check

# 真实档案实跑（XML 副本在 tmp_b44/fixtures/）
python -I scripts/editor_preflight.py tmp_b44/fixtures/世界0.3.6.xml `
    tmp_b44/fixtures/世界0.3.2.xml tmp_b44/fixtures/世界0.26.1.xml `
    tmp_b44/fixtures/中国入欧洲.xml --cross-check `
    --output reports/editor_gen/preflight_xml/user_xml_runs.json

# 全量回归 13 项
python -I scripts/run_regression.py
```

前置条件：`tmp_b44/fixtures/*.xml` 是用户 XML 的**副本**（git 忽略，需自行复制）；
`preflight_xml_equivalence.py` 还需要 `reports/editor_fmf/dbc_decoded/` 与 `tmp_b44/decode/`
下的参考解码 JSON。缺任一项时脚本会 SKIP/报缺失清单，不会假装通过。
`preflight_xml` 回归项只依赖提交进 git 的 fixture，因此不挑环境。
