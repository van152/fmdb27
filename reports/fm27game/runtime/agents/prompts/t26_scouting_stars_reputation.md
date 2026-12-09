# Track T26-02: FM27 球探系统、星级评定（CA/PA→星级）、属性隐藏与声望动态原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436，32,881 球员 / 19,064 俱乐部 / 20,719 职员已加载）**，完整挖出 FM27 球探系统（Scouting Knowledge / Assignment / Recruitment Focus）、星级评定（Current/Potential Ability Star Rating）、属性隐藏（Attribute Masking）以及球员/俱乐部/联赛声望（Reputation）动态变化的**原始游戏逻辑**。

## 安全红线（绝对遵守）
1. **严禁**附加调试器、**严禁**下断点、**严禁**挂起线程、**严禁**写入 `fm.exe` 内存、**严禁**全进程 GB 级 dump。
2. 所有实机内存读取必须走只读通道：可使用 `<fm27game>\scripts\t25_live_broker.py` 或在 Python 脚本中轻量只读调用 `<work-root>\fmrte\fmrte2.0` 的 `Win32ProcessMemory(pid, read_only=True)`。
3. 静态分析优先使用 `<fm27game>\scripts\t25_re_toolkit.py`（基于 mmap，极速）与 `<fm27game>\runtime\live_t25\rtti_all.txt`。
4. **证据纪律**：禁止编造公式或猜测偏移；所有公式、常量、RVA、字段偏移必须有实际反汇编指令与实机只读数据交叉验证。

## 已有基线资产
- 标定配置：`<work-root>\fmrte\fmrte2.0\profiles\fm27\steam-26797085.toml`
- 基线实机快照：`<fm27game>\runtime\live_t25\snapshot_t0\`
- RTTI 全表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 已完成的相邻研究参考：`<fm27game>\tracks\t26_club_finances_ffp_board\out\DONE.md`

## 核心任务清单
1. **球探 / 星级 / 声望 RTTI、Vtable 与全局单件定位**：
   - 从 `rtti_all.txt` 检索 `SCOUT`、`SCOUTING`、`KNOWLEDGE`、`REPORT`、`STAR`、`RECRUITMENT`、`REPUTATION`、`SHORTLIST`、`AGENT`、`RECOMMENDATION` 相关全部类与 vtable。
   - 扫描全局指针定位 `SCOUTING_MANAGER` / `REPUTATION` 相关单件（及活跃对象池对照 `pools_live.json`）。
2. **星级评定（CA/PA → 0.5–5.0 星 + 潜在白星/黑星误差）原始公式还原**：
   - 追踪星级评定、球探报告评分（Recommendation 0-100 / A+~F 等级）、球队基准 CA（Squad Average / Club Rep）以及球探能力（Judging Player Ability / Potential, JPA/JPP）如何引入估计误差的真实函数 RVA 与反汇编公式。
3. **球探知识度（Scouting Knowledge）与属性隐藏（Attribute Masking）逻辑**：
   - 追踪知识度增长/衰减速率、知识百分比阈值（何时解锁精确属性 vs 区间显示）的函数 RVA 与常量表。
4. **声望（Home / Current / World Reputation）动态更新与实机分布验证**：
   - 在实机 `fm.exe` 中只读采样 1,000+ 球员与 500+ 俱乐部，验证 `home_rep` / `current_rep` / `world_rep`（球员）与俱乐部声望的精确偏移、值域分布（0–10000）以及与 CA/PA/身价/联赛级别的相关性；反汇编至少 1–2 个声望更新/衰减核心函数。
5. **独立实机只读验证脚本**：
   - 编写 `verify_scouting_rep_live.py`，对实机 `fm.exe` 采样验证声望字段分布、球探管理器/池对象状态、星级/声望单调性及反汇编常量一致性，输出 `verify_result.json`。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_scouting_stars_reputation\out\`）
1. `REPORT.md`：完整逆向报告（含 RTTI 类族、单件/池、关键函数 RVA 与反汇编摘要、还原公式、实机统计、未解边界）
2. `scouting_rep_catalog.json`：结构化的类/vtable/函数 RVA/字段偏移/常量表
3. `verify_scouting_rep_live.py`：可重复运行的实机只读验证脚本
4. `verify_result.json`：实机验证输出结果
5. `DONE.md`：简明完成摘要

请自主推进，直到全部 5 个交付物落盘且实机验证脚本运行通过。
