# FM24 Editor Database Test Schema 镜像

## 结论先行：资源定义的是测试 UI/数据模型，不是完整断言程序

检查了 `resources_modding/comp editor/comp editor/format/rule group/advanced/database test/*.xml` 的 10 个属性文件，并与 `reports/editor_schema/master.json` 的 `rule_groups` 对照。资源能证明编辑器有哪些测试控制、结果字段、列表形状、依赖显示条件和部分状态枚举；**没有提供大部分测试的执行谓词、比较方向或错误级别**。实际测试逻辑属于 editor.exe / 运行时。

一个可复现的覆盖缺口：`master.json` 对 `advanced\database test\test.xml#cmpt` 只记录外层 `cmpt: record` 字段，原 XML 中该 record 的嵌套 `fields`（含标准测试选择、fixture mode 等）没有展开到 master。本文对该项直接依据已提取的原始 `test.xml`，没有更改 master.json。

因此以下将“资源中明示的结果状态”与“真正的断言语义”分开；不把 UI `dependencies`（字段显示/可用条件）误当成数据库测试条件。

## 分类与失败等级口径

v2 目录将 10 个来源 XML 拆成 11 个测试项（harness 与 fixture scheduling 分列）：5 个 **exe_only**、6 个 **runtime_only**。此外，校验器单独提供 5 组 **static_checkable** 镜像定义，不把这些前置校验伪称为原始编辑器测试。

- **static_checkable**：只依赖 XML 中明示的值/列表/身份，可以复算；失败可升级 ERROR。仅覆盖本表列明的静态子集。
- **exe_only**：测试入口或结果字段已知，但判断谓词/比较方向在资源中缺失；需 editor.exe 实现才能验证。
- **runtime_only**：需要生成赛季、fixture、球队/球员分布、天气/比赛或其他运行时状态；静态 XML 无法执行。
- 在这些资源中可读到 `CRSt=1 Correct / 0 Wrong`（stage-rule 结果状态）、`EDer`（errors 文本列表）、`ETtc`（fixture-test assert 数）及 `ETer`（stop test if warning 控制）。这**不等于**每个测试的 severity 定义：`ETer` 是运行控制，`CRSt` 是结果值，资源没有给出通用 warning/error 映射或每条规则的 fail level。
- `ETts` 标准测试选择引用 `enum_values="EdST"`；当前 master/格式资源中没有该枚举的展开值。其可选测试列表因此标为 **exe_only**，不猜名称/谓词。

## 测试/结果数据目录

