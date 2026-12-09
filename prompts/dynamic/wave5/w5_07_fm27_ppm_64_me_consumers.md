# W5-07｜FM27 64 项球员习惯动作（PPM / Player Traits）在比赛引擎中的真实消费点全表

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_07_fm27_ppm_64_me_consumers`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_07.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
Wave 1 `w1_07` 仅用 `luna` 做了 12,815 名球员的 64×64 共现统计，**尚未进入比赛引擎反汇编定位每一项 PPM 的真实机器码效果**。
请你彻底打穿 FM27 的 64 项 PPM 位掩码（`uint64` / 双 `uint32`）：
1. **确认 PPM 在 `ACTUAL_PLAYER` (`0x3C8`) 中的精确偏移与 0..63 位编号表**：结合 `captures\wave1\players_corpus_all.json`、`wave1\w1_07_ppm_64_consumers\` 及 `game_plugin.dll` 字符串/枚举表，给出 64 项 PPM 的权威位索引与名称对照表。
2. **全量扫描比赛引擎（`0x4700000–0x49B0000`）与非赛中决策区的 PPM 位测试消费点**：定位测试各个 PPM bit（`bt`, `test reg, mask`, `shr/and 1` 或专用 `has_ppm(idx)` 辅助函数）的全部热点，逐项记录：
   - 所在函数 RVA；
   - 触发场景（传球、射门、盘带、跑位、防守、定位球、门将等）；
   - 精确数值修正（概率加减、评分乘数、强制动作分支、冲突互斥规则，如“喜欢吊射” vs “大力抽射”）。
3. **交付**：`ppm_64_consumer_catalog.json`、`verify_w5_07.py`、`verification.json` 与 `REPORT.md`。

## 通用工程规范与硬性交付要求
- **工作目录与核心材料（均在本地高速 SSD）**：
  - FM27 主引擎二进制：`<fm-dynamic>\bin\game_plugin.dll`（406,938,072 B，ImageBase `0x180000000`，SHA-256 `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee`）
  - FM24 主引擎二进制：`<fm-dynamic>\bin\fm24\fm.exe`（491,339,776 B，ImageBase `0x140000000`，`.sdata` 代码段 `VA 0x1000..0x557F000`，SHA-256 `e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48`）
  - 权威真值表（所有已知地址/偏移/证伪项唯一仲裁，动手前请先快速查阅）：`<fm-dynamic>\docs\TRUTH_TABLE.md`
  - FM27 真机快照（均以实盘文件名为准）：
    - Wave 1：`<fm-dynamic>\captures\wave1\`（12,815 实机球员含 9,889 合同、5,000 俱乐部、3,000 职员、19 条 Role Registry、2,000 原生 CA Oracle）
    - Wave 2：`<fm-dynamic>\captures\wave2_dynamic\`（`clean_snap_t0 / t1 / t30` 8天/46天全量快照、8 人内存扰动、1,540 次 14×54 CA 矩阵、赛中热 RIP）
    - Wave 4：`<fm-dynamic>\captures\wave4_fm27\`（`snap_t0 / snap_t_hook10 / snap_t_d243` 跨夏窗 33 天快照 + `valuation_inline_hooks.json`）
  - FM24 真机快照：`<fm-dynamic>\captures\wave4_fm24\`（1,540 次 `0x019CA010` CA 矩阵、234 次 `0x019CF510` 位置惩罚、205 次弱脚扫频、`fm24_pool{0,1,2}_t{0,1}.{bin,json}`、Active vs Idle 热 RIP）
  - 历史成果与镜像：`<fm-dynamic>\wave1\`..`wave4\`、`SUMMARY_WAVE1_TO_3.md`、`SUMMARY_WAVE4_FM27_FM24.md`、`legacy_mirror\`
- **Python 环境陷阱**：必须使用 **`py -3.14`**（已装 `pefile`, `capstone`, `numpy`, `scipy`, `pandas`）；裸 `python` 是 3.13 且缺科学计算包！
- **严禁触碰**：禁止分析或触及任何 DRM/Denuvo/反作弊/加壳保护区段（如 FM24 `.arch` 等），仅分析纯游戏模拟逻辑与业务数据。
- **输出控制**：单次命令输出严禁超过 200 KB（大反汇编/扫描结果请先写入本轨 `out/` 目录再读摘要），避免撑爆上下文。
- **诚实与 Fail-Closed 铁律**：
  - 每条结论必须标注证据分级：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
  - 地址一律写 RVA 并注明 ImageBase；偏移写 `+0xNN`；量化结论必须给样本量与误差分布，严禁编造。
- **强制交付物（全部落盘到你专属的独立输出目录，禁止跨轨修改其他目录）**：
  1. `REPORT.md`：中文深度技术报告（含结论摘要、基线与方法、RVA+反汇编/原始字节证据、可执行公式、量化验证、旧结论纠偏、未闭合项与复现命令）。
  2. 可执行的分析/重实现脚本与自测脚本 `verify_<track_id>.py`（必须用 `py -3.14` 亲自跑通）。
  3. `verification.json`：由 `verify_<track_id>.py` 真实运行落盘，必须包含统一字段：
     `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`。
  4. 收尾前检查 `REPORT.md` 与 `verification.json` 均已落盘非空后再结束。
