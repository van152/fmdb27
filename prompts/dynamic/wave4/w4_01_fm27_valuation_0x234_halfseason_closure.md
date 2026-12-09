# W4-01｜FM27 市场身价 (`player+0x234`) 23 处写入点与长周期真机数学闭环

> **任务编号**：`w4_01_fm27_valuation_0x234_halfseason_closure`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_01_fm27_valuation_0x234_halfseason_closure`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
在 Wave 2 中 `W2-D1` 破获了重大纠偏：`ACTUAL_PLAYER+0x1F4..+0x1FC` 是 `9×int8` 训练类别累加器，**真正的 `int32` 市场身价在 `ACTUAL_PLAYER+0x234`**。
而在 Wave 4 实机 inline detour 挂钩中，跨越 16 天真实推进（`2026-d210 → d226`），`0x1605D50` 和 `0x1407F20` 均录得 **0 次调用**！与此同时，我们在 406MB `game_plugin.dll` 全代码段扫出了**全部 23 条向 `[reg+0x234]` 写 dword 的指令**：
`0xaf4852, 0xcbb682, 0xcbb7ef, 0xd26633, 0xd57963, 0xee6e8d, 0xee70be, 0xee7247, 0xf7eca5, 0x116e74e, 0x1407fbb, 0x15d6ff2, 0x18d988e, 0x19319c7, 0x1dd91d9, 0x214aad2, 0x316f2ed, 0x3739815, 0x378c3a2, 0x38285e9, 0x39ae378, 0x39ae55e, 0x4bf4367`。

请你彻底破案并闭环 FM27 市场身价引擎：
1. **逐一审计这 23 处 `[reg+0x234]` 写入点**：反汇编每个写入点所在完整函数，识别哪些操作的是 `ACTUAL_PLAYER`（核对周围偏移 `+0x264` CA、`+0x266` PA、`+0x25E` rep、`+0x1F4` 等），精准锁定**真正在每日/每周结算中更新 `ACTUAL_PLAYER+0x234` 的核心计算函数**！
2. **厘清 `0x1605D50` 与 `0x1407F20` 的真实归属**：说明为什么 16 天推进中它们 0 命中（是 UI/转会询价按需估值，还是俱乐部/子对象函数？特别是对比 FM24 `0x262597d` 连续 16 槽 `+0x40` 滞后更新）。
3. **跨时间真机动态检验**：读取 `captures\wave4_fm27\` 全部里程碑快照与 `captures\wave2_dynamic\` 8天/46天快照（13,360+ 实机球员），分析 `+0x234` 在转会窗前后、年龄跨岁、CA/声望/合同剩余年限/联赛声望变化时的精确动态规律（含 `300,000,000` 与 `-1` 哨兵触发条件）。
4. **交付 `reimpl_valuation_v3.py` 与 `verify_w4_01.py`**：还原核心估值与滞后更新公式并在 13,360+ 实机球员上量化 R² / MAE / 中位相对误差，输出 `verification.json` 与 `REPORT.md`。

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
