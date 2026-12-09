# W4-10｜FM27 训练课表权重、9 字节训练累加器 (`+0x1F4..+0x1FC`)、体能/锐度/疲惫与伤病概率全解析

> **任务编号**：`w4_10_fm27_training_condition_sharpness_jadedness`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_10_fm27_training_condition_sharpness_jadedness`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
结合 `bin\game_plugin.dll`、`captures\wave1\`、`captures\wave2_dynamic\`（8d/46d 快照）、`captures\wave4_fm27\`（含 `singleton_training_manager.bin` 及多里程碑快照）与 `wave1\w1_08_medical_roi_closure`、`wave2\w2_d1_multiday_diff_growth_retraining`，彻底闭环 FM27 训练与体能伤病引擎：
1. **完整解码 `player+0x1F4..+0x1FC`（9×int8 训练类别累加器）**：在 `game_plugin.dll` 中定位读写 `+0x1F4..+0x1FC` 的全部函数，还原 9 个字节分别对应的训练大类（确认 byte 1 = GK 为何外场恒为 0），以及上下限钳位 `[-100, 50]` 如何结算为属性涨跌与 CA 分配！
2. **教练星级与训练效率公式**：还原进攻/防守/控球/门将/体能教练星级计算（DDM：纪律+决心+激励 与 专项属性权重、负载惩罚、设施与训练强度乘数）。
3. **Condition（体能）/ Match Sharpness（比赛锐度）/ Fatigue / Jadedness（疲惫）与伤病概率链**：定位球员结构体中对应字节偏移，还原每日恢复公式、比赛消耗曲线、自然体质（Natural Fitness）与伤病倾向（Injury Proneness）系数，并衔接队医治疗 ROI（`W1-08`）。
4. **交付 `reimpl_training_medical_engine.py`、`verify_w4_10.py`、`verification.json` 与 `REPORT.md`**（在 13,316+ 实机球员上逐字节校验 `+0x1F4..+0x1FC` 行为）。

## 通用工程规范与硬性交付要求
- **工作目录与核心材料（均在本地高速 SSD）**：
  - FM27 主引擎二进制：`<fm-dynamic>\bin\game_plugin.dll`（406,938,072 B，ImageBase `0x180000000`）
  - FM24 主引擎二进制：`<fm-dynamic>\bin\fm24\fm.exe`（491,339,776 B，ImageBase `0x140000000`，`.sdata` 为代码段 `VA 0x1000..0x557F000`，`.idata` 为只读数据段）
  - FM27 真机快照：
    - Wave 1：`<fm-dynamic>\captures\wave1\`（12,815 实机球员含 9,889 合同块、5,000 俱乐部、3,000 职员、19 条 Role Registry、2,000 原生 CA Oracle）
    - Wave 2：`<fm-dynamic>\captures\wave2_dynamic\`（13,316 球员 8天/46天全量快照、8 人内存扰动因果、1,540 次 14×54 CA 矩阵、22 条赛中热 RIP）
    - Wave 4：`<fm-dynamic>\captures\wave4_fm27\`（多里程碑长周期快照 `snap_t0 / snap_t_hook10 / snap_t_jan / snap_t_feb / snap_t_apr` + 实机 inline detour hook `valuation_inline_hooks.json`）
  - FM24 真机动态快照：`<fm-dynamic>\captures\wave4_fm24\`（1,540 次原生 `0x019CA010` 14×54 CA 矩阵、234 次 `0x019CF510` 位置惩罚、205 次弱脚/多位置扫频、实机发现对象池 `t0/t1` 二进制快照、FM24 实机 Active vs Idle 热 RIP）
  - 历史成果：`<fm-dynamic>\wave1\`、`wave2\`、`wave3\`、`SUMMARY_WAVE1_TO_3.md`、`legacy_mirror\fm27game\`、`legacy_mirror\fm27db\`、`legacy_mirror\fm24db\`
  - 本地 Python：`python`（已装 `pefile`, `capstone`, `numpy`, `scipy`, `pandas`）
- **严禁触碰**：禁止分析或触及任何 DRM/Denuvo/反作弊/加壳保护区段（如 FM24 `.arch` 等保护区段），仅分析纯游戏模拟逻辑代码与实机业务数据。
- **诚实与 Fail-Closed 铁律**：
  - 每一条结论必须明确标注证据分级：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
  - 严禁编造偏移、公式或测试结果；推翻旧结论必须给出原始字节/反汇编指令/实测分布证据。
- **强制交付物（全部落盘到你专属的独立输出目录）**：
  1. `REPORT.md`：中文深度技术报告（结构清晰、带精确 RVA/汇编证据、公式、量化统计表、旧结论纠偏表）。
  2. 可执行的复现/重实现脚本与自测验证脚本 `verify_*.py`（必须亲自运行通过）。
  3. `verification.json`：由 `verify_*.py` 真实跑出落盘的结构化机器校验结果（含 `all_pass`、样本数、误差/通过率、关键发现摘要）。
  4. 任务收尾前必须检查 `REPORT.md` 和 `verification.json` 均已实际落盘非空后再结束。
