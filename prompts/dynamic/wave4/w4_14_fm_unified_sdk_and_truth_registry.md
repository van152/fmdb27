# W4-14｜FM27 + FM24 统一真值 Python SDK (`fm_truth_sdk`) 与全量证伪/确认总账集成验收

> **任务编号**：`w4_14_fm_unified_sdk_and_truth_registry`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_14_fm_unified_sdk_and_truth_registry`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
把 Wave 1–3 以及已同步的真机动态成果全部工程化、去重化、标准化，交付一套**开箱即用、零外部依赖（仅标准库/numpy）、100% 回归测试通过的 `fm_truth_sdk` Python 工具包与全量真值总账**：
1. **整合全部已实锤 L3/L4 模块**到 `fm_truth_sdk/` 包内（读取并复用已验证代码，严禁私自篡改已通过公式）：
   - `ca_engine.py`：FM27 3,979/3,979 MAE=0 精确 CA/RCA 引擎（复用 `wave2\w2_d4_native_14x54_ca_matrix_closure\fm27_exact_ca_engine.py`），并支持与 FM24 实机矩阵（若 `captures\wave4_fm24\fm24_native_14x54_ca_matrix.json` 存在）一键回归比对！
   - `contract_parser.py`：9,889 份 200B `FULL_CONTRACT` 二进制解码器（含 8B 条款块与 5 亿上限）。
   - `scouting_stars.py`：星级评定 11–20 档码、PA 年龄衰减、知识度门槛与 JPA/JPP 误差模型。
   - `match_oi_momentum.py`：四类 OI 常量、动量 `2A/(A+B)-1`、PCG64 PRNG 与 QME 辅助函数。
   - `player_struct.py`：FM27 `0x3C8` 字节实机球员二进制解析器（正确区分 `+0x1F4..+0x1FC` 9×int8 训练累加器与 `+0x234` 真市场身价）。
   - `finance_medical.py`：队医效率 ROI 与俱乐部声望/财政解析辅助（`club+0x18 → team+0xA8`）。
2. **全量真值与证伪总账（`truth_registry.json`）**：机器可读列出所有已实锤规则（L4/L3）与所有已推翻的旧 T01–T37 误判（含 `+0x1F4` 身价案、`cmovae` bug、`0x34B0E0` 假动量、`0x1DCD6500` 5亿上限、T29 条款布局、`club+0xA8` 假路径、PCG 零命中误判等）。
3. **全自动回归测试套件 `verify_w4_14.py`**：直接针对本地真机快照（Wave 1 / Wave 2 / Wave 4 可用快照）执行端到端回归测试，输出 `verification.json`（要求 `all_pass: true`）与详尽使用手册 `REPORT.md`。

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