| 测试项 | 来源 XML / root record | 资源明确描述的记录类型、条件或结果 | 失败级别证据 | 静态模拟性 |
|---|---|---|---|---|
| 测试运行控制 | `test.xml` / `cmpt` | Test Competitions；按国家/级别选择待模拟 division；标准测试选择 `ETts`；日期/年份、ORDB 检查、自动修复、全局停止开关。`ETtf` fixture 模式：0=None、1=Basic（标签举例：连续主场/连续双赛）、2=Full（标签提到 small/large gaps）。 | 只有 `ETer` “Stop Test If Warning” 布尔控制；非测试 severity 定义。`EdST` 列表未提取。 | **exe_only**：控制字段可解析，选择哪个测试及其判断逻辑不在 XML。fixture scheduling 的实际执行另属 runtime_only。 |
| 赛程生成 | `test.xml` / `ETtf`，结果见 `comp test.xml`、`continent test.xml` | Basic/Full schedule test；输出包括日期、阶段、fixture count、fixture rows、球队/场地等。 | 只有结果/断言计数，没有按缺陷类型的等级。 | **runtime_only**：需运行 fixture 生成与赛季上下文。静态子集可校验明确的 `fixs` count/list 一致性。 |
| Competition season test | `comp test.xml` / `cpts` | 年份、阶段、排名、组、轮次、fixture、current teams；结果包含 champions/promoted/relegated 的计数及球队列表、`EDer` 错误文本、`ETtc` assert count。 | 没有 per-test severity；`EDer` 只有文本，assert 数量不说明 pass/fail。 | **runtime_only**：模拟赛季、阶段衔接与晋降级需要执行引擎。静态子集：明确的 `number_teams`/team-list 及 count/list 配对。 |
| Competition rules snapshot | `comp rules.xml` / `ctru` | stage index/type/name、group/round 的只读列表；字段布局从 `stage rules.xml` 插入。 | 无显式失败等级或比较公式。 | **exe_only**：stage/rule 解释与比较由 editor.exe 完成。仅 stage index 范围可静态校验。 |
| Stage rules comparison | `stage rules.xml` / `stgr` | 每条 rule 的标题、文本、CRSt status、Correct Rule、锁定游戏类型/年份、注释/bug number。 | `CRSt` 明示 1=Correct、0=Wrong；不是严重级别，也没有对应 expected-rule 算法。 | **exe_only**：判定某条规则是否正确的比较器未在 XML 中。 |
| Broken stage rules | `broken stage rules.xml` / `bStR` | 生成的 broken-rule 记录：competition、year、main/sub-stage index、heading、rule text、CRSt、correct rule、注释。 | 同样只有 Correct/Wrong 状态；生成条件和 fail severity 未给出。 | **exe_only**：输出模型静态可读，产生该列表的测试逻辑不在资源里。 |
| Imported team rules | `imported team rules.xml` / `imTR` | Date、rule type、rule index、description、starting index、team count、ignore teams、team rows（index/team/division/last division/seeding/group）。类型 1–12 标签包括 New Stage、Qualified Teams、Seeding For Round、Organise Non League Teams、Cup Round Adjustment、Team Pool、Real Life Teams、Group Team Requirements 等。 | 有 rule type 枚举和输入/结果字段，没有 pass/fail severity；team-picking 的语义需要 editor.exe。 | **exe_only**：可静态检查已存在 result rows 的明确数量配对；选人结果本身不猜。 |
| Club test | `club test.xml` / `cbts` | Season dates、loan players/loan rules、international-duty players、TV/prize money、kits、competitions、fixtures 等状态。部分字段标为 debug-only / not-copyable。 | 没有通用 severity 字段。 | **runtime_only**：依赖俱乐部、球员合同/赛季/比赛上下文。 |
| Nation test | `nation test.xml` / `ntts` | Events、world rankings、home/away/neutral kit、clubs used from divisions（info/min/max）、clubs、competitions、fixtures、postponements。 | 无通用 pass/fail severity。 | **runtime_only**：国家金字塔与 fixture/球队集成由运行时产生。若结果模型中同时存在 `info/mntm/mxtm`，三者的显式范围关系可静态检查。 |
| Continent test | `continent test.xml` / `ctts` | 年份下的 fixture groups；日期、fixture count、fixture rows 的时间/主客队/阶段/场地/比分等。 | 无通用 severity。 | **runtime_only**：fixture 排程结果需运行时。静态子集可检查明示的 fixture count/list 一致性。 |
| Stadium test | `stadium test.xml` / `stts` | Weather Forecast（date/temp/prec/wind）和按年份组织的 Fixtures。 | 无通用 severity。 | **runtime_only**：天气与场地比赛安排需测试运行。静态 XML 只能校验结构和标量。 |

## v2 实际实现的 static_checkable 子集

`python -I scripts/editor_validate.py --tests db` 会保留 v1 字段校验，并在 JSON `database_test_mirror` 增加测试镜像结果：

1. **顶层身份冲突**：同一 `file_type + 显式 DBID + branch` 被重复声明时 ERROR。只检查能从顶层 record 身份位置明确取出的 DBID，不把嵌套引用误当成对象身份。没有显式 DBID 的记录另用 diff 的 fallback identity 做覆盖提示；fallback 重复只报 `PASS_WITH_REVIEW` 元数据，不自动判错，因为复合 UID/比赛号可能表示不同年份/文件版本。
2. **Stage index 值域**：对 `file_type=comp/parent_comp/international` 下 `list id="stages"` 的显式 index 检查 `advanced/stage.xml#stag.index` 声明的 0..30。**不检查唯一性、连续性或阶段衔接**：数据中可存在互斥/条件阶段复用同一 index，不能仅凭 XML 判坏。
3. **显式 count/list 配对**：只在同一 record 同时存在对应整数和结果列表、且 item shape/锚点符合 schema 模型时检查：imported-team `tems`、fixture `fixs`、stage `number_teams`/`ETtm`、champions/promoted/relegated count/list。
4. **Nation test bounds**：若结果数据中有 `EDdu` 行，检查实际 club count `info` 落在 `mntm..mxtm` 范围内。
5. **overlay reference audit（partial）**：统计 schema 明示的数据库引用中有多少能在当前 overlay 找到目标。找不到的引用可能指向基础数据库，记录为 `external_or_unavailable`，**不升级 ERROR/WARNING**；要证明引用完整仍需原数据库/官方测试环境。

这些静态检查只在数据形状可唯一解释时运行；报告会列出 `PASS`、`FAIL` 或 `NOT_APPLICABLE`、检查条数和样例。复杂 stage handoff、晋降级平衡、ORDB 对照、测试结果生成和真正的 Correct/Wrong 判定仍保持 exe_only/runtime_only，不用猜测升级。

## EXE 查证范围

本轮没有定位 editor.exe/i64 中 2–3 个测试执行函数；IDA 分析是可选项，且数据库测试 XML 未暴露可靠的函数名/谓词映射。对照向量、晋降级平衡、fixture gap thresholds、loan/kit/eligibility outcomes 等均明确保留 **exe_only** 或 **runtime_only**，不伪造实现结论。
