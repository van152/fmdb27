# W4-13｜FM27 赛事规则引擎、动态联赛声望、洲际欧战积分系数、奖金分配与劳工证/报名校验

> **任务编号**：`w4_13_fm27_competition_rules_reputation_coefficients`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_13_fm27_competition_rules_reputation_coefficients`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
基于 `bin\game_plugin.dll`、`captures\wave1\`（5,000 俱乐部）、`captures\wave2_dynamic\`（46 天俱乐部变化）、`wave3\w3_a6_finance_ffp_dynamic_rep_46day\` 以及 `legacy_mirror\fm24db\reports\t01f_comp_row_offsets.json`，深度拆解 FM27 赛事与声望传播引擎：
1. **动态联赛声望与欧战/洲际积分系数引擎**：定位赛季末联赛声望更新公式（5 年积分滚动窗口、俱乐部声望加权平均、洲际淘汰赛系数加分与升降级传播）。
2. **赛事奖金、电视转播分成与降级伞降金（Parachute Payments）**：追踪排名奖金、转播收入分配逻辑与俱乐部财务更新链。
3. **阵容报名、本国/本队青训（HG/HGN/HGC）、非欧名额与英超劳工证（ESC/GBE）积分规则**：在 `game_plugin.dll` 中提取核心校验常量、积分门槛表与豁免条件。
4. **交付 `reimpl_competition_rules.py`、`verify_w4_13.py`、`verification.json` 与 `REPORT.md`**。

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
