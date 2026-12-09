# b44 PROGRESS — preflight XML 直入口

## 阶段 0（勘察，完成）
- preflight 9 规则 + self-test(7 用例) 已读；`--self-test` 默认 baseline
  `reports/editor_gen/batch_corner_stands/批量-世界0.3.2-边角看台.json` 在本 worktree **不存在**（gitignore 留盘），
  故 --self-test 当前直接 FileNotFoundError → 收尾必须换成可提交 fixture 作 baseline。
- 用户 XML 实测：世界0.3.2 / 世界0.26.1 / 中国入欧洲 三份可被 xml2dbc 投影（0 未映射 id）；
  世界0.3.6 有 2 个未映射 id：`pitch_condition`(384 次) / `Tldi`(1 次)。
- 用用户自己的 0.3.6 FMF（外部编辑器产物）实解对比：`pitch_condition` → wire code `dnoc`，
  `Tldi` → `idlT`（= 朴素反转）。→ 需要显式别名表。
- 投影保真度首测：世界0.3.2 XML 投影 vs 游戏产物 DBC 解码，70,976 个叶子节点 path+value **全等**，
  2,177 个日期 raw_hex 全等 → 0 差异。
- 路线选定：**route (a)**（xml2dbc 的 FieldMap+xml_to_decoded 内联投影成 dbc_decoded 形状，再跑同一 inspect_decoded）。
  理由见报告；load-bearing 证据 = XML+游戏自身 DBC 的 verdict 逐条等值（而非内联 vs CLI 同代码）。

## 阶段 1（XML 直入口实现，完成）
- `editor_preflight.py`：加路由 `is_xml_path`/`load_input`/`project_xml`/`project_xml_root`；
  `make_field_map()` 用 `FieldMap` 子类叠 `reports/editor_gen/xml_field_aliases.json` 的 2 条别名；
  `inspect_decoded(..., route=)`、`verdict_signature()`、`rule_candidates_evaluated`（每规则候选计数，
  全部 9 条恒出现，0 即"真的看了 0 行"）；`--xml/--cross-check/--quiet/--aliases/--codec-tables`；
  未映射 id / 缺文件 → 退出码 2 + 一行原因（不再 dump traceback）。
- 路线 (a) 落地：XML → xml2dbc 投影 → 同一 `inspect_decoded`。**未改 xml2dbc.py**。

## 阶段 2（fixtures + self-test，完成）
- `scripts/make_preflight_xml_fixtures.py` 生成 10 份 XML fixture + EXPECTED_MATRIX.json，
  提交进 `reports/qa/fixtures/preflight_xml/`（`.gitignore` 用 `reports/qa/fixtures/*` + `!preflight_xml/` 白名单）。
  每条规则 1 反例；`clean_archive.xml` 作基线并含各规则正例形态；`ssds_add_forbidden` 声明
  `also_caught=[LSOP-SHAPE]`（结构耦合，非 fixture 笔误）。
- `--self-test` 7 → **17 用例全 PASS**（7 DBC + 10 XML）。

## 阶段 3（等值证明，完成）
- 新增 `scripts/preflight_xml_equivalence.py`：XML vs 游戏自身编译的 DBC，按
  (record_index, rule_id, severity, details) 逐条比 → **4/4 全等**，skip 统计也全等。
  世界0.26.1 的 5 行尾差（编辑器补写字段）以 `record_count_delta:5` 明示。
- `--cross-check`（投影→encode→decode→再判定）4/4 verdicts_equal=True：证明投影无损。
- 新增 `scripts/preflight_xml_rule_matrix.py`：把每规则违规行注入真实档案（中国入欧洲 / 世界0.3.2），
  **9/9 规则真的响** 且注入后两条路线仍相等。

## 阶段 4（回归 + 报告，完成）
- `run_regression.py` 新增 `preflight_xml` 项 → **13/13 PASS（158.9s）**；基线 JSON 已更新。
- `reports/editor_gen/PREFLIGHT_XML.md`（设计决策/等值证明/规则×样本矩阵/真实样本/边界/口径差异）
  + `reports/editor_gen/HANDOFF_B44.md` 完成。
- 4 份真实档案实跑：世界0.3.6 1 违规(WARNING) / 0.3.2 0 / 0.26.1 0 / 中国入欧洲 4 违规(WARNING)。
  0 ERROR。L1 结论，**L4 仍为 0**。

