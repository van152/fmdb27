# Track T26-01: FM27 俱乐部财务、预算分配、赞助/奖金、FFP与董事会信心原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436，19,064 家俱乐部已加载）**，完整挖出 FM27 俱乐部财务、转会/薪资预算分配、赞助/奖金/转播分成、FFP（财政公平）以及董事会信心/期望评价的**原始游戏逻辑**（结构体布局、函数 RVA、公式、常量表与实机验证）。

## 安全红线（绝对遵守）
1. **严禁**附加调试器、**严禁**下断点、**严禁**挂起线程、**严禁**写入 `fm.exe` 内存、**严禁**全进程 GB 级 dump。
2. 所有实机内存读取必须走只读通道：可使用 `<fm27game>\scripts\t25_live_broker.py` 或在 Python 脚本中轻量只读调用 `<work-root>\fmrte\fmrte2.0` 的 `Win32ProcessMemory(pid, read_only=True)`。
3. 静态分析优先使用 `<fm27game>\scripts\t25_re_toolkit.py`（基于 mmap，极速）与 `<fm27game>\runtime\live_t25\rtti_all.txt`。
4. **证据纪律**：禁止编造公式或猜测偏移；所有公式、常量、RVA、字段偏移必须有实际反汇编指令与实机只读数据交叉验证。

## 已有基线资产
- 标定配置：`<work-root>\fmrte\fmrte2.0\profiles\fm27\steam-26797085.toml`
- 基线实机快照：`<fm27game>\runtime\live_t25\snapshot_t0\`（含 `meta.json`、`pools_live.json`、100 家俱乐部样本）
- RTTI 全表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 已有研究参考：`<work-root>\fmrte\fmrte2.0\research\advanced_systems_report.md`、`<work-root>\fmrte\fmrte2.0\research\pools_transfer\report.md`

## 核心任务清单
1. **财务与董事会 RTTI / Vtable / 全局管理器定位**：
   - 从 `rtti_all.txt` 检索 `FINANCE`、`CLUB_FINANCE`、`BUDGET`、`FFP`、`SPONSOR`、`BOARD`、`CONFIDENCE`、`VISION`、`EXPECTATION`、`DEBT`、`LOAN`、`WAGE` 相关全部类与 vtable。
   - 定位活跃对象池（对照 `pools_live.json`）及全局单件。
2. **俱乐部财务结构体精确映射与实机抽样验证**：
   - 结合 `steam-26797085.toml` 中的 Club 指针与财务子结构，在实机 `fm.exe` 中只读采样至少 500–2000 家活跃俱乐部（涵盖顶级联赛、低级别、负债/富裕俱乐部）。
   - 验证余额（balance）、转会预算（transfer budget）、薪资预算（wage budget）、当前总薪资、转会分成比例（% transfer revenue retained）、赞助、债务、球场/青训/训练设施维护费等精确偏移。
3. **核心原始逻辑反汇编与公式还原**：
   - 追踪至少 3 个核心引擎逻辑的真实机器码函数（通过字段偏移/字符串/RTTI/xref）：
     a) **转会预算与薪资预算联动/分配公式**（预算滑块换算比率、赛季初预算计算、出售球员留成比例触发条件）
     b) **月度/年度财务结算与现金流更新**（收入/支出项汇总、赤字/破产/接管阈值、FFP/PSR 检查函数）
     c) **董事会信心与俱乐部愿景（Board Confidence / Club Vision）评分逻辑**（战绩、财务、转会、更衣室权重与解雇阈值）
4. **独立实机只读验证脚本**：
   - 编写 `verify_club_finances_live.py`，在实机 `fm.exe` 上只读验证抽样俱乐部的结构体字段一致性、财务恒等式/预算比例/董事会信心区间，输出 `verify_result.json`。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_club_finances_ffp_board\out\`）
1. `REPORT.md`：完整逆向报告（含 RTTI 类族、结构体布局表、关键函数 RVA 与反汇编摘要、还原公式、实机验证统计、未解边界）
2. `finance_board_catalog.json`：结构化的类/vtable/函数 RVA/结构体字段/常量表
3. `verify_club_finances_live.py`：可重复运行的实机只读验证脚本
4. `verify_result.json`：实机验证输出结果
5. `DONE.md`：简明完成摘要（列出关键发现与文件清单）

请自主推进，遇到阻塞自行换路径排查，直到全部 5 个交付物落盘且验证脚本运行通过。
