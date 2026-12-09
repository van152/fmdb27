# W5-09｜FM27 AI 转会报价协商状态机、阵容规划评分与财政/FFP 惩罚规则闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_09_fm27_transfer_negotiation_ai_ffp`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_09.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
在 `W4-02`（夏窗 33 天实机转会/续约事件 + 解约金规则 `0x3E2A920` + 预算规则 `0x3E10DF0`）与 `W3-A6`（46 天俱乐部财政/声望统计）基础上，打穿转会协商与财政监管的底层状态机：
1. **AI 转会协商状态机**：在 `game_plugin.dll` 中定位卖方心理要价（结合身价引擎 `0x166E970`、合同剩余年限、核心地位/挂牌状态、同联赛对手溢价、解约金）、买方出价梯度、分期付款/附加条款（二次转会分成、出场/进球奖金）折现权重，以及谈判破裂（Walk Away）耐心值阈值。
2. **AI 俱乐部阵容规划与引援目标打分**：拆解 AI 如何评估各位置短板（CA/PA/年龄结构/主帅偏好阵型）、短名单筛选与转会预算/工资预算动态划拨公式。
3. **俱乐部财政与 FFP / PSR 监管引擎**：定位月度收支结算（门票、赞助、转播、工资、青训维护、球场贷款）及欧足联 FFP / 联赛 PSR 亏损红线判定、触发转会禁令/欧战禁赛/扣分/托管（Administration）的条件。
4. **交叉验证**：用 `captures\wave4_fm27\`（33 天）与 `captures\wave2_dynamic\`（46 天）的真实俱乐部财务和 37 起转会/160 起续约样本校验。
5. **交付**：`reimpl_transfer_ffp.py`、`verify_w5_09.py`、`verification.json` 与 `REPORT.md`。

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
