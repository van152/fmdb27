# W5-10｜FM24 vs FM27 比赛引擎深水代际对比：空气动力学、24Hz 步长、射门/门将、VAR 与战术桥接

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_10_fm24_vs_fm27_me_shooting_gk_tactics_diff`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_10.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
Wave 4 `W4-05` 已证实 OI 逼向弱脚（`±10°→±0.25D`）与贴身盯防（`{10,7,3}→{10,5,3}`）被重写，而动量/紧逼/铲球/定位球/PRNG 原样继承。现在把 FM24 vs FM27 的比赛引擎代际对照推进到深水区！
对比 `bin\fm24\fm.exe`（`.sdata` `0x1000..0x557F000`）与 `bin\game_plugin.dll`：
1. **球体空气动力学与时间步代际比对**：检查 FM24 是否同样采用理想气体定律空气密度（`0.0289644 / 8.31446`, `0.95`, `[-30, +43] °C`）、**24 Hz 时间步**（`1/24`, `-1/48`）以及相同的米制球场常量块（`16.459m`, `2.44×7.32m`）。
2. **射门/xG 与门将扑救代际比对**：定位两代引擎对应的射门精度/扑救核心函数与关键浮点常量，量化常数与分支变化比例。
3. **VAR / 越位 / 点球 / 补时 & 战术指令消费代际比对**：定位 FM24 中对应函数，查明 Unity 换代（FM24 → FM27）在这些子系统中是逐指令搬迁还是做了重构/调参。
4. **交付**：`fm24_vs_fm27_me_deep_diff.py`、`verify_w5_10.py`、`verification.json` 与 `REPORT.md`。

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
