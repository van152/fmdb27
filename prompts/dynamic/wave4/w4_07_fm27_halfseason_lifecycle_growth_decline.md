# W4-07｜FM27 长周期多节点真机全生命周期物理律（成长、衰老、退役、重训、伤病与训练累加器）

> **任务编号**：`w4_07_fm27_halfseason_lifecycle_growth_decline`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_07_fm27_halfseason_lifecycle_growth_decline`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
你在 Wave 2 (`W2-D1`) 从原始 `.bin` 破获了 `+0x1F4`（9×int8 训练累加器）vs `+0x234`（真身价）以及 46 天身高/重训/扰动因果律。现在给你更长的 **Wave 4 多里程碑真机快照序列**（`captures\wave4_fm27\snap_t0`, `snap_t_hook10`, `snap_t_jan`, `snap_t_feb`, `snap_t_apr`——按实际生成目录全部读取，结合 `captures\wave2_dynamic\` 的 8d/46d 快照）：
1. **分年龄段成长与衰老曲线（15–40 岁）**：按年龄分桶统计 13,360+ 实机球员跨全周期的 CA 净变化、身体属性（速度/爆发/耐力/体质/灵活）vs 技术/精神属性变化率、PA 接近度（`PA - CA`）对成长速率的非线性阻尼曲线。
2. **退役与球员池消亡机制**：找出在后期快照中消失（或状态位切换为退役/非球员）的球员集合，分析退役年龄、声望、伤病、自由身状态与 `singleton_retirement_manager.bin` 的关联规律。
3. **长周期身高发育、位置重训与 `+0x1F4..+0x1FC` 周期律**：验证更长跨度下身高单赛季增幅上限、位置重训收敛上限，以及 `+0x1F4..+0x1FC` 9 个有符号字节在多月尺度下是否发生周期清零/溢出结算到属性成长！
4. **全结构体 `0x3C8` 未知字节发掘**：扫描跨全周期所有发生高频变化的偏移，识别并命名此前未标注的新字段（如体能/锐度/疲惫/士气/出场/进球累计字节等）。
5. **交付 `analyze_lifecycle_wave4.py`、`verify_w4_07.py`、`verification.json` 与 `REPORT.md`**。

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
