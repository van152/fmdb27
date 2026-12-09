# W4-05｜FM24 比赛引擎、针对性指示（OI）、定位球、PRNG 与动量系统 vs FM27 深度代际对比

> **任务编号**：`w4_05_fm24_match_engine_oi_momentum_vs_fm27`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_05_fm24_match_engine_oi_momentum_vs_fm27`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
玩家社区一直争论“FM27 换 Unity 后比赛引擎到底重写了多少，还是直接套壳 FM24 C++ ME”。请用**机器码 + 真机热路径 RIP** 给出铁证答案！
输入材料：
- `bin\fm24\fm.exe`（`.sdata` 代码段 `0x1000..0x557F000`）与 `bin\game_plugin.dll`
- `captures\wave4_fm24\fm24_rip_active_vs_idle.json`（FM24 真机推进热路径 RIP）与 `captures\wave2_dynamic\rip_active_vs_idle_diff.json`（FM27 真机热路径 RIP）
- FM27 已有定案：`wave3\w3_a2_oi_ai_counter_tactics`、`wave3\w3_a3_match_duels_gk_setpieces`、`wave3\w3_a5_momentum_prng_referee_qme_truth`

请完成以下核心实证：
1. **OI 针对性指示四大消费点代际比对**：在 FM24 `fm.exe` 中定位贴身盯防（FM27: `10/5/3`）、紧逼（`1/20`）、铲球强度（`-8/-16`）、逼向弱脚（`±0.25×D` 空间偏移）的对应函数与浮点常量，逐项比对数值是否变动。
2. **动量系统 & PRNG 代际比对**：定位 FM24 `MATCH_MOMENTUM_MANAGER`（字符串 `RVA 0x63190F8`）关联函数，核对公式是否同样为 `2A/(A+B) - 1`；核对 PCG 乘数 `0x5851F42D4C957F2D`（FM24 3,631 处 vs FM27 3,630 处）及 QME MT19937/泊松分布逻辑。
3. **赛中热路径 & 定位球/门将/对抗函数代际差异**：对比 FM24 与 FM27 真机热路径 RIP 命中的核心物理/决策/对抗函数，用定量指标（常量改动清单、新增/删除机制、结构相似度）回答“FM27 ME 相对 FM24 到底改了什么、保留了什么”。
4. **交付 `verify_w4_05.py`、`verification.json` 与 `REPORT.md`**。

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
