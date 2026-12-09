#!/usr/bin/env python3
"""Generate all 14 Wave 4 task prompts (FM27 full closure + FM24 live dynamic & FM24 vs FM27 diff + Unified SDK)."""
from __future__ import annotations

import pathlib
import os

PROMPTS_DIR = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "prompts" + "/" + "wave4")
PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
OUT_ROOT = pathlib.Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "wave4")

COMMON_RULES = r"""
## 通用工程规范与硬性交付要求
- **工作目录与核心材料（均在本地高速 SSD）**：
  - FM27 主引擎二进制：`<fm-dynamic>/bin/game_plugin.dll`（406,938,072 B，ImageBase `0x180000000`）
  - FM24 主引擎二进制：`<fm-dynamic>/bin/fm24/fm.exe`（491,339,776 B，ImageBase `0x140000000`，`.sdata` 为代码段 `VA 0x1000..0x557F000`，`.idata` 为只读数据段）
  - FM27 真机快照：
    - Wave 1：`<fm-dynamic>/captures/wave1\`（12,815 实机球员含 9,889 合同块、5,000 俱乐部、3,000 职员、19 条 Role Registry、2,000 原生 CA Oracle）
    - Wave 2：`<fm-dynamic>/captures/wave2_dynamic\`（13,316 球员 8天/46天全量快照、8 人内存扰动因果、1,540 次 14×54 CA 矩阵、22 条赛中热 RIP）
    - Wave 4：`<fm-dynamic>/captures/wave4_fm27\`（多里程碑长周期快照 `snap_t0 / snap_t_hook10 / snap_t_jan / snap_t_feb / snap_t_apr` + 实机 inline detour hook `valuation_inline_hooks.json`）
  - FM24 真机动态快照：`<fm-dynamic>/captures/wave4_fm24\`（1,540 次原生 `0x019CA010` 14×54 CA 矩阵、234 次 `0x019CF510` 位置惩罚、205 次弱脚/多位置扫频、实机发现对象池 `t0/t1` 二进制快照、FM24 实机 Active vs Idle 热 RIP）
  - 历史成果：`<fm-dynamic>/wave1\`、`wave2\`、`wave3\`、`SUMMARY_WAVE1_TO_3.md`、`legacy_mirror\fm27game\`、`legacy_mirror\fm27db\`、`legacy_mirror\fm24db\`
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
"""

