# W4-03｜FM27 青训刷新（Newgen/Regen）、国家青训评分与青训主管性格遗传引擎

> **任务编号**：`w4_03_fm27_newgen_youth_intake_engine`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_03_fm27_newgen_youth_intake_engine`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
彻底拆解 FM27 新生代球员（Newgen / Youth Intake）生成黑箱，结合 `bin\game_plugin.dll` 静态深度反汇编与 `captures\wave4_fm27\` + `captures\wave1\` 实机年轻球员池分布进行闭环验证：
1. **实机池新增与 15–17 岁青训样本剖析**：比对 `captures\wave4_fm27\` 首个与末个快照的球员指针池（检测是否有新增/移除指针），同时统计全库 15–18 岁实机球员的 CA/PA 分布、出生日期分布、属性模板（含固定免费属性/位置权重）、性格隐藏属性与所属俱乐部设施/声望相关性。
2. **Newgen 生成主流程反汇编**：在 `game_plugin.dll` 中定位青训刷新入口与核心函数，精确提取：
   - 国家 `Youth Rating` / `Game Importance` / `FA Financial Power` 与俱乐部 `Youth Recruitment`、`Junior Coaching`、`Youth Facilities` 如何共同决定 PA/CA 概率分布与抽样上限；
   - 青训主管（HOYD）或教练的性格（职业、野心、忠诚、压力、体育精神、气质、情绪、争议）与偏好阵型/位置遗传权重与触发概率；
   - 属性分配算法（如何从目标初始 CA 和位置模板生成 54 项属性、双脚、身高/体重与 PPM）。
3. **交付 `reimpl_newgen_engine.py`、`verify_w4_03.py`、`verification.json` 与 `REPORT.md`**，在实机 15–18 岁样本上跑分布一致性检验（KS/分位数校验）。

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
