# M2 第 4 轮：SCOUT_MANAGER / FFP 锚点闭包

## 证据、样本与复现

离线只读分析 `game_plugin.dll`（SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`，ImageBase `0x180000000`），使用 O4 SQLite direct-call/xref 图谱与 O8 RTTI/vtable 闭合。无动态执行。

- `scripts/m4_scout_ffp.py`：从 SCOUT_MANAGER / FINANCIAL_FAIR_PLAY_MANAGER 严格匹配 vtable 槽出发，展开 direct-call 深度 3；输出 `scout_ffp_callclosure.json`，共 5 个 vtable 根、189 个函数节点。
- `scripts/m4_scout_ffp_anchors.py`：独立从字符串或 `KNOWLEDGE_ARRAY` / `SCOUTED_PERSON` xref 选取上下文锚点，深度 2；输出 `scout_ffp_anchors.json`，295 个节点。此组锚点**并不等于**从 manager 虚表路径可达。
- 两脚本 `--selftest` 均通过；Python 使用 `py -V:3.12 -B`。

## SCOUT_MANAGER：对象/报告路径已见，评估公式未闭合

O8 严格 RTTI/vtable：`0x4F2E168` slot 0 → `0x2749040`；`0x4F2E178` slots 0/1 → `0x2749070`、`0x2740A20`；`0x4F2E1A8` slot 0 → `0x27490B0`。三个短入口主要调整 `this` 后调用 `0x27088C0`，表现为子对象/thunk 包装，而非评分实现。

`0x2740A20..0x2741FC3`（5,539 B，slot 1）读取 `[rdi+0x20]` 作为分派值，接受 `0..6` 并使用相对跳转表；多个分支调用序列化/对象方法，包括间接虚调用。其 RIP 引用是一组不可读的编码键字符串；在此根及三层 direct-call 闭包中未见 `KNOWLEDGE_ARRAY` 引用或可确认的 scout knowledge/能力概率计算常量。因此它更像 tagged-object/记录处理分派路径，不能据此命名为评估算法。

三层闭包中到达 `0x238D690`（深度 2）及 `0x2390A20`（深度 3），两者引用字符串 `SCOUTED_PERSON`；前者 4,046 B，有 5 个 O4 direct callers，且调用 `0x2394E30`、`0x2395FC0`、`0x23961F0` 等对象处理函数。该证据将其定位到“球探报告/SCOUTED_PERSON 对象处理”邻域，但不足以证明它计算球员评分或知识度。

另有独立 `KNOWLEDGE_ARRAY` xref：小型访问器 `0x28E2F0`、`0x28E3B0`、`0x28E470`（175/187/187 B）均进入通用构造/字段序列化 helper（例如 `0xFD9760`、`0x4940F50`、`0x4940F90`）；较大的 `0x10D4250`、`0x180D030`、`0x1811D30`、`0x1BCE3A0` 也引用该键，但分别处于更广的人员/数据库路径，当前不能确认其值就是 scout knowledge 百分比或评分。访问器的字段宽度/版本分支也未与游戏语义或 Schema 闭合。

## FINANCIAL_FAIR_PLAY_MANAGER 与可证 FFP 邻接逻辑

严格匹配 vtable `0x502AF40` slot 0 → `0x360D580..0x360D6B5`（309 B）。反汇编呈现容器元素遍历、引用计数/析构与释放路径，并尾调基类 helper；这是管理器清理/析构类入口，不是 FFP 校验核心。三层闭包未发现可确认的罚分/财务阈值公式。

经 O4 字符串 xref 找到几个**独立上下文锚点**：

- `0x1365FF70`（625 B）引用 `FINANCIAL_FAIR_PLAY_MANAGER::save` 诊断字符串。代码遍历数组、读取 sanction 对象并检查/写出元素；能证明保存/数据完整性路径存在，不能证明是 sanction 判定算法。
- `0x1901E20`（3,490 B）引用：`FFP rule sets a yearly threshold increase but no start year; escalation cannot apply without one`。可证该规则校验路径将“yearly threshold increase”与“必须提供 start year”关联；这是**配置完整性检查**，不是俱乐部财务计算或罚分阈值本身。此函数还引用 max-player rules 配置警告。
- `0x26C51D0`（14,893 B）是规则/数据解析邻域，引用 `FFP_STARTING_AMOUNT_TO_INCLUDE`、`FFP_CONTINENTAL_FINE`、`FFP_BOARD_TAKEOVER`、`FFP_EMBARGO` 等配置键；键名证明配置项存在，不提供其数值或执行公式。
- `0x2C69C20`（30,899 B）引用大量因违反 FFP 而扣分的新闻文本，证据指向处罚通知/叙事输出，不是处罚计算公式。

在这轮所检查的 manager/锚点闭包中没有识别出可归因到 FFP 规则的浮点系数或完整阈值计算。`scout_ffp_callclosure.json` 的唯一标量浮点读取是 `0x4EB62F0` 的 NaN sentinel（在 `0x238D690`），不作评分常量解释。未把普通对象布局偏移、分派 tag 或分配长度误报为业务常量。

## 结论与 held

- 球探报告对象、`KNOWLEDGE_ARRAY` 字段序列化访问器均有静态证据，但“球探属性评估/知识度更新”的输入、传播、量化尺度与计算公式仍 **held**；虚调用和异地 knowledge 引用尚未闭合。
- FFP 配置验证至少存在“年度阈值递增必须带起始年份”的明文规则；管理器 vtable 槽是清理路径，保存诊断、规则解析及新闻通知不等于 FFP 判定。俱乐部损益窗口、阈值比较、制裁选择/罚分公式与业务常量仍 **held**。
- O4/O8 是静态证据；直接调用闭包会漏掉间接/虚调用，函数范围取自异常目录，字符串标签不能独自证明语义。没有 L4 动态证据。
