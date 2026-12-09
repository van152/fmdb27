# W5-11｜FM24 vs FM27 外围模拟引擎深水代际对比：身价、青训 Newgen、伤病疲惫与董事会/奖项

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_11_fm24_vs_fm27_valuation_newgen_injuries_diff`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_11.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
继 `W4-04`（CA/偏移迁移）和 `W4-06`（合同/星级/训练 11→9 类）之后，把 FM24 `bin\fm24\fm.exe` 与 FM27 `bin\game_plugin.dll` 剩余全部核心模拟系统的代际异同彻底拉平：
1. **市场身价引擎代际比对**：在 FM24 中定位与 FM27 `0x166E970`（公共估价引擎）及 `0x1685FB0`（21 档声望表 `@0x4E8A06C`、位置封顶 `120M/90M/60M/65M/60M`、哨兵 `300M / -1`）对应的函数与常量表，核对身价通胀系数或分档是否变动。
2. **青训 Newgen 生成链代际比对**：定位 FM24 中对应 FM27 `W4-03` 的 Youth Rating（`50+hi(U·50)≤rating`）、Junior Coaching（`10+hi(U·150)<C`）、Youth Recruitment+Coaching、Youth Facilities（`hi(U·15)<F`）公式，核对 PA 生成与性格遗传是否改版。
3. **训练疲惫与伤病代际比对**：定位 FM24 中对应 FM27 `0x16DB2A0` 的疲惫乘数（`j≥251`, `1.4 - 0.0016*min(j,500)`）及伤病触发常数，核对训练类从 11 类精简为 9 类后究竟删/并了哪 2 类！
4. **董事会 7 路分派、国家队意愿不等式与奖项 400 年月初算法代际比对**：在 FM24 中核对 `W4-09` 的关键公式（`0.6/0.4`、`T-O≥H-8*(250-a)`、`u16(2141*j+1305)≤2140`、`0.8/0.9/0.95` 连庄惩罚）是否原封不动继承。
5. **交付**：`fm24_vs_fm27_sim_diff.py`、`verify_w5_11.py`、`verification.json` 与 `REPORT.md`。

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
