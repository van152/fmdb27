# Track T26-05: FM27 赛事规则、注册/外援限制、排名/升降级、奖项评选与国家队征召原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085，406,938,072 B）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436）**，深入挖出 FM27 赛事规则与国家队系统的真实机器码逻辑：
1. **赛事规则与注册限制（`GAME_RULE_GROUP_MANAGER` `0x586b6b0`/`0x5883120`, `vt=0x4e19468`, 32 vfuncs）**：阵容注册人数、青训（Home-Grown Club/Nation）判定、外援名额、停赛累计（黄牌/红牌）与工资帽检查函数 RVA 与反汇编。
2. **联赛积分/排名/同分比较规则与升降级/欧战资格判定**：反汇编排序/平分规则（胜负关系、净胜球、进球数）与系数计算逻辑。
3. **年度奖项评选引擎（`AWARD_MANAGER` `0x586c5c8`, `vt=0x4f4c7e0`）**：金球奖/年度最佳/月度最佳/最佳阵容评分公式（场均评分、进球/助攻、声望、赛事权重与最低出场次数阈值）。
4. **国家队征召（International Call-up）与国家队排名/系数**：AI 国家队主帅选人逻辑（CA/声望/近期状态/国籍资格/归化年限 `DAYS_AT_CLUB_OR_NATION` 池 `0x588f600`, 246,234 对象）。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（`t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
2. 静态分析优先用 `<fm27game>\scripts\t25_re_toolkit.py`、`<fm27game>\runtime\live_t25\rtti_all.txt`、`<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`、`active_pools_enriched.json`。
3. **必须深入反汇编真实虚函数与字符串 xref，严禁只交“阶段性摘要”就提前退出！** 所有 RVA、公式、常量、字段偏移必须有真实反汇编与实机验证证据。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_competition_rules_awards_intl\out\`）
1. `REPORT.md`
2. `competition_awards_catalog.json`
3. `verify_comp_awards_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主深入推进，直到全部 5 个高质量文件落盘且实机验证脚本通过后再结束。