TRACKS = {
    "w4_01_fm27_valuation_0x234_halfseason_closure": {
        "title": "W4-01｜FM27 市场身价 (`player+0x234`) 23 处写入点与长周期真机数学闭环",
        "body": r"""
## 核心任务目标
在 Wave 2 中 `W2-D1` 破获了重大纠偏：`ACTUAL_PLAYER+0x1F4..+0x1FC` 是 `9×int8` 训练类别累加器，**真正的 `int32` 市场身价在 `ACTUAL_PLAYER+0x234`**。
而在 Wave 4 实机 inline detour 挂钩中，跨越 16 天真实推进（`2026-d210 → d226`），`0x1605D50` 和 `0x1407F20` 均录得 **0 次调用**！与此同时，我们在 406MB `game_plugin.dll` 全代码段扫出了**全部 23 条向 `[reg+0x234]` 写 dword 的指令**：
`0xaf4852, 0xcbb682, 0xcbb7ef, 0xd26633, 0xd57963, 0xee6e8d, 0xee70be, 0xee7247, 0xf7eca5, 0x116e74e, 0x1407fbb, 0x15d6ff2, 0x18d988e, 0x19319c7, 0x1dd91d9, 0x214aad2, 0x316f2ed, 0x3739815, 0x378c3a2, 0x38285e9, 0x39ae378, 0x39ae55e, 0x4bf4367`。

请你彻底破案并闭环 FM27 市场身价引擎：
1. **逐一审计这 23 处 `[reg+0x234]` 写入点**：反汇编每个写入点所在完整函数，识别哪些操作的是 `ACTUAL_PLAYER`（核对周围偏移 `+0x264` CA、`+0x266` PA、`+0x25E` rep、`+0x1F4` 等），精准锁定**真正在每日/每周结算中更新 `ACTUAL_PLAYER+0x234` 的核心计算函数**！
2. **厘清 `0x1605D50` 与 `0x1407F20` 的真实归属**：说明为什么 16 天推进中它们 0 命中（是 UI/转会询价按需估值，还是俱乐部/子对象函数？特别是对比 FM24 `0x262597d` 连续 16 槽 `+0x40` 滞后更新）。
3. **跨时间真机动态检验**：读取 `captures\wave4_fm27\` 全部里程碑快照与 `captures\wave2_dynamic\` 8天/46天快照（13,360+ 实机球员），分析 `+0x234` 在转会窗前后、年龄跨岁、CA/声望/合同剩余年限/联赛声望变化时的精确动态规律（含 `300,000,000` 与 `-1` 哨兵触发条件）。
4. **交付 `reimpl_valuation_v3.py` 与 `verify_w4_01.py`**：还原核心估值与滞后更新公式并在 13,360+ 实机球员上量化 R² / MAE / 中位相对误差，输出 `verification.json` 与 `REPORT.md`。
""",
    },
    "w4_02_fm27_winter_transfer_ai_contracts": {
        "title": "W4-02｜FM27 转会窗 AI 竞价、俱乐部引援决策、租借/解约金与续约引擎全解析",
        "body": r"""
## 核心任务目标
结合 `captures\wave4_fm27\` 多里程碑长周期真机快照（跨越真实转会截止日及数月比赛推进，包含 13,360+ 球员与 5,000 俱乐部）以及 `bin\game_plugin.dll` 深度反汇编，彻底拆解 FM27 转会与续约黑箱逻辑：
1. **实机真实转会与续约事件抽取**：对比 `snap_t0` 到后续各里程碑快照中 `club_ptr`、`contract_ptr`、工资、合同到期日、身价 `+0x234`、解约金条款发生变化的全部真实球员，建立实机转会/租借/免签/续约事件表（区分永久转会、租借、解约、续约涨薪幅度）。
2. **AI 引援与报价引擎反汇编**：在 `game_plugin.dll` 中定位转会询价/出价计算、俱乐部接受/拒绝报价阈值（买方预算、卖方要价系数、球员合同剩余年限折价、解约金触发、竞争对手溢价）、AI 阵容短板评估（按位置/年龄/CA-PA 缺口触发目标搜索）。
3. **续约与经纪人谈判衔接**：结合 `wave1\w1_05_contract_agent_closure` 已破解的 200 字节合同布局（vtable `0x4C5DFB8`、5 亿上限 `0x1DCD6500`、8B 条款块），追踪续约触发时机（合同剩余月数）、工资涨幅公式与经纪人耐心值机制。
4. **交付 `reimpl_transfer_ai.py`、`verify_w4_02.py`、`verification.json` 与 `REPORT.md`**，所有结论与实机真实转会/续约样本交叉校验。
""",
    },
    "w4_03_fm27_newgen_youth_intake_engine": {
        "title": "W4-03｜FM27 青训刷新（Newgen/Regen）、国家青训评分与青训主管性格遗传引擎",
        "body": r"""
## 核心任务目标
彻底拆解 FM27 新生代球员（Newgen / Youth Intake）生成黑箱，结合 `bin\game_plugin.dll` 静态深度反汇编与 `captures\wave4_fm27\` + `captures\wave1\` 实机年轻球员池分布进行闭环验证：
1. **实机池新增与 15–17 岁青训样本剖析**：比对 `captures\wave4_fm27\` 首个与末个快照的球员指针池（检测是否有新增/移除指针），同时统计全库 15–18 岁实机球员的 CA/PA 分布、出生日期分布、属性模板（含固定免费属性/位置权重）、性格隐藏属性与所属俱乐部设施/声望相关性。
2. **Newgen 生成主流程反汇编**：在 `game_plugin.dll` 中定位青训刷新入口与核心函数，精确提取：
   - 国家 `Youth Rating` / `Game Importance` / `FA Financial Power` 与俱乐部 `Youth Recruitment`、`Junior Coaching`、`Youth Facilities` 如何共同决定 PA/CA 概率分布与抽样上限；
   - 青训主管（HOYD）或教练的性格（职业、野心、忠诚、压力、体育精神、气质、情绪、争议）与偏好阵型/位置遗传权重与触发概率；
   - 属性分配算法（如何从目标初始 CA 和位置模板生成 54 项属性、双脚、身高/体重与 PPM）。
3. **交付 `reimpl_newgen_engine.py`、`verify_w4_03.py`、`verification.json` 与 `REPORT.md`**，在实机 15–18 岁样本上跑分布一致性检验（KS/分位数校验）。
""",
    },
    "w4_04_fm24_live_ca_valuation_struct_vs_fm27": {
        "title": "W4-04｜FM24 真机动态 CA/RCA、位置惩罚、弱脚、结构体布局与身价引擎 vs FM27 逐项精确对比",
        "body": r"""
## 核心任务目标
这是 FM24 vs FM27 底层换代（旧自研引擎 `fm.exe` vs Unity 时代 `game_plugin.dll`）的核心动态实证轨道！
我们已经通过 Win32 x64 跳板机在台式机 FM24 真机上跑出了与 FM27 1:1 镜像的原生真值数据集（`captures\wave4_fm24\`）：
- `fm24_native_14x54_ca_matrix.json`（1,540 次直调 FM24 `0x019CA010`）
- `fm24_native_pos_penalty_234.json`（234 次直调 FM24 `0x019CF510`）
- `fm24_native_weakfoot_205.json`（205 次直调 FM24 弱脚与多位置扫频）
- `fm24_live_vectors.json` 及 `fm24_pool*_t0/t1.{bin,json}`（实机发现对象池与前后变化）

请你完成逐整数/逐字节的 FM24 vs FM27 深度对比：
1. **1,540 组 14×54 CA 属性权重矩阵 1:1 精确差值**：把 FM24 `fm24_native_14x54_ca_matrix.json` 与 FM27 `captures\wave2_dynamic\native_14x54_ca_matrix.json` 及 `wave2\w2_d4_native_14x54_ca_matrix_closure\fm27_exact_ca_engine.py` 逐点比对——**精确证明 SI 在 FM24→FM27 中到底改了哪怕 1 个属性权重没有**！如存在任何差异，反汇编 FM24 `0x019CA010` 找出精确权重表差异。
2. **位置惩罚 `0x019CF510` vs `0x0175C030` 与弱脚规则 1:1 比对**：核验 234 组位置惩罚（含后卫+前锋 `cmovae` 分支）与 205 组弱脚/多位置扫频，确认两代是否 100% 相同或存在微调。
3. **结构体偏移与身价滞后逻辑代际迁移**：反汇编对比 FM24 `0x262597d..0x2625cf2`（16 连续槽 `+0x1A8..+0x1E4 → +0x1E8..+0x224`，步长 `+0x40`，阈值 `250001`）vs FM27 `0x1407F20`（`+0x1EC..+0x1F4 → +0x22C..+0x234`，同样 `+0x40` 差值），并结合 `fm24_pool*_t0/t1.bin` 识别 FM24 真机球员/俱乐部核心字段偏移（CA/PA/pos15/attrs/valuation/rep）建立精确的 FM24↔FM27 内存偏移对照表！
4. **交付 `fm24_vs_fm27_ca_struct_diff.py`、`verify_w4_04.py`、`verification.json` 与 `REPORT.md`**。
""",
    },
    "w4_05_fm24_match_engine_oi_momentum_vs_fm27": {
        "title": "W4-05｜FM24 比赛引擎、针对性指示（OI）、定位球、PRNG 与动量系统 vs FM27 深度代际对比",
        "body": r"""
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
""",
    },
    "w4_06_fm24_transfer_contract_scouting_training_vs_fm27": {
        "title": "W4-06｜FM24 合同条款、工资上限、星级球探 JPA/JPP 与训练成长系统 vs FM27 代际对比",
        "body": r"""
## 核心任务目标
对比 FM24（`bin\fm24\fm.exe` + `captures\wave4_fm24\`）与 FM27（`bin\game_plugin.dll` + `wave1\w1_05_contract_agent_closure` + `wave1\w1_06_star_rating_scouting_closure` + `wave2\w2_d1_multiday_diff_growth_retraining`），把外围模拟系统的代际演进彻底摸清：
1. **合同对象与工资上限比对**：在 FM24 `fm.exe` 中定位 `0x1DCD6500`（5 亿上限，已初扫命中 `0x892a48 / 0x250cbab` 等）周边函数，比对合同 8 字节条款布局、工资上限、经纪人费用/解约金与 FM27 是否一致。
2. **星级评定（11–20 档码）与球探误差链比对**：定位 FM24 星级计算阈值（FM27: `40/55/70/85/95/103`）、PA 年龄折算（`24–25 岁 0.75`、`26–27 岁 0.50`、`>27 岁 = CA`）、知识度门槛（`21/71/100`）、JPP 青年权重上限（`7/10/12/14/17`），逐项核对 FM24 是否原样一致或存在数值调整。
3. **训练/发育/身高/多面性重训机制比对**：在 FM24 中查找青少年身高成长年龄上限（FM27 实锤 `≤18` 岁）、CA>PA 钳制、弱脚重平衡与训练类别累加器（9 类）是否与 FM27 同源。
4. **交付 `verify_w4_06.py`、`verification.json` 与 `REPORT.md`**。
""",
    },
    "w4_07_fm27_halfseason_lifecycle_growth_decline": {
        "title": "W4-07｜FM27 长周期多节点真机全生命周期物理律（成长、衰老、退役、重训、伤病与训练累加器）",
        "body": r"""
## 核心任务目标
你在 Wave 2 (`W2-D1`) 从原始 `.bin` 破获了 `+0x1F4`（9×int8 训练累加器）vs `+0x234`（真身价）以及 46 天身高/重训/扰动因果律。现在给你更长的 **Wave 4 多里程碑真机快照序列**（`captures\wave4_fm27\snap_t0`, `snap_t_hook10`, `snap_t_jan`, `snap_t_feb`, `snap_t_apr`——按实际生成目录全部读取，结合 `captures\wave2_dynamic\` 的 8d/46d 快照）：
1. **分年龄段成长与衰老曲线（15–40 岁）**：按年龄分桶统计 13,360+ 实机球员跨全周期的 CA 净变化、身体属性（速度/爆发/耐力/体质/灵活）vs 技术/精神属性变化率、PA 接近度（`PA - CA`）对成长速率的非线性阻尼曲线。
2. **退役与球员池消亡机制**：找出在后期快照中消失（或状态位切换为退役/非球员）的球员集合，分析退役年龄、声望、伤病、自由身状态与 `singleton_retirement_manager.bin` 的关联规律。
3. **长周期身高发育、位置重训与 `+0x1F4..+0x1FC` 周期律**：验证更长跨度下身高单赛季增幅上限、位置重训收敛上限，以及 `+0x1F4..+0x1FC` 9 个有符号字节在多月尺度下是否发生周期清零/溢出结算到属性成长！
4. **全结构体 `0x3C8` 未知字节发掘**：扫描跨全周期所有发生高频变化的偏移，识别并命名此前未标注的新字段（如体能/锐度/疲惫/士气/出场/进球累计字节等）。
5. **交付 `analyze_lifecycle_wave4.py`、`verify_w4_07.py`、`verification.json` 与 `REPORT.md`**。
""",
    },
    "w4_08_fm27_me_kinematics_tactics_roles_deep": {
        "title": "W4-08｜FM27 比赛引擎热路径运动学 (`0x4700000–0x4980000`)、战术指令与 19 类角色职责深度逆向",
        "body": r"""
## 核心任务目标
Wave 2 (`W2-D2`) 已通过 `.pdata` 定位了 22 条赛中真机热路径 RIP 所属函数边界（`wave2\w2_d2_match_engine_hotpaths_rip_bp`），但高层语义仅做了粗粒度分类；Wave 1 (`W1-04`) 已抓出 19 条实机 `0x58` 字节 Role Registry 记录（`captures\wave1\role_registry_live.json`）。
现在请你做**硬核、深语义的机器码级拆解**（不要笼统贴 `physics_kinematics` 标签！）：
1. **深度反汇编 Top 15 赛中真机热函数（`0x4700000–0x4980000`）**：完整追踪浮点常量、向量运算、tick 步长（dt）、传球/射门/盘带/拦截/跑位评分公式、球体运动学（阻力/旋转/弹跳/速度衰减）与球员加减速/转向半径公式。
2. **团队战术指令与球员个人指令消费点**：定位心态（Mentality）、节奏（Tempo）、传球直接度（Directness）、防线/逼抢线高度（Defensive/Engagement Line）、宽度（Width）在比赛引擎中的精确乘数/偏移常量。
3. **Role Registry（19 条 `0x58` 记录）↔ 比赛引擎行为映射**：解码 `role_registry_live.json` 与 `singleton_tactics_manager.bin` 中的职责（Defend/Support/Attack/Automatic）与默认个人指令位掩码，打通“选一个角色+职责 → 引擎里到底改了哪些参数”的闭环。
4. **交付 `reimpl_me_tactics_kinematics.py`、`verify_w4_08.py`、`verification.json` 与 `REPORT.md`**（所有公式均附精确 RVA 与指令证据）。
""",
    },
    "w4_09_fm27_manager_ai_board_intl_awards": {
        "title": "W4-09｜FM27 教练 AI、董事会信任与解雇/聘任评分、国家队征召及年度奖项引擎解析",
        "body": r"""
## 核心任务目标
拆解 FM27 俱乐部治理、教练生态、国家队征召与奖项评定四大黑箱子系统（基于 `bin\game_plugin.dll` 反汇编 + `captures\wave1\` 3,000 实机职员 / 5,000 俱乐部 + `captures\wave2_dynamic\` 46 天动态快照）：
1. **董事会信心、俱乐部愿景与主帅解雇/聘任算法**：在 `game_plugin.dll` 中定位董事会评分权重（联赛排名 vs 预期、杯赛、财政、转会、更衣室支持度）、下课红线阈值，以及 AI 俱乐部选帅打分公式（教练声望、国籍/语言、战术偏好匹配、违约金/薪资要求、近期执教成绩）。
2. **国家队征召与阵容选择算法**：追踪 AI 国家队主帅大名单选人权重（CA、近期状态/场均评分、联赛声望、位置覆盖、年龄/潜力倾斜、伤病/体能过滤与双重国籍切换触发逻辑）。
3. **年度奖项（金球奖/世界足球先生/金童奖/月最佳）评分引擎**：定位奖项候选过滤条件与投票/积分公式（声望、场均评分、进球/助攻、大赛冠军权重）。
4. **实机 3,000 职员与 5,000 俱乐部校验**：解析实机职员结构体中的声望/战术偏好/能力字段，对还原的选帅/奖项/征召模型做量化自测。
5. **交付 `reimpl_manager_board_awards.py`、`verify_w4_09.py`、`verification.json` 与 `REPORT.md`**。
""",
    },
    "w4_10_fm27_training_condition_sharpness_jadedness": {
        "title": "W4-10｜FM27 训练课表权重、9 字节训练累加器 (`+0x1F4..+0x1FC`)、体能/锐度/疲惫与伤病概率全解析",
        "body": r"""
## 核心任务目标
结合 `bin\game_plugin.dll`、`captures\wave1\`、`captures\wave2_dynamic\`（8d/46d 快照）、`captures\wave4_fm27\`（含 `singleton_training_manager.bin` 及多里程碑快照）与 `wave1\w1_08_medical_roi_closure`、`wave2\w2_d1_multiday_diff_growth_retraining`，彻底闭环 FM27 训练与体能伤病引擎：
1. **完整解码 `player+0x1F4..+0x1FC`（9×int8 训练类别累加器）**：在 `game_plugin.dll` 中定位读写 `+0x1F4..+0x1FC` 的全部函数，还原 9 个字节分别对应的训练大类（确认 byte 1 = GK 为何外场恒为 0），以及上下限钳位 `[-100, 50]` 如何结算为属性涨跌与 CA 分配！
2. **教练星级与训练效率公式**：还原进攻/防守/控球/门将/体能教练星级计算（DDM：纪律+决心+激励 与 专项属性权重、负载惩罚、设施与训练强度乘数）。
3. **Condition（体能）/ Match Sharpness（比赛锐度）/ Fatigue / Jadedness（疲惫）与伤病概率链**：定位球员结构体中对应字节偏移，还原每日恢复公式、比赛消耗曲线、自然体质（Natural Fitness）与伤病倾向（Injury Proneness）系数，并衔接队医治疗 ROI（`W1-08`）。
4. **交付 `reimpl_training_medical_engine.py`、`verify_w4_10.py`、`verification.json` 与 `REPORT.md`**（在 13,316+ 实机球员上逐字节校验 `+0x1F4..+0x1FC` 行为）。
""",
    },
    "w4_11_w3_a1_a6_closure_and_audit": {
        "title": "W4-11｜Wave 3 遗留双轨收口：`W3-A1`（VAR/越位/点球/补时）补全 + `W3-A6`（46天/长周期财政 FFP 与动态声望）成文验收",
        "body": r"""
## 核心任务目标
Wave 3 中 `gpt-6.2-astra:high@CH-A` 在两轨末尾因超长会话偶发输出裸 `tool_call` 文本提前退出：
- `<fm-dynamic>/wave3/w3_a1_var_offside_penalty_stoppage\`（仅写出了部分 `verify_w3_a1.py`，尚未完成深度反汇编闭环与 `REPORT.md`）
- `<fm-dynamic>/wave3/w3_a6_finance_ffp_dynamic_rep_46day\`（代码 `reimpl_finance_rep_v2.py`、`verify_w3_a6.py` 及 2.8MB `verification.json` 已跑通 **128/128 PASS**，仅缺最终 `REPORT.md`！）

请你作为严谨审计与收口官完成两项闭环任务：
1. **彻底补完 `W3-A1`（VAR / 越位 / 点球 / 伤停补时）**：读取已有 `wave3\w3_a1_var_offside_penalty_stoppage\` 中产物，在 `bin\game_plugin.dll` 中完整反汇编 VAR 介入条件与改判概率/容差、越位判定几何线与干扰判定、点球判罚与主罚命中决策、以及上下半场伤停补时累加规则，写出完整 `verify_w4_11_a1.py` 并运行验证。
2. **完成 `W3-A6` 完整技术报告并交叉审计**：读取 `wave3\w3_a6_finance_ffp_dynamic_rep_46day\` 全部代码与 2.8MB 数据结果，重跑核验确认 128/128 PASS，同时若 `captures\wave4_fm27\` 已有更长周期俱乐部快照则追加长周期交叉核对；并将正式成文同步写入 `<fm-dynamic>/wave3/w3_a6_finance_ffp_dynamic_rep_46day/REPORT.md`（不破坏原目录已有数据）以及你本轨独立输出目录。
3. **本轨输出目录交付完整汇总 `REPORT.md`、`verify_w4_11.py` 与 `verification.json`**。
""",
    },
    "w4_12_fm24_fm27_db_live_schema_master_bridge": {
        "title": "W4-12｜FM24 ↔ FM27 数据库 (`.dat`/FMF) 与实机内存结构体统一 Schema 总桥接图谱",
        "body": r"""
## 核心任务目标
整合全部历史数据库逆向资产（`legacy_mirror\fm24db\reports\`、`legacy_mirror\fm24db\scripts\`、`legacy_mirror\fm27db\`、`wave1\w1_10_db_live_schema_unification\`）以及最新真机动态快照（`captures\wave1\`、`captures\wave2_dynamic\`、`captures\wave4_fm27\`、`captures\wave4_fm24\`），构建**唯一权威、零冲突的 FM24 ↔ FM27 全量 Schema 桥接总图谱**：
1. **静态 `.dat`/FMF 表级桥接**：统一 `client_db.dat` / `server_db.dat` 核心表（player / club / nation / comp / city / stadium / staff / contract）在 FM24 与 FM27 中的表 ID、行步长、zstd 帧与 FMF 偏移、关键字段 4CC 编码与变动清单。
2. **实机内存结构体代际偏移桥接**：统一整理 `ACTUAL_PLAYER`（`0x3C8` 字节，含已纠偏的 `+0x1F4` 9×i8 训练累加器与 `+0x234` 真身价）、`FULL_CONTRACT`（200B，vtable `0x4C5DFB8`）、`CLUB`（`club+0x18 → team+0xA8` 声望路径）、`NON_PLAYER/STAFF`、以及 FM24 `0x262597d`（`+0x1A8→+0x1E8`）vs FM27 `0x1407F20`（`+0x1EC→+0x22C`）的 `+0x40` 偏移演化规律。
3. **机器可读 Schema JSON + 校验脚本**：输出 `fm24_fm27_master_schema.json`、`verify_w4_12.py`、`verification.json` 与 `REPORT.md`，实测用该 Schema 批量解析 FM27 与 FM24 真机 `.bin` 快照全部校验通过！
""",
    },
    "w4_13_fm27_competition_rules_reputation_coefficients": {
        "title": "W4-13｜FM27 赛事规则引擎、动态联赛声望、洲际欧战积分系数、奖金分配与劳工证/报名校验",
        "body": r"""
## 核心任务目标
基于 `bin\game_plugin.dll`、`captures\wave1\`（5,000 俱乐部）、`captures\wave2_dynamic\`（46 天俱乐部变化）、`wave3\w3_a6_finance_ffp_dynamic_rep_46day\` 以及 `legacy_mirror\fm24db\reports\t01f_comp_row_offsets.json`，深度拆解 FM27 赛事与声望传播引擎：
1. **动态联赛声望与欧战/洲际积分系数引擎**：定位赛季末联赛声望更新公式（5 年积分滚动窗口、俱乐部声望加权平均、洲际淘汰赛系数加分与升降级传播）。
2. **赛事奖金、电视转播分成与降级伞降金（Parachute Payments）**：追踪排名奖金、转播收入分配逻辑与俱乐部财务更新链。
3. **阵容报名、本国/本队青训（HG/HGN/HGC）、非欧名额与英超劳工证（ESC/GBE）积分规则**：在 `game_plugin.dll` 中提取核心校验常量、积分门槛表与豁免条件。
4. **交付 `reimpl_competition_rules.py`、`verify_w4_13.py`、`verification.json` 与 `REPORT.md`**。
""",
    },
    "w4_14_fm_unified_sdk_and_truth_registry": {
        "title": "W4-14｜FM27 + FM24 统一真值 Python SDK (`fm_truth_sdk`) 与全量证伪/确认总账集成验收",
        "body": r"""
## 核心任务目标
把 Wave 1–3 以及已同步的真机动态成果全部工程化、去重化、标准化，交付一套**开箱即用、零外部依赖（仅标准库/numpy）、100% 回归测试通过的 `fm_truth_sdk` Python 工具包与全量真值总账**：
1. **整合全部已实锤 L3/L4 模块**到 `fm_truth_sdk/` 包内（读取并复用已验证代码，严禁私自篡改已通过公式）：
   - `ca_engine.py`：FM27 3,979/3,979 MAE=0 精确 CA/RCA 引擎（复用 `wave2\w2_d4_native_14x54_ca_matrix_closure\fm27_exact_ca_engine.py`），并支持与 FM24 实机矩阵（若 `captures\wave4_fm24\fm24_native_14x54_ca_matrix.json` 存在）一键回归比对！
   - `contract_parser.py`：9,889 份 200B `FULL_CONTRACT` 二进制解码器（含 8B 条款块与 5 亿上限）。
   - `scouting_stars.py`：星级评定 11–20 档码、PA 年龄衰减、知识度门槛与 JPA/JPP 误差模型。
   - `match_oi_momentum.py`：四类 OI 常量、动量 `2A/(A+B)-1`、PCG64 PRNG 与 QME 辅助函数。
   - `player_struct.py`：FM27 `0x3C8` 字节实机球员二进制解析器（正确区分 `+0x1F4..+0x1FC` 9×int8 训练累加器与 `+0x234` 真市场身价）。
   - `finance_medical.py`：队医效率 ROI 与俱乐部声望/财政解析辅助（`club+0x18 → team+0xA8`）。
2. **全量真值与证伪总账（`truth_registry.json`）**：机器可读列出所有已实锤规则（L4/L3）与所有已推翻的旧 T01–T37 误判（含 `+0x1F4` 身价案、`cmovae` bug、`0x34B0E0` 假动量、`0x1DCD6500` 5亿上限、T29 条款布局、`club+0xA8` 假路径、PCG 零命中误判等）。
3. **全自动回归测试套件 `verify_w4_14.py`**：直接针对本地真机快照（Wave 1 / Wave 2 / Wave 4 可用快照）执行端到端回归测试，输出 `verification.json`（要求 `all_pass: true`）与详尽使用手册 `REPORT.md`。
""",
    },
}


def main():
    for tid, cfg in TRACKS.items():
        out_dir = OUT_ROOT / tid
        out_dir.mkdir(parents=True, exist_ok=True)
        prompt = f"""# {cfg['title']}

> **任务编号**：`{tid}`  
> **你的专属独立输出目录**：`{out_dir}`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

{cfg['body'].strip()}

{COMMON_RULES.strip()}
"""
        pfile = PROMPTS_DIR / f"{tid}.md"
        pfile.write_text(prompt, encoding="utf-8")
        print(f"Wrote {pfile} ({len(prompt)} chars)")


if __name__ == "__main__":
    main()
