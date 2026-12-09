# W4-04｜FM24 真机动态 CA/RCA、位置惩罚、弱脚、结构体布局与身价引擎 vs FM27 逐项精确对比

> **任务编号**：`w4_04_fm24_live_ca_valuation_struct_vs_fm27`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_04_fm24_live_ca_valuation_struct_vs_fm27`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
这是 FM24 vs FM27 底层换代（旧自研引擎 `fm.exe` vs Unity 时代 `game_plugin.dll`）的核心动态实证轨道！
我们已经通过 Win32 x64 跳板机在台式机 FM24 真机上跑出了与 FM27 1:1 镜像的原生真值数据集（`captures\wave4_fm24\`）：
- `fm24_native_14x54_ca_matrix.json`（1,540 次直调 FM24 `0x019CA010`）
- `fm24_native_pos_penalty_234.json`（234 次直调 FM24 `0x019CF510`）
- `fm24_native_weakfoot_205.json`（205 次直调 FM24 弱脚与多位置扫频）
- `fm24_live_vectors.json` 及 `fm24_pool*_t0/t1.{bin,json}`（实机发现对象池与前后变化）

请你完成逐整数/逐字节的 FM24 vs FM27 深度对比：
1. **1,540 组 14×54 CA 属性权重矩阵 1:1 精确差值**：把 FM24 `fm24_native_14x54_ca_matrix.json` 与 FM27 `captures\wave2_dynamic\native_14x54_ca_matrix.json` 及 `wave2\w2_d4_native_14x54_ca_matrix_closure\fm27_exact_ca_engine.py` 逐点比对——**精确证明 SI 在 FM24→FM27 中到底改了哪怕 1 个属性权重没有**！如存在任何差异，反汇编 FM24 `0x019CA010` 找出精确权重表差异。
2. **位置惩罚 `0x019CF510` vs `0x0175C030` 与弱脚规则 1:1 比对**：核验 234 组位置惩罚（含后卫+前锋 `cmovae` 分支）与 205 组弱脚/多位置扫频，确认两代是否 100% 相同或存在微调。
3. **结构体偏移与身价滞后逻辑代际迁移**：反汇编对比 FM24 `0x262597d..0x2625cf2`（16 连续槽 `+0x1A8..+0x1E4 → +0x1E8..+0x224`，步长 `+0x40`，阈值 `250001`）vs FM27 `0x1407F20`（`+0x1EC..+0x1F4 → +0x22C..+0x234`，同样 `+0x40` 差值），并结合 `fm24_pool*_t0/t1.bin` 识别 FM24 真机球员/俱乐部核心字段偏移（CA/PA/pos15/attrs/valuation/rep）建立精确的 FM24↔FM27 内存偏移对照表！
4. **交付 `fm24_vs_fm27_ca_struct_diff.py`、`verify_w4_04.py`、`verification.json` 与 `REPORT.md`**。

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
