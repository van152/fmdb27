# W4-02｜FM27 转会窗 AI 竞价、俱乐部引援决策、租借/解约金与续约引擎全解析

> **任务编号**：`w4_02_fm27_winter_transfer_ai_contracts`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_02_fm27_winter_transfer_ai_contracts`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
结合 `captures\wave4_fm27\` 多里程碑长周期真机快照（跨越真实转会截止日及数月比赛推进，包含 13,360+ 球员与 5,000 俱乐部）以及 `bin\game_plugin.dll` 深度反汇编，彻底拆解 FM27 转会与续约黑箱逻辑：
1. **实机真实转会与续约事件抽取**：对比 `snap_t0` 到后续各里程碑快照中 `club_ptr`、`contract_ptr`、工资、合同到期日、身价 `+0x234`、解约金条款发生变化的全部真实球员，建立实机转会/租借/免签/续约事件表（区分永久转会、租借、解约、续约涨薪幅度）。
2. **AI 引援与报价引擎反汇编**：在 `game_plugin.dll` 中定位转会询价/出价计算、俱乐部接受/拒绝报价阈值（买方预算、卖方要价系数、球员合同剩余年限折价、解约金触发、竞争对手溢价）、AI 阵容短板评估（按位置/年龄/CA-PA 缺口触发目标搜索）。
3. **续约与经纪人谈判衔接**：结合 `wave1\w1_05_contract_agent_closure` 已破解的 200 字节合同布局（vtable `0x4C5DFB8`、5 亿上限 `0x1DCD6500`、8B 条款块），追踪续约触发时机（合同剩余月数）、工资涨幅公式与经纪人耐心值机制。
4. **交付 `reimpl_transfer_ai.py`、`verify_w4_02.py`、`verification.json` 与 `REPORT.md`**，所有结论与实机真实转会/续约样本交叉校验。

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