## 阶段 5（终验复核，完成）
本段未改代码，只做验收复核与纪律检查。全部结论可复现：

- `--self-test`：17/17 PASS。`make_preflight_xml_fixtures.py --check`：11 文件与生成器同步。
- `preflight_xml_equivalence.py`：4/4 逐条等值（退出码 0）。
- `preflight_xml_rule_matrix.py`：9/9 规则在真实档案上真的响（failures=[]）。
- 退出码约定实测：`--help`=0 / 缺输入=2 / 有违规=1 / 缺失输入清单=1；三个新脚本 `--help` 均完整。
- **可移植性实测**：临时把 `tmp_b44/fixtures/` 移走后 `run_regression.py --only preflight_xml`
  仍 PASS（2.5s）→ 证明该回归项只依赖提交进 git 的 fixture，不碰 tmp_*、不碰用户 Documents。
- 缺失输入行为实测：`preflight_xml_equivalence.py` 无 XML 副本时报缺失清单并返回 **1**（不假装通过）；
  `preflight_xml_rule_matrix.py --base 不存在` 返回 **2** 并提示如何补。
- `tmp_b44/` 中间产物（fixtures/roundtrip/decode/sandbox/*.py）全部 git 忽略，无残留隐藏目录。
- 已补读 README.md（任务书通用纪律第 1 条此前只完成 AGENTS.md），与 AGENTS.md 口径一致，
  无与本任务冲突的额外约束。

### 收尾状态
- 分支 `work/b44-preflight-xml`，4 个提交，工作区干净（`git status --short` 空）。
- 回归 **13/13 PASS**；基线快照已刷新。证据等级 **L1**，**L4 = 0**（未启动游戏/编辑器）。

## 阶段 6（发现并修复一个真实缺陷：正例是空的）
前一段"终验复核"只验了脚本能跑、退出码对，**没有验“每条规则的正例是否真的被执行”**。逐条查
`rule_candidates_evaluated` 后发现两处断言与事实不符：

| 问题 | 实测 | 根因 |
|---|---|---|
| 日期正例无效 | DATE 候选 2，但 `date_opaque=2`，两个全被 skip | 用 `<date id="value" .../>` 写新值 → 投影成 0x20 不透明值，规则只看不判 |
| 引用正例缺失 | DANGLING-REFERENCE 候选 **0** | 那条 `cmid` 原在 `cate` 的 `olvl` 快照里；快照不是变更值，没有任何变更真把外键当 nwvl 写 |

即：`clean_archive.xml` 从来没验证过 DANGLING-REFERENCE 的正例，报告那句"含每条规则正例"是错的。

修复（`make_preflight_xml_fixtures.py` + `editor_preflight.py`）：
- 日期正例改成**可排序整数**（20240101 / 20250630），这是规则真正读的形状；
- 新增一条**真正的外键变更** `club.Calt.cmid=123`（命中 `known_ids` 的 competition），候选数 1；
- 修后 9/9 规则候选数全 >0，`checks_skipped_or_gated` 为空。

结构防线（这是本阶段更重要的产出）：`--self-test` 对干净基线不再只要求"0 违规"——
一个从未执行的规则也满足"0 违规"。现在同时要求：0 违规 **且** skip 为空 **且**
`RULES` 里每条规则候选数 >0，否则输出 `unevaluated_rules` 判 FAIL。

反向验证（故意退化 fixture，确认防线真的会响）：
- 日期改回 `<date>` 不透明值 → `pass=False`，`skipped={'date_opaque': 1}`
- 删掉外键那条变更 → `pass=False`，`unevaluated_rules=['PREFLIGHT-DANGLING-REFERENCE']`（直接点名）

复跑：self-test 17/17、fixtures 11 同步、等值 4/4、矩阵 9/9、**回归 13/13 PASS（156.9s）**。
报告新增 §4.4 记录此缺陷（"0 违规"可以被"根本没判"伪造），HANDOFF 关键事实第 8 条同步。

### 本段教训（写给后续接手）
"脚本能跑 + 退出码对"不等于"断言成立"。验收线里凡是**存在性**声明（"每条规则有正例"、
"每份档案覆盖"），都必须有一个**可机读的反证检查**去支撑，否则它会以"0 违规"的形状静默通过。

## 阶段 7（同一缺陷形状在等值判据上复发；以及"验证防线"的做法本身曾是假的）
上段修完"正例可以是空的"，我又犯了同形状的错，而且更深一层：

### 7.1 等值判据只有 1 条，空集合相等无法与"投影全丢"区分
原 `compare()` 只比 verdict 序列。实测：把 世界0.3.2 的投影砍到只剩 1 行，
violations 仍 0、verdict 序列仍相等 -> 旧判据判"等值"。4 条配对里有 2 条本来就是 0==0。
修法：判据扩到 3 条（verdict + 每规则候选数 + skip），报告表拆成「非空证据 2 条 / 空 2 条」，
JSON 加 `evidence_kind`/`non_vacuous`/`pairs_non_vacuous_passing`，不把 0==0 混算成强证据。
世界0.26.1 的 5 行尾差改为**显式声明 allowance**（PAIRS 第四列），比较公共前缀并把被排除的
5 行写进 JSON（`trailing_rows_excluded`），delta 变化会直接 FAIL 而不是被吸收。

### 7.2 我第一版"验证防线有效"的退化测试是假通过
做法：把 `evaluated_equal` 硬编码成 True，跑回归 -> PASS，我据此宣布防线有效。
错在断言只检查"上报字段是不是 True"，写死当然还是 True，**不可能**发现谓词被改弱。
正确做法 = negative control：喂防线**本应拒绝**的输入，断言它拒绝。
现自检固定 3 条对照：
- `guard:truncated_projection_detected`：判据必须区分完整投影 / 1 行投影
- `guard:unevaluated_rules_detected`：1 行投影必须留下未执行规则（否则守卫没读计数）
- `guard:crosscheck_limitation_pinned`：截断投影**必须**通过 cross-check（钉住其能力边界）

实测三条都会响：判据退化成只看 verdict -> 第 1 条 FAIL；遍历改成常数空表 -> 第 2 条 FAIL。
回归项要求 `>=3` 条对照存在且全绿，删掉即 FAIL。

### 7.3 顺带纠正报告一处错误陈述
§3.3 原文称 `--cross-check` "证明投影是无损的" —— 错。它比的是投影与投影的重编码，
截断两侧一起截断，砍行照样通过（已由第 3 条对照钉住）。已改写为"只证 encode/decode 往返"，
并指出投影忠实性来自 §3.1（对游戏自己写的 DBC 比）+ §3.4（叶子级 path 全等）。

复跑：self-test **20/20**、fixtures 11 同步、等值 **4/4（候选数亦全等）**、矩阵 9/9。

## 阶段 8（同一形状第三次出现：报告里的数字没人核对）
前两段修的是**代码**里的假证据。报告本身也是证据，而它全是手写表格 —— 于是同一问题第三次出现：
没有任何东西核对那些数字。fixture/判据/数据一改，报告会继续印旧数字，而"报告看起来对"
无法由报告自身证明。

修法：新增 `scripts/check_preflight_doc_numbers.py`，解析报告表格逐格对比机读 JSON
（route_equivalence / user_xml_runs / rule_matrix*）+ 现场 --self-test，**共 112 个数字**，
任一不符退出码 1；已接入回归项 `preflight_xml`。

### 8.1 这个检查器初版自己又犯了同一个错
第一版用"表格行里出现 `中国入欧洲` 字样"来定位表格 -> 抓到的是 §1 验收线对照表（含同样字样），
§4.3 那张 36 格候选数表**一格都没被检查**，脚本照样打印 PASS。定位改成"表头必须同时含
规则/世界0.3.6/世界0.3.2/世界0.26.1/中国入欧洲"后，检查数 76 -> **112**
（即前一版有 36 个数字是假通过）。

### 8.2 反向验证（改错报告，确认能抓）
漂移 §4.3 三格（LSOP 34->35、DANGLING 128->129、SSDS 7->8）、§6 违规 1->2、§4.2 4→5 改 4→6
→ 5 处全部报出并定位到具体格子；恢复后回到 PASS。

### 8.3 其他实测
- `--bogus` 退出码 2（用法错误），`--help` 完整；
- 移走 `tmp_b44/fixtures/` 后仍 PASS（不依赖 tmp_*，可移植）；
- 回归 `preflight_xml` 现报 "...3 guard negative controls green, doc numbers verified (112)"。

报告新增 §4.6 记录此事（含"初版假通过"的自我记录）；HANDOFF 关键事实第 11 条同步。

## 阶段 9（可用性：失败时要能看懂，且不猜编码）
前几段修的都是"证据会不会骗人"。本段换一个角度：**规则算得对，但用户看不懂报错，等于拿不到结论**。
此前所有输入失败只印一行 `cannot project X via the editor_xml route: not well-formed (...)`，
"该怎么改"留给用户猜。

### 9.1 补三类可操作提示（`_diagnose_input_failure`）
| 场景 | 提示内容 | 退出码 |
|---|---|---|
| 非 UTF-8（中文 Windows 被 GBK 编辑器另存） | 报**首个坏字节偏移** + 编辑器写 UTF-8 + 建议另存 | 2 |
| `.xml` 里其实是 JSON（导出改名改错） | "looks like JSON, not editor XML" + 建议改 `.json` | 2 |
| `--xml` 指向非 XML 文件 | 点名是 `--xml` 强制了路线 + 建议去掉 | 2 |

**不猜编码**是刻意的：猜错会静默产生错误值，拒绝比猜安全。

### 9.2 不该有提示的别硬凑（已实测）
未知字段 id（`unmapped XML field id` 本身够清楚）、零字节文件 -> 0 条 hint。
另外确认 `empty_changes.xml`（结构完整、`<list id="db_changes"/>` 为空）是**合法**编辑器输出：
0 变更 / 0 违规 / 退出码 0，**不是错误**。我最初写的 fixture 缺 `<list id="files">` 根结构，
那是 fixture 写坏，不是工具缺陷。

### 9.3 三步走写测试都踩了自己的假设
1. 首版回归用 `value="international"` 做 GBK 替换 -> clean_archive 里根本没这个值，
   替换静默无效、文件仍纯 ASCII、GBK 不失败 -> 回归 FAIL（GBK input should exit 2, got 0）。
   改成插入中文注释，不再依赖 fixture 具体内容。
2. `--xml` 误用测试拿 `.xml` 文件去测 -> 后缀本身就选 XML 路线，提示不成立（该提示只在
   `not is_xml_path` 时给）。改用 `.json` 文件配 `--xml` 才是真误用。
3. 反向验证两条断言都会响（删提示文本 -> 对应 FAIL 并点名是哪一类）。

复跑：回归 **13/13 PASS**（158.6s），`preflight_xml` 项现报
"...doc numbers verified (112), input diagnostics actionable"。

## 阶段 10（补上任务书 route (a) 真正要求的验证：vs 显式走 CLI 链）
任务书 route (a) 原文要求「内联复用 xml2dbc→decode 链 … **证明与显式走链 verdict 逐条一致**」。
此前三条证明分别是：对游戏 DBC 等值（§3.1）、编码往返自洽（§3.3）、叶子级保真（§3.5）——
**没有一条真正跑过命令行链**。本段补上 `scripts/preflight_xml_cli_chain.py`。

### 10.1 结果（`cli_chain_equivalence.json`）
| 档案 | 内联 | CLI 链 | 判定 |
|---|---|---|---|
| 世界0.3.2 | 10309 / 0 违规 | 10309 / 0 违规 | 相等（候选数亦等） |
| 世界0.26.1 | 10053 / 0 违规 | 10053 / 0 违规 | 相等 |
| 中国入欧洲 | 217 / 4 违规 | 217 / 4 违规 | 相等 |
| **世界0.3.6** | 10997 / 1 违规 | **CLI 拒绝编码** | **不可比** |

### 10.2 世界0.3.6 的拒绝是本任务最有信息量的发现
`xml2dbc: error: Xml2DbcError: read-side field-code map missed output codes: ['idlT']`
- `pitch_condition→dnoc` 与 `Tldi→idlT` 两条别名指向的 code **都不在
  `replicate/codec_tables.json`** 里（实测 `code_to_id` / `id_to_code` 均无）；
- 这两个 code 是从用户 `世界0.3.6.fmf` 解码反推的（L1 别名证据），内联允许用，
  而 `xml2dbc.py` 会做回读校验，拒绝写出**自己读不回来**的 code。
- 结论：两条路线在这份档案上**确实不等价**，方向是「内联能处理、CLI 不能」。
  这正是只比「内联 vs 编码往返」永远发现不了的东西 —— 证明这条验证不是走过场。
  消除差异需把两个 code 补进 codec 词汇表 + 回读映射，属 `xml2dbc.py` 范畴，
  按纪律**未修改**，故如实记为**已知能力差异**，脚本标 `[CLI-REFUSED]` 并给原因，不计入相等。

### 10.3 两处环境事实（只记不修）
- `xml2dbc.py` 硬要求 `reports/editor_presets/preset_field_map.json`，本工作区没有；
  内联把该可选表当空表。脚本用 wrapper 传空表，不写共享路径。
- `modding_decode_dbc.py --output-dir` 限定在 `reports/editor_fmf/`，而该路径在本 worktree
  是**指向主仓的 junction**，写进去违反只读纪律 → 改为进程内调用 `parse_payload`
  （同一解码器），输出写 `tmp_b44/`。

### 10.4 接线与验证
- 接入回归项 `preflight_xml`（"inline==CLI chain on 3 archive(s)"，+36s，总 203s）；
- 断言：可比档案必须全等（不等则 FAIL 并列出是哪几份）；被拒档案必须带原因
  （无原因 = 静默通过 = FAIL）；
- 反向验证：人为让 CLI 少算一条违规 → 输出 `[DIFF] ... 4 viol | cli 3 viol` 且**真实退出码 1**；
  恢复后退出码 0。两个 FAIL 分支（不等值 / 拒绝无原因）逻辑亦单独验证。

### 10.5 踩坑记录（都是我的假设错，不是工具缺陷）
- `runpy.run_path` 会以全新模块命名空间重执行，模块级补丁全部失效 → 改调 `xml2dbc.main()`；
- `modding_decode_dbc.py` 参数是 `--output-dir` 不是 `--output`；
- 别名文件结构是 `{"aliases": {...}}`，我按扁平结构取导致 `TypeError`；
- 给实例赋 `base.code_for = fn` 无效（需子类覆写），内联路线本来就是子类。

## 阶段 11（缺陷在规则内部：DANGLING-REFERENCE 在真实档案上从未真正生效）
前几段的缺陷都在**验证装置**里（fixture/判据/报告数字）。这次在**被测系统内部**：
9 条规则中的 DANGLING-REFERENCE 在四份真实档案上从来没有真正判定过一行。

### 11.1 诊断路径（每步都推翻上一步的说法）
| 我以为 | 实测 | 结论 |
|---|---|---|
| 缺索引所以 gated | 空索引：1679 候选全 `reference_index_missing_table` | 保守正确，但仍是没判 |
| 给真实索引就行 | 全覆盖索引：仍 1679 候选 `value is null` | **不是索引问题** |
| 档案里没外键值 | `nwvl` 里有 `DBID`+`Nnat`/`Ttea`/`comp`/`stad` | 值**在**，没被读到 |

根因：`_change()` 只认 `nwv.valu`，而记录级外键编辑把值放在**目标字段码**下
（`{id, DBID, Nnat}` 等）。修：`valu` 缺失且除簿记键外**恰好剩一个**字段码时取它；
>1 个不猜（保持保守）。

### 11.2 前后对比（同档案同索引）
| 可解析引用 | 修复前 | 修复后 |
|---|---|---|
| 世界0.3.6 | 0/1679 | **1624/1679** |
| 世界0.3.2 | 0/1500 | 1500/1500 |
| 世界0.26.1 | 0/1312 | 1312/1312 |
| 中国入欧洲 | 0/128 | 128/128 |

删 1 个 competition ID：修复前 0 条（规则是死的）→ 修复后 **30 条 ERROR**，精确指向该 ID。
剩 55 个 null（0.3.6）是 lsop 删除载荷等无可读值，如实不判。

### 11.3 为什么此前三条证明都没发现
§3.1 等值是"两条路线在同一规则集下判得一样"，而这条规则**两侧同时失效**，等值照样成立；
§4.2 注入矩阵用 fixture 形状，fixture 的外键行本来就是 `valu` 形态。
**等值不能证明规则活着。** 这是本通道最该记住的一条。

### 11.4 守住它
新增 `scripts/preflight_xml_reference_index.py`：用档案**自身携带**的外键值建索引（干净是真干净），
要求判完每个候选，再**删一个索引 ID 要求必须报出**（"不能失败的规则不是检查"）。
接入回归（+58s）；退化 `_change()` 回旧行为 → FAIL 并点名四份档案
"DANGLING-REFERENCE cannot fire ... still effectively dead"。
自检 20/20、等值 4/4 不受影响（修复只走新增引用路径）。

报告：更正 §4.3 那段错误解释，新增 §4.6 完整记录（含诊断表与前后对比）；HANDOFF 第 12 条同步。
