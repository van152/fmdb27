# W4-06｜FM24 合同条款、工资上限、星级球探 JPA/JPP 与训练成长系统 vs FM27 代际对比

> **任务编号**：`w4_06_fm24_transfer_contract_scouting_training_vs_fm27`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_06_fm24_transfer_contract_scouting_training_vs_fm27`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
对比 FM24（`bin\fm24\fm.exe` + `captures\wave4_fm24\`）与 FM27（`bin\game_plugin.dll` + `wave1\w1_05_contract_agent_closure` + `wave1\w1_06_star_rating_scouting_closure` + `wave2\w2_d1_multiday_diff_growth_retraining`），把外围模拟系统的代际演进彻底摸清：
1. **合同对象与工资上限比对**：在 FM24 `fm.exe` 中定位 `0x1DCD6500`（5 亿上限，已初扫命中 `0x892a48 / 0x250cbab` 等）周边函数，比对合同 8 字节条款布局、工资上限、经纪人费用/解约金与 FM27 是否一致。
2. **星级评定（11–20 档码）与球探误差链比对**：定位 FM24 星级计算阈值（FM27: `40/55/70/85/95/103`）、PA 年龄折算（`24–25 岁 0.75`、`26–27 岁 0.50`、`>27 岁 = CA`）、知识度门槛（`21/71/100`）、JPP 青年权重上限（`7/10/12/14/17`），逐项核对 FM24 是否原样一致或存在数值调整。
3. **训练/发育/身高/多面性重训机制比对**：在 FM24 中查找青少年身高成长年龄上限（FM27 实锤 `≤18` 岁）、CA>PA 钳制、弱脚重平衡与训练类别累加器（9 类）是否与 FM27 同源。
4. **交付 `verify_w4_06.py`、`verification.json` 与 `REPORT.md`**。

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
