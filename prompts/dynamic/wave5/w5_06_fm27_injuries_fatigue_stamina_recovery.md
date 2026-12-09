# W5-06｜FM27 伤病触发概率、伤停时长分布与赛中体能/疲劳/锐度完整动力学

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_06_fm27_injuries_fatigue_stamina_recovery`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_06.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
彻底替代 Wave 1 `w1_08`（原 `luna` 仅做队医统计），从 `bin\game_plugin.dll` 机器码级拆解伤病与体能系统，并结合 `captures\wave1\injuries_pool_live.json`、`staff_live_3000.json` 与 `wave2_dynamic` / `wave4_fm27` 多日快照进行交叉验证：
1. **伤病触发判定（训练伤 vs 比赛伤）**：定位伤病骰子函数，精确还原 `Injury Proneness`（受伤倾向隐藏属性）、当前体能（Condition）、比赛负荷（Match Load）、疲惫（Jadedness）、铲球/冲撞强度、训练强度、球场草皮状况、运动科学家（Sports Scientist）对新伤触发概率的精确公式。
2. **伤病类型与伤停天数抽样 & 队医恢复加速**：定位伤病表/伤停天数区间随机分布、复发风险（Recurring Injury）逻辑，以及物理治疗师（Physiotherapy）属性、医疗设施等级、赛前打封闭（Injection）对恢复天数与复发率的影响。
3. **赛中体能消耗与赛后恢复曲线**：定位比赛引擎 24 Hz 步进中的体能（Stamina / Condition）扣除公式（跑动速度、冲刺、逼抢强度、Natural Fitness、Stamina、天气温度），以及赛后日间 Condition 恢复、Match Sharpness（比赛锐度）增减、Jadedness 累积与休假消退公式。
4. **交付**：`reimpl_injury_fitness.py`、`verify_w5_06.py`、`verification.json` 与 `REPORT.md`。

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
