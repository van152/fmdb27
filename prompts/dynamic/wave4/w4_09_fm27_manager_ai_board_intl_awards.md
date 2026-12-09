# W4-09｜FM27 教练 AI、董事会信任与解雇/聘任评分、国家队征召及年度奖项引擎解析

> **任务编号**：`w4_09_fm27_manager_ai_board_intl_awards`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_09_fm27_manager_ai_board_intl_awards`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
拆解 FM27 俱乐部治理、教练生态、国家队征召与奖项评定四大黑箱子系统（基于 `bin\game_plugin.dll` 反汇编 + `captures\wave1\` 3,000 实机职员 / 5,000 俱乐部 + `captures\wave2_dynamic\` 46 天动态快照）：
1. **董事会信心、俱乐部愿景与主帅解雇/聘任算法**：在 `game_plugin.dll` 中定位董事会评分权重（联赛排名 vs 预期、杯赛、财政、转会、更衣室支持度）、下课红线阈值，以及 AI 俱乐部选帅打分公式（教练声望、国籍/语言、战术偏好匹配、违约金/薪资要求、近期执教成绩）。
2. **国家队征召与阵容选择算法**：追踪 AI 国家队主帅大名单选人权重（CA、近期状态/场均评分、联赛声望、位置覆盖、年龄/潜力倾斜、伤病/体能过滤与双重国籍切换触发逻辑）。
3. **年度奖项（金球奖/世界足球先生/金童奖/月最佳）评分引擎**：定位奖项候选过滤条件与投票/积分公式（声望、场均评分、进球/助攻、大赛冠军权重）。
4. **实机 3,000 职员与 5,000 俱乐部校验**：解析实机职员结构体中的声望/战术偏好/能力字段，对还原的选帅/奖项/征召模型做量化自测。
5. **交付 `reimpl_manager_board_awards.py`、`verify_w4_09.py`、`verification.json` 与 `REPORT.md`**。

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
