# W5-02｜FM27 战术指令与球员角色职责传入比赛引擎的真实桥接结构全解析

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_02_fm27_me_tactics_roles_true_bridge`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_02.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
Wave 4 `W4-08` 做出重大证伪：旧 T28 的 19 条 `0x58` 记录只是 11 个纯指针（零标量），且比赛引擎 `0x4700000–0x4980000` **从不直接读 `TACTICS_MANAGER` 单例**（50 条严格 xref 全部在 ME 区外）。
请你彻底揭开 FM27 **战术板（Tactics UI/Manager）→ 比赛引擎（simatch / ME）** 之间的真实运行时数据桥接：
1. **追踪 `TACTICS_MANAGER` 到比赛上下文的数据搬运链**：顺着 `TACTICS_MANAGER` 及其子对象（参考 `captures\wave1\role_registry_live.json` 与 `role_registry_raw.bin` 及 W4-08 发现的指针结构），逆向追踪开赛前/换人/调战术时，引擎如何把球队指令（TI）和球员指令（PI）序列化或拷贝到 ME 内部的球队/球员运行时结构体中。
2. **定位核心球队战术指令在 ME 内的真实消费点与数值**：
   - 心态（Mentality：Very Defensive → Very Attacking）如何映射为风险系数/站位前移/传球直接度；
   - 比赛节奏（Tempo）、传球直接度（Passing Directness）、进攻宽度（Width）；
   - 逼抢强度（Trigger Press）、防线高度（Defensive Line）与压迫线（Line of Engagement）、反抢/重整阵型（Counter-Press / Regroup）。
3. **球员角色（Role）与职责（Duty：Defend / Support / Attack）的真实编码**：拆解角色定义对象（被 `0x58` 记录指向的 10 个子对象）到底存了哪些默认 PI 掩码/站位偏移，以及 ME 如何读取球员当前 Role/Duty 决定无球跑动与有球倾向。
4. **顺手统一 W3-A2 与 W4-05 的地址口径**：核对逼向弱脚 `0x496F840` 与 `0x4970419`/`0x4972891` 的精确调用/函数归属关系。
5. **交付**：`reimpl_tactics_me_bridge.py`、`verify_w5_02.py`、`verification.json` 与 `REPORT.md`。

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
