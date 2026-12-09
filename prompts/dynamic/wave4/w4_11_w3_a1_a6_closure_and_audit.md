# W4-11｜Wave 3 遗留双轨收口：`W3-A1`（VAR/越位/点球/补时）补全 + `W3-A6`（46天/长周期财政 FFP 与动态声望）成文验收

> **任务编号**：`w4_11_w3_a1_a6_closure_and_audit`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_11_w3_a1_a6_closure_and_audit`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
Wave 3 中 `gpt-6.2-astra:high@CH-A` 在两轨末尾因超长会话偶发输出裸 `tool_call` 文本提前退出：
- `<fm-dynamic>\wave3\w3_a1_var_offside_penalty_stoppage\`（仅写出了部分 `verify_w3_a1.py`，尚未完成深度反汇编闭环与 `REPORT.md`）
- `<fm-dynamic>\wave3\w3_a6_finance_ffp_dynamic_rep_46day\`（代码 `reimpl_finance_rep_v2.py`、`verify_w3_a6.py` 及 2.8MB `verification.json` 已跑通 **128/128 PASS**，仅缺最终 `REPORT.md`！）

请你作为严谨审计与收口官完成两项闭环任务：
1. **彻底补完 `W3-A1`（VAR / 越位 / 点球 / 伤停补时）**：读取已有 `wave3\w3_a1_var_offside_penalty_stoppage\` 中产物，在 `bin\game_plugin.dll` 中完整反汇编 VAR 介入条件与改判概率/容差、越位判定几何线与干扰判定、点球判罚与主罚命中决策、以及上下半场伤停补时累加规则，写出完整 `verify_w4_11_a1.py` 并运行验证。
2. **完成 `W3-A6` 完整技术报告并交叉审计**：读取 `wave3\w3_a6_finance_ffp_dynamic_rep_46day\` 全部代码与 2.8MB 数据结果，重跑核验确认 128/128 PASS，同时若 `captures\wave4_fm27\` 已有更长周期俱乐部快照则追加长周期交叉核对；并将正式成文同步写入 `<fm-dynamic>\wave3\w3_a6_finance_ffp_dynamic_rep_46day\REPORT.md`（不破坏原目录已有数据）以及你本轨独立输出目录。
3. **本轨输出目录交付完整汇总 `REPORT.md`、`verify_w4_11.py` 与 `verification.json`**。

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
