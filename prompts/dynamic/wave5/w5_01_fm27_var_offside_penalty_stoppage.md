# W5-01｜FM27 VAR 介入、越位几何判定、点球机制与补时累加引擎深度闭环

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_01_fm27_var_offside_penalty_stoppage`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_01.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
彻底补齐 Wave 3 遗留的重大空白（原 `wave3/w3_a1_var_offside_penalty_stoppage` 仅留 85 行脚本，无报告无验证），在 `bin\game_plugin.dll`（重点比赛引擎区 `0x4700000–0x49B0000` 及相关裁判/事件模块）中逐指令打穿 4 大比赛规则子系统：
1. **VAR 介入与复核引擎**：定位 VAR 事件触发条件（进球、点球、直接红牌、认错人）、复核耗时、推翻/维持原判的概率或几何重判逻辑、是否受裁判属性/赛事规则开关控制。
2. **越位几何与相位重置**：定位越位判定函数，提取：
   - 越位线计算（倒数第二名防守球员 vs 球位置 vs 半场中线 `x=0` 或米制球场常量 `@0x4DDA234`）；
   - 毫米/厘米级容差（thick line / VAR 容差）与传球瞬间时间戳抓取；
   - 干扰比赛/二次折射（deliberate play vs deflection）相位重置逻辑。
3. **点球判罚与点球主罚/扑救结算**：定位禁区坐标判定（结合 W4-08 发现的 `18yd = 16.459m` 常量）、点球判罚阈值、主罚者选择评分公式（是否复用定位球评分）、点球射门方向/角度/力度与门将扑救判定公式（Penalty Taking / Composure / Finishing / Reflexes / Anticipation 等权重及点球大战压力乘数）。
4. **伤停补时（Stoppage / Added Time）计算**：定位上下半场及加时赛补时累加器，拆解进球、换人、VAR、受伤治疗、拖延时间各增加多少秒/分钟，以及“进攻未结束不吹哨”的吹停条件。
5. **交付**：`reimpl_match_rules.py`、`verify_w5_01.py`、`verification.json` 与 `REPORT.md`。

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
