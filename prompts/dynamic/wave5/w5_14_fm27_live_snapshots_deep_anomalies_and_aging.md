# W5-14｜FM27 + FM24 全量真机快照深度考古：32+ 衰老曲线、合同条款分布、门将发育与原始二进制异常侦探

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_14_fm27_live_snapshots_deep_anomalies_and_aging`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_14.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
作为数据侦探主力，请直接深挖本地高速 SSD 上全部 4 波真机原始 `.bin` + `.json` 快照（`captures\wave1\`、`captures\wave2_dynamic\`、`captures\wave4_fm27\`、`captures\wave4_fm24\`，覆盖 13,360+ FM27 球员、9,889 合同、5,000 俱乐部、3,000 职员与 FM24 三大实机对象池），把先前报告里“单点样本/未深挖”的统计律全部挖透：
1. **全年龄段成长与 32+ 岁衰老精细曲线**：合并分析 Wave 2（8天/46天）与 Wave 4（16天/33天）独立双运行，按年龄（15..40 岁逐岁）、位置（GK vs CB/FB/CM/W/ST）、身体/技术/精神三类属性拆解 54 项属性的精确变化率，验证“32+ 岁速度衰退是弹跳 5 倍”在全年龄段的精确形态，以及门将 vs 外场球员的巅峰与衰老延后差。
2. **9,889 份合同 8 字节条款全谱与工资-身价-CA 实证模型**：解码全部 9,889 份合同中的条款 `kind` / `cond` / `amount` 完整频次分布（解约金、出场费、进球奖、降级条款、自动续约等），统计工资/身价比在不同联赛声望与年龄段的分位数，找出异常高薪/异常身价哨兵（`300M` / `-1` / `0`）的精确共同特征。
3. **原始 `.bin` 未知字段猎手（FM27 `0x3C8` + FM24 对象池）**：对 FM27 球员 `0x3C8` 对象跨 `t0 → t_d243`（33 天）与 `t0 → t30`（46 天）做**全 968 字节逐偏移变化热力图**！自动标出所有我们尚未命名但随日期规律变化的神秘偏移（士气？锐度？体能？疲惫？合同天数？伤病天数？），给出强相关推断与字节证据！
4. **FM24 三大实机池（42,708 / 30,994 / 4,259 对象）实体分类与跨 `t0→t1` 差分**：直接读 `fm24_pool{0,1,2}_t{0,1}.bin` 识别每个池对应的精确类/字段变化。
5. **交付**：`analyze_live_archaeology.py`、`verify_w5_14.py`、`verification.json` 与 `REPORT.md`。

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
