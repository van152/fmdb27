# 任务：FM27 原生引擎士气/凝聚力/伤病/退役与青训随机人（Newgen）生成逻辑逆向

## 目标
针对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）及运行中的 `fm.exe`（PID 2436，`base=0x7FF9BBE50000`），深挖 4 大世界模拟系统的原始逻辑：
1. **退役判定引擎（`RETIREMENT_MANAGER`）**：
   - 从实机 `RETIREMENT_MANAGER` 单例（全局 RVA `0x586F870`，实机 ptr `0xafd2f6a880`，vtable `0x5036cf0`）及 `singleton_retirement_manager.bin` 切入，解析其完整虚表与数据结构，还原球员/职员退役决策条件与公式（年龄、位置、伤病、自由身、CA 衰减等），并用实机计划退役列表交叉验证。
2. **伤病触发、严重度与恢复引擎（`PLAYER_INJURY` 池 `0x05882148`）**：
   - 定位伤病生成/每日恢复结算函数，还原伤病倾向（Injury Proneness）、疲劳/负荷、医疗设施与年龄对伤病概率与天数的原生计算逻辑，并用实机 `PLAYER_INJURY` 池中的 2,600+ 活跃伤病验证结构体字段。
3. **青训随机人（Newgen / Youth Intake）生成引擎**：
   - 通过 `NEWGEN` / `YOUTH` / `REGEN` / `INTAKE` 等 RTTI 类与字符串 xref，定位随机人 PA/CA、国籍青训评分（Youth Rating）、俱乐部青训招募/设施/青训主管人格遗传的原生生成公式。
4. **士气（Morale）、更衣室凝聚力与球探隐藏属性机制**：
   - 补全 `t21b_attr_space` 遗留的隐藏属性（`0x27`/`0x28`/`0x42` 等）语义与球探可见性逻辑，及球队整体凝聚力/士气更新规则。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`
- 实机基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\`（含 `singleton_retirement_manager.bin`, `pools_live.json`, `players_sample.json/bin`）
- 已有前序参考：`<fm27game>\tracks\t21b_attr_space\out\REPORT.md`、`<work-root>\fmrte\fmrte2.0\research\advanced_systems\advanced_systems_report.md`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁 GB 级全内存 Dump。
- 只读读取请通过 `t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_morale_injury_newgen\out\`
必须产出：
1. `REPORT.md`：完整技术报告（含四大系统的函数 RVA、伪代码公式、结构体字段与实机验证统计）。
2. `world_sim_formulas.json`：结构化函数 RVA、常量与结构体偏移汇总。
3. `verify_world_sim.py` + `verify_result.json`：实机只读验证脚本与结果。
4. `DONE.md`：简明交付摘要。
