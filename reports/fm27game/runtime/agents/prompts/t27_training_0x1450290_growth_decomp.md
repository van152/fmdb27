# Track T27-03: FM27 球员成长/衰退核心引擎（0x01450290 + PLAYER_PROGRESS_OBSERVATION 池）逐行反汇编还原

你是 FM27 资深逆向工程师。目标：**直接基于前序 `t25_training_growth` 与 `t25_live_singletons_pools` 已锁定的精确 RVA 与实机对象池**，对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）做逐行反汇编，彻底还原 FM27 球员属性成长、年龄曲线、隐藏人格加成（职业/野心/决心）、设施/教练星级乘数、比赛经验权重与高龄衰退/PA 上限截断的**完整原生算法**！

## 已锚定的精确入口（直接开挖！）
- 参考：`<fm27game>\tracks\t25_training_growth\out\REPORT.md` 与 `training_formulas.json`
- **训练成长核心函数 RVA**：`0x01450290`（build 26797085 已证实）
- **训练管理器单件**：`TRAINING_MANAGER` 全局 `0x586BEE8` (`vt=0x4E8C678`)
- **实机成长观测池**：`PLAYER_PROGRESS_OBSERVATION` 池 RVA `0x586FD18`（实机已加载 **80,803 条**真实球员成长观测记录！）
- **球员属性与 CA/PA**：CA=`player+0x264`、PA=`player+0x266`（`t25_ca_rca_engine` 已逐行还原 15×54 权重表与 `0x017590D0` 求解器）

## 核心任务清单
1. **逐行反汇编 `0x01450290` 及其上游调用者与下游子函数**：
   - 还原训练点数/属性成长增量计算公式：每个属性如何受训练课程权重、教练星级、训练设施等级（1–20）、年轻/巅峰/衰退年龄分段、隐藏人格（Professionalism / Ambition / Determination）、比赛出场分钟数以及 `PA - CA` 剩余潜力空间驱动。
   - 提取所有 `.rdata` 浮点常量与年龄分段查表。
2. **解析 `PLAYER_PROGRESS_OBSERVATION` 池（`0x586FD18`, 80,803 条实机记录）**：
   - 实机只读读取该池的 `slot_size` 与 200+ 条记录样本，反汇编读写该结构的函数，确认每条成长记录的时间戳、球员指针/ID、成长分数/变化量字段偏移。
3. **高龄自然衰退（Decline）与身体/精神/技术差异化衰退**：
   - 定位 30+ 岁球员身体属性（Pace/Acceleration/Stamina/Natural Fitness）衰退与门将延长巅峰期的真实函数 RVA 与年龄阈值常量。
4. **实机只读验证脚本**：
   - 编写 `verify_growth_decomp_live.py`（落盘在 `out/` 目录内），在实机 `fm.exe` (PID 2436) 上只读验证 `0x01450290` 关联常量、`TRAINING_MANAGER`、`PLAYER_PROGRESS_OBSERVATION` 池 500 条样本、以及按年龄段（16–20 / 21–24 / 25–29 / 30–34 / 35+）统计实机 3,000+ 球员 `PA - CA` 剩余潜力与年龄曲线，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机验证，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_training_0x1450290_growth_decomp\out\`）
1. `REPORT.md`
2. `growth_decomp_catalog.json`
3. `verify_growth_decomp_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
