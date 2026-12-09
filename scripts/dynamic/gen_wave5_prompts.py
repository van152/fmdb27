#!/usr/bin/env python3
"""Generate Wave 5A task prompts (14 deep & wide tracks across FM27 + FM24)."""
from __future__ import annotations

import pathlib
import os

PROMPTS_DIR = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "prompts" + "/" + "wave5")
PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
OUT_ROOT = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave5")

COMMON_RULES = r"""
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
"""

TRACKS = {
    "w5_01_fm27_var_offside_penalty_stoppage": {
        "title": "W5-01｜FM27 VAR 介入、越位几何判定、点球机制与补时累加引擎深度闭环",
        "body": r"""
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
""",
    },
    "w5_02_fm27_me_tactics_roles_true_bridge": {
        "title": "W5-02｜FM27 战术指令与球员角色职责传入比赛引擎的真实桥接结构全解析",
        "body": r"""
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
""",
    },
    "w5_03_fm27_me_shooting_xg_gk_duels": {
        "title": "W5-03｜FM27 比赛引擎核心对抗：射门/xG、传球决策、盘带拦截与门将扑救公式闭环",
        "body": r"""
## 核心任务目标
在 `W3-A2/A3/A5`（OI、定位球、动量）和 `W4-08`（理想气体定律空气密度、24 Hz 时间步、米制球场常量 `@0x4DDA234`）的基础上，深入 `bin\game_plugin.dll` 比赛引擎核心区（`0x4700000–0x49A0000`），打穿场上最核心的 4 类动作结算：
1. **射门决策、精度/力度与 xG 计算**：
   - 定位射门（含头球/远射/单刀/凌空）评估与执行函数，提取 Finishing、Long Shots、Composure、Technique、Balance、Decisions、弱脚系数、身体朝向、防守压迫距离的精确权重或查找表；
   - 定位引擎内部 **xG（Expected Goals）** 计算公式/表（球门距离、角度、身体部位、门将站位、防守遮挡）。
2. **门将扑救与出击结算**：定位门将反应/扑救判定函数（Reflexes、Handling、One on Ones、Aerial Reach、Command of Area、Positioning、Agility、身高 `+0x22E` 对扑救半径的影响），还原扑出/脱手/没收/目送的分界条件。
3. **传球决策与传球误差模型**：定位短传/直塞/长传/传中目标评分与执行误差函数（Passing、Vision、Technique、Flair、Crossing、Decisions 及视野/拦截线判定）。
4. **1v1 盘带过人与抢断/拦截对抗**：定位 Dribbling / Agility / Acceleration / Pace / Flair vs Tackling / Marking / Positioning / Anticipation / Strength 的对抗结算公式及犯规/吃牌触发分支。
5. **交付**：`reimpl_me_combat.py`、`verify_w5_03.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_04_fm27_competition_euro_coeff_workpermit": {
        "title": "W5-04｜FM27 欧战系数、动态联赛声望、赛事奖金与劳工证/注册规则机器码级闭环",
        "body": r"""
## 核心任务目标
彻底替代 Wave 4 `w4_13`（原 `luna` 仅做证据审计，未深入反汇编 `game_plugin.dll`），直接对 `bin\game_plugin.dll` 进行机器码级逆向，打穿长期生涯模式的 4 大宏观赛事引擎：
1. **洲际/欧战系数（UEFA Nation & Club Coefficients）**：定位系数累加、5 年滚动窗口、胜/平/晋级加分、按参赛队数除法、最低保底/国家系数 20% 规则、名额分配排序函数。
2. **动态联赛与赛事声望（Dynamic Competition Reputation）**：定位赛季末联赛声望更新函数，提取俱乐部洲际战绩、队内平均 CA/声望、转会投入、阻尼/步长限制等精确计算公式。
3. **赛事奖金、电视转播与降级伞金（Prize Money / TV / Parachute）**：定位赛事名次奖金分派、转播费分成、杯赛门票分成及降级缓冲金发放逻辑。
4. **劳工证（Work Permit / GBE / ESC）与阵容注册规则**：定位英国脱欧后 GBE 积分表（国家队出场比例、FIFA 排名、原联赛分档 Band 1–6、欧战出场积分、15 分自动通过 / 10–14 分听证会）与 ESC 名额、本土青训（HG Nation / HG Club）判定逻辑。
5. **交付**：`reimpl_competition_rules.py`、`verify_w5_04.py`、`verification.json` 与 `REPORT.md`（用多赛季模拟回放校验系数演进与 GBE 积分边界）。
""",
    },
    "w5_05_fm27_training_attr_mapping_coach_stars": {
        "title": "W5-05｜FM27 训练 9 类累加器到 54 属性精准映射、个体训练与教练星级公式闭环",
        "body": r"""
## 核心任务目标
在 `W4-10`（已破获训练核心 `0x16DB2A0`、日更调用 `0x2F1F3A3`、疲惫乘数 `f = 1.4 - 0.0016*min(j,500)` 及 9×int8 累加器 `+0x1F4..+0x1FC` 范围 `[-100, 50]`）基础上，向最深处打穿整个训练-成长闭环：
1. **9 类累加器（`+0x1F4..+0x1FC`）与 54 项属性的完整映射矩阵**：反汇编 `0x16DB2A0` 及其上下游消费函数，精确列出 9 个字节分别对应哪 9 个训练类别（含第 2 字节 GK 门控），以及每个类别、每个训练日程单元（Session）、每个个体训练聚焦（Additional Focus / Position Role Training）对 54 项属性分配的精确权重。
2. **累加器触发真实属性 `+1 / -1` 的结算门槛与 CA 预算联动**：还原“训练点数如何转为内部浮点/整数属性增量”、达到 PA 上限或高龄时如何与 CA 分配器联动（结合 `W2-D1` / `W4-07` 实测的 8天/33天/46天快照交叉验证）。
3. **教练训练星级（1–5 星）与工作负载公式**：结合 `captures\wave1\staff_live_3000.json`（3,000 名实机职员），在 `game_plugin.dll` 中定位教练星级计算函数（DDC 系数：Determination、Level of Discipline、Motivating + 各专项属性如 Attacking/Defending/Tactical/Technical/Mental/GK Shot Stopping/GK Handling/Fitness 权重），以及设施等级/教练工作负载对训练效果的乘数。
4. **交付**：`reimpl_training_full.py`、`verify_w5_05.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_06_fm27_injuries_fatigue_stamina_recovery": {
        "title": "W5-06｜FM27 伤病触发概率、伤停时长分布与赛中体能/疲劳/锐度完整动力学",
        "body": r"""
## 核心任务目标
彻底替代 Wave 1 `w1_08`（原 `luna` 仅做队医统计），从 `bin\game_plugin.dll` 机器码级拆解伤病与体能系统，并结合 `captures\wave1\injuries_pool_live.json`、`staff_live_3000.json` 与 `wave2_dynamic` / `wave4_fm27` 多日快照进行交叉验证：
1. **伤病触发判定（训练伤 vs 比赛伤）**：定位伤病骰子函数，精确还原 `Injury Proneness`（受伤倾向隐藏属性）、当前体能（Condition）、比赛负荷（Match Load）、疲惫（Jadedness）、铲球/冲撞强度、训练强度、球场草皮状况、运动科学家（Sports Scientist）对新伤触发概率的精确公式。
2. **伤病类型与伤停天数抽样 & 队医恢复加速**：定位伤病表/伤停天数区间随机分布、复发风险（Recurring Injury）逻辑，以及物理治疗师（Physiotherapy）属性、医疗设施等级、赛前打封闭（Injection）对恢复天数与复发率的影响。
3. **赛中体能消耗与赛后恢复曲线**：定位比赛引擎 24 Hz 步进中的体能（Stamina / Condition）扣除公式（跑动速度、冲刺、逼抢强度、Natural Fitness、Stamina、天气温度），以及赛后日间 Condition 恢复、Match Sharpness（比赛锐度）增减、Jadedness 累积与休假消退公式。
4. **交付**：`reimpl_injury_fitness.py`、`verify_w5_06.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_07_fm27_ppm_64_me_consumers": {
        "title": "W5-07｜FM27 64 项球员习惯动作（PPM / Player Traits）在比赛引擎中的真实消费点全表",
        "body": r"""
## 核心任务目标
Wave 1 `w1_07` 仅用 `luna` 做了 12,815 名球员的 64×64 共现统计，**尚未进入比赛引擎反汇编定位每一项 PPM 的真实机器码效果**。
请你彻底打穿 FM27 的 64 项 PPM 位掩码（`uint64` / 双 `uint32`）：
1. **确认 PPM 在 `ACTUAL_PLAYER` (`0x3C8`) 中的精确偏移与 0..63 位编号表**：结合 `captures\wave1\players_corpus_all.json`、`wave1\w1_07_ppm_64_consumers\` 及 `game_plugin.dll` 字符串/枚举表，给出 64 项 PPM 的权威位索引与名称对照表。
2. **全量扫描比赛引擎（`0x4700000–0x49B0000`）与非赛中决策区的 PPM 位测试消费点**：定位测试各个 PPM bit（`bt`, `test reg, mask`, `shr/and 1` 或专用 `has_ppm(idx)` 辅助函数）的全部热点，逐项记录：
   - 所在函数 RVA；
   - 触发场景（传球、射门、盘带、跑位、防守、定位球、门将等）；
   - 精确数值修正（概率加减、评分乘数、强制动作分支、冲突互斥规则，如“喜欢吊射” vs “大力抽射”）。
3. **交付**：`ppm_64_consumer_catalog.json`、`verify_w5_07.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_08_fm27_teamtalk_promises_morale_cohesion": {
        "title": "W5-08｜FM27 球队谈话、75 项承诺、更衣室士气与战术熟练度/凝聚力引擎闭环",
        "body": r"""
## 核心任务目标
Wave 3 `w3_a4` 将谈话与承诺标记为 `fail-closed`（产物校验通过但引擎公式未闭合）。请你在 `w3_a4` 已有锚点基础上，对 `bin\game_plugin.dll` 做彻底的反汇编闭环：
1. **赛前 / 中场 / 赛后球队谈话（Team Talk）精确增益公式**：拆解语态（手势/语气）、话术类型、当前比分/胜负预期、主帅声望与更衣室支持度、球员隐藏性格（Professionalism / Ambition / Temperament / Pressure / Loyalty / Controversy）共同决定的士气（Morale）与比赛表现（紧张/专注/自满/受鼓舞）状态转移公式。
2. **75 项承诺（Promises）核心状态机**：定位承诺创建、进度追踪（出场时间承诺、位置承诺、加薪承诺、引援/夺冠承诺）、违约判定阈值与违约后的士气/转会申请惩罚。
3. **士气衰减、团队凝聚力（Team Cohesion）与战术熟练度（Tactical Familiarity）**：定位士气向基准线回归的日更新公式、社交圈（Social Groups / 领袖层级）传染效应，以及团队凝聚力/战术熟练度对比赛引擎传切/决策的实际影响入口。
4. **交付**：`reimpl_morale_promises.py`、`verify_w5_08.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_09_fm27_transfer_negotiation_ai_ffp": {
        "title": "W5-09｜FM27 AI 转会报价协商状态机、阵容规划评分与财政/FFP 惩罚规则闭环",
        "body": r"""
## 核心任务目标
在 `W4-02`（夏窗 33 天实机转会/续约事件 + 解约金规则 `0x3E2A920` + 预算规则 `0x3E10DF0`）与 `W3-A6`（46 天俱乐部财政/声望统计）基础上，打穿转会协商与财政监管的底层状态机：
1. **AI 转会协商状态机**：在 `game_plugin.dll` 中定位卖方心理要价（结合身价引擎 `0x166E970`、合同剩余年限、核心地位/挂牌状态、同联赛对手溢价、解约金）、买方出价梯度、分期付款/附加条款（二次转会分成、出场/进球奖金）折现权重，以及谈判破裂（Walk Away）耐心值阈值。
2. **AI 俱乐部阵容规划与引援目标打分**：拆解 AI 如何评估各位置短板（CA/PA/年龄结构/主帅偏好阵型）、短名单筛选与转会预算/工资预算动态划拨公式。
3. **俱乐部财政与 FFP / PSR 监管引擎**：定位月度收支结算（门票、赞助、转播、工资、青训维护、球场贷款）及欧足联 FFP / 联赛 PSR 亏损红线判定、触发转会禁令/欧战禁赛/扣分/托管（Administration）的条件。
4. **交叉验证**：用 `captures\wave4_fm27\`（33 天）与 `captures\wave2_dynamic\`（46 天）的真实俱乐部财务和 37 起转会/160 起续约样本校验。
5. **交付**：`reimpl_transfer_ffp.py`、`verify_w5_09.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_10_fm24_vs_fm27_me_shooting_gk_tactics_diff": {
        "title": "W5-10｜FM24 vs FM27 比赛引擎深水代际对比：空气动力学、24Hz 步长、射门/门将、VAR 与战术桥接",
        "body": r"""
## 核心任务目标
Wave 4 `W4-05` 已证实 OI 逼向弱脚（`±10°→±0.25D`）与贴身盯防（`{10,7,3}→{10,5,3}`）被重写，而动量/紧逼/铲球/定位球/PRNG 原样继承。现在把 FM24 vs FM27 的比赛引擎代际对照推进到深水区！
对比 `bin\fm24\fm.exe`（`.sdata` `0x1000..0x557F000`）与 `bin\game_plugin.dll`：
1. **球体空气动力学与时间步代际比对**：检查 FM24 是否同样采用理想气体定律空气密度（`0.0289644 / 8.31446`, `0.95`, `[-30, +43] °C`）、**24 Hz 时间步**（`1/24`, `-1/48`）以及相同的米制球场常量块（`16.459m`, `2.44×7.32m`）。
2. **射门/xG 与门将扑救代际比对**：定位两代引擎对应的射门精度/扑救核心函数与关键浮点常量，量化常数与分支变化比例。
3. **VAR / 越位 / 点球 / 补时 & 战术指令消费代际比对**：定位 FM24 中对应函数，查明 Unity 换代（FM24 → FM27）在这些子系统中是逐指令搬迁还是做了重构/调参。
4. **交付**：`fm24_vs_fm27_me_deep_diff.py`、`verify_w5_10.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_11_fm24_vs_fm27_valuation_newgen_injuries_diff": {
        "title": "W5-11｜FM24 vs FM27 外围模拟引擎深水代际对比：身价、青训 Newgen、伤病疲惫与董事会/奖项",
        "body": r"""
## 核心任务目标
继 `W4-04`（CA/偏移迁移）和 `W4-06`（合同/星级/训练 11→9 类）之后，把 FM24 `bin\fm24\fm.exe` 与 FM27 `bin\game_plugin.dll` 剩余全部核心模拟系统的代际异同彻底拉平：
1. **市场身价引擎代际比对**：在 FM24 中定位与 FM27 `0x166E970`（公共估价引擎）及 `0x1685FB0`（21 档声望表 `@0x4E8A06C`、位置封顶 `120M/90M/60M/65M/60M`、哨兵 `300M / -1`）对应的函数与常量表，核对身价通胀系数或分档是否变动。
2. **青训 Newgen 生成链代际比对**：定位 FM24 中对应 FM27 `W4-03` 的 Youth Rating（`50+hi(U·50)≤rating`）、Junior Coaching（`10+hi(U·150)<C`）、Youth Recruitment+Coaching、Youth Facilities（`hi(U·15)<F`）公式，核对 PA 生成与性格遗传是否改版。
3. **训练疲惫与伤病代际比对**：定位 FM24 中对应 FM27 `0x16DB2A0` 的疲惫乘数（`j≥251`, `1.4 - 0.0016*min(j,500)`）及伤病触发常数，核对训练类从 11 类精简为 9 类后究竟删/并了哪 2 类！
4. **董事会 7 路分派、国家队意愿不等式与奖项 400 年月初算法代际比对**：在 FM24 中核对 `W4-09` 的关键公式（`0.6/0.4`、`T-O≥H-8*(250-a)`、`u16(2141*j+1305)≤2140`、`0.8/0.9/0.95` 连庄惩罚）是否原封不动继承。
5. **交付**：`fm24_vs_fm27_sim_diff.py`、`verify_w5_11.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_12_fm24_fm27_db_8tables_4cc_master_bridge": {
        "title": "W5-12｜FM24 ↔ FM27 核心 8 表 4CC 数据库 Schema 与内存布局完整桥接",
        "body": r"""
## 核心任务目标
彻底补齐 `W4-12`（`PASS_EVIDENCE_BOUNDED`）的缺口，构建可机器校验的 **FM24 ↔ FM27 核心 8 表 4CC 数据库与内存字段完整桥接总表**。
输入材料：
- `bin\fm24\fm.exe` 与 `bin\game_plugin.dll`（静态反序列化器/4CC 标签解析表）
- `legacy_mirror\fm24db\` 与 `legacy_mirror\fm27db\`
- `captures\wave1\`、`captures\wave4_fm24\` 与 `wave4\w4_12_fm24_fm27_db_live_schema_master_bridge\`、`wave4\w4_04_fm24_live_ca_valuation_struct_vs_fm27\`
请完成：
1. **覆盖核心 8 表**：`Player`（球员）、`Club`（俱乐部）、`Non-Player/Staff`（职员）、`Nation`（国家）、`Competition`（赛事）、`Team`（球队）、`Stadium/City`（球场/城市）、`Contract/History`（合同与履历）。
2. **提取并对齐 4CC/字段 ID、字节类型、结构体内存偏移（FM24 vs FM27）及偏移差值**：重点列出新增字段、删除字段、宽度变化字段与重排字段（如已知 `ACTUAL_PLAYER` 中 CA/PA/身价 `+0x64`、`pos15+attrs54` `-0xB8`、训练类 `11→9`）。
3. **1,000+ 样本交叉验证**：用本地快照与 DB 镜像对桥接表做至少 1,000 条记录的解析一致率校验（零错/注明边界）。
4. **交付**：`fm24_fm27_8tables_bridge.json`、`verify_w5_12.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas": {
        "title": "W5-13｜FM27 + FM24 全局 RTTI/Vtable 管理器图谱与 W2-D2 赛中热路径校验补齐",
        "body": r"""
## 核心任务目标
发挥大批量 `.pdata` / Capstone / RTTI 自动化测绘优势，完成两项硬核基础设施交付：
1. **FM27 + FM24 模拟层 RTTI 与 Vtable 全景图谱**：
   - 批量扫描 `bin\game_plugin.dll` 与 `bin\fm24\fm.exe` 中的 MSVC RTTI（`CompleteObjectLocator` / `TypeDescriptor` / `vtable`），筛选出所有核心模拟管理器与业务实体（`db::*`, `simatch::*`, `ACTUAL_PLAYER`, `CLUB`, `CONTRACT`, `TACTICS_*`, `TRAINING_*`, `TRANSFER_*`, `AWARD_*`, `INJURY_*`, `REGENERATION_*`, `BOARD_*`, `COMPETITION_*` 等）；
   - 建立 FM27 ↔ FM24 同名类的 vtable RVA、虚函数槽数量与关键槽位对照索引（输出 JSON 图谱，供后续全仓及 SDK 秒查）。
2. **彻底清理 W2-D2 遗留缺口与热路径校验**：
   - 复用 `captures\wave2_dynamic\rip_active_vs_idle_diff.json`、`captures\wave4_fm24\fm24_rip_active_vs_idle.json` 及 `wave2\w2_d2_match_engine_hotpaths_rip_bp\` 的脚本；
   - 重新核验全部热 RIP（剔除 W4-08 发现的 `.tls$` CFG `0x9805BA5`、`__fastfail` `0x499C4F5` 与 67× 采集伪影），校验 FM27 22 条与 FM24 503 条热路径 `.pdata` 函数边界与语义分类；
   - **同时对齐 `TRUTH_TABLE.md` G 段待办**：核实 FM27 逼向弱脚 `0x496F840` 与 `0x4970419`/`0x4972891` 的 `.pdata` 函数归属。
3. **注意**：所有大表/图谱写 JSON 落盘，不要向 stdout 倾倒超过 200 KB 文本。
4. **交付**：`rtti_vtable_atlas_fm27_fm24.json`、`verify_w5_13.py`、`verification.json` 与 `REPORT.md`。
""",
    },
    "w5_14_fm27_live_snapshots_deep_anomalies_and_aging": {
        "title": "W5-14｜FM27 + FM24 全量真机快照深度考古：32+ 衰老曲线、合同条款分布、门将发育与原始二进制异常侦探",
        "body": r"""
## 核心任务目标
作为数据侦探主力，请直接深挖本地高速 SSD 上全部 4 波真机原始 `.bin` + `.json` 快照（`captures\wave1\`、`captures\wave2_dynamic\`、`captures\wave4_fm27\`、`captures\wave4_fm24\`，覆盖 13,360+ FM27 球员、9,889 合同、5,000 俱乐部、3,000 职员与 FM24 三大实机对象池），把先前报告里“单点样本/未深挖”的统计律全部挖透：
1. **全年龄段成长与 32+ 岁衰老精细曲线**：合并分析 Wave 2（8天/46天）与 Wave 4（16天/33天）独立双运行，按年龄（15..40 岁逐岁）、位置（GK vs CB/FB/CM/W/ST）、身体/技术/精神三类属性拆解 54 项属性的精确变化率，验证“32+ 岁速度衰退是弹跳 5 倍”在全年龄段的精确形态，以及门将 vs 外场球员的巅峰与衰老延后差。
2. **9,889 份合同 8 字节条款全谱与工资-身价-CA 实证模型**：解码全部 9,889 份合同中的条款 `kind` / `cond` / `amount` 完整频次分布（解约金、出场费、进球奖、降级条款、自动续约等），统计工资/身价比在不同联赛声望与年龄段的分位数，找出异常高薪/异常身价哨兵（`300M` / `-1` / `0`）的精确共同特征。
3. **原始 `.bin` 未知字段猎手（FM27 `0x3C8` + FM24 对象池）**：对 FM27 球员 `0x3C8` 对象跨 `t0 → t_d243`（33 天）与 `t0 → t30`（46 天）做**全 968 字节逐偏移变化热力图**！自动标出所有我们尚未命名但随日期规律变化的神秘偏移（士气？锐度？体能？疲惫？合同天数？伤病天数？），给出强相关推断与字节证据！
4. **FM24 三大实机池（42,708 / 30,994 / 4,259 对象）实体分类与跨 `t0→t1` 差分**：直接读 `fm24_pool{0,1,2}_t{0,1}.bin` 识别每个池对应的精确类/字段变化。
5. **交付**：`analyze_live_archaeology.py`、`verify_w5_14.py`、`verification.json` 与 `REPORT.md`。
""",
    },
}


def main() -> None:
    for slug, info in TRACKS.items():
        out_dir = OUT_ROOT / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        prompt_text = f"""# {info['title']}

> 专属独立输出目录：`{out_dir}`
> 所有脚本、中间文件、`REPORT.md`、`verify_{slug[:5]}.py`、`verification.json` 必须全部写入此目录。

{info['body'].strip()}

{COMMON_RULES.strip()}
"""
        p = PROMPTS_DIR / f"{slug}.md"
        p.write_text(prompt_text, encoding="utf-8")
        print(f"Wrote {p} ({len(prompt_text)} chars)")


if __name__ == "__main__":
    main()
