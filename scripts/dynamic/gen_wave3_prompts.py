#!/usr/bin/env python3
"""Generate Wave 3 (6x gpt-6.2-astra:high@CH-A) prompts closing all remaining FM27 black boxes."""
from pathlib import Path
import os

PDIR = Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "prompts" + "/" + "wave3")
PDIR.mkdir(parents=True, exist_ok=True)

HEADER = r"""# 任务总则（FM27 剩余硬核黑箱全闭环 · Wave 3 · `gpt-6.2-astra:high@CH-A`）

## 本地工作区与数据包（全部在本地 SSD，禁止自行 SSH 操作远程 fm.exe）
- **主工作区**：`<fm-dynamic>\`
- **本地二进制**：`<fm-dynamic>\bin\game_plugin.dll`（406 MB，FM27 Steam build `26797085`，ImageBase `0x180000000`）；本地 `python` 预装 `capstone`, `pefile`, `numpy`, `scipy`, `pandas`。
- **Wave 1 & Wave 2 新鲜真机动态抓包**：
  - `<fm-dynamic>\captures\wave1\`（12,815 实机球员含合同二进制 + 5,000 俱乐部 + 3,000 职员 + 原生 CA Oracle 2,000 实机 + 439 合成）
  - `<fm-dynamic>\captures\wave2_dynamic\`（8日 & 46日 `2026-d210→d218→d256` 13,316 实机球员与俱乐部全量快照 `clean_snap_t0/t1/t30` + `clean_7day_players_diff.json` + `clean_30day_players_diff.json` + **22 条实机赛中 `0x4700000–0x4980000` 热路径 RIP** `rip_active_vs_idle_diff.json` + `rip_gentle_active.json` + `native_14x54_ca_matrix.json`）
- **旧项目只读镜像**：`<fm-dynamic>\legacy_mirror\fm27game\`（含全部 T01–T37 报告、脚本、RTTI 表 `rtti_all.txt`）。

## 铁律
1. **严格只写自己专属输出目录**（见下方），绝不改动其他目录。
2. **最高诚实与证据分级（fail-closed）**：明确标明 `[L4-真机动态实锤]`、`[L3-静态反汇编确认]`、`[已证伪旧结论]`、`[待后续定向Hook]`，绝不编造公式或伪造系数。
3. **必须编写并亲自运行 `verify_<id>.py` 输出 `verification.json`**（所有反汇编字节/常量/RVA/实机统计指标由脚本真实核验）。
4. **中文精炼、表格式、极高密度交付**。
"""

TASKS = {
    "w3_a1_var_offside_penalty_stoppage": (
        "W3-A1：VAR 裁决 / 越位几何容差 / 点球概率 / 补时累计语义闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave3\w3_a1_var_offside_penalty_stoppage\`

## 核心任务（攻克旧 `t32_var_offside_stoppage_time` & `t37_var_offside_closure` 1/6 FAIL）
1. **以旧 `tracks/t32_var_offside_stoppage_time/out/`、`tracks/t37_var_offside_closure/out/`、`tracks/t29_referee_foul_card_var_engine/out/` 与 `rtti_all.txt` 为起点，在本地 `game_plugin.dll` 深挖 4 大模块（追深 3–5 层 callee）**：
   - **VAR 触发与改判链**：定位 VAR review 触发条件（禁区犯规/手球/越位/直红）、改判概率或几何复核判定函数、以及 `simatch` 配置常量引用。
   - **越位几何判定链**：定位越位线坐标比较（防守方倒数第二人 X 坐标 vs 攻方接球者 X 坐标）、是否存在厘米级/浮点容差常量（从 `.rdata` 精确提取 IEEE-754 float 位型！）与传球瞬间帧判定。
   - **点球/禁区犯规判罚与扑救/主罚概率链**：定位禁区边界几何判断、裁判 `0x03195A20` 吹罚分支、点球射门/扑救消费属性（Penalty Taking / Composure / Finishing / GK Reflexes / Anticipation）与随机数掷骰。
   - **伤停补时（Stoppage Time）累计规则**：定位补时秒数/分钟累加事件类型（进球、换人、伤病、VAR、拖延时间）及最低/最高截断。
2. **对照 `rip_active_vs_idle_diff.json`（22 条实机赛中热路径）**：核查是否有热路径直达裁判/事件/越位判定链。
3. **交付**：`REPORT.md`、`var_offside_penalty_stoppage_rvas.json`、`reimpl_var_offside_v2.py`、`verify_w3_a1.py`、`verification.json`。
"""
    ),
    "w3_a2_oi_ai_counter_tactics": (
        "W3-A2：OI（针对性指令）& AI 主帅临场反制/换人/轮换逻辑闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave3\w3_a2_oi_ai_counter_tactics\`

## 核心任务（攻克旧 `t36_deep_oi_and_ai_counter_tactics_truth` & `t37_oi_ai_counter` 2/5 FAIL）
1. **深度追穿 OI（Opposition Instructions：紧逼/铲球强度/贴身盯防/逼向弱脚）原生消费链**：
   - 从 `TACTICS_MANAGER`（`0x586F940`）、`singleton_tactics_manager.bin`、旧 T36/T37 定位的 OI RTTI/advice 类出发，在 `game_plugin.dll` 追踪 OI bitflags/enum 在比赛引擎 `0x4700000–0x4980000` 及 `0x340000–0x360000` 区的真实读取点与浮点乘数！
   - 特别查清“逼向弱脚（Show onto weaker foot）”和“凶狠铲球（Tackle harder）”到底改了哪些真实参数（压迫距离？犯规率乘数？惯用脚传射惩罚？）。
2. **深度追穿 AI 主帅临场反制战术与换人阈值**：
   - 核实“AI 会读玩家战术作弊针对”这一社区传言的机器码真相：定位 AI 赛前/赛中调整心态（Mentality）、阵型、压迫线与临场换人的真实输入（是否只看声望/比分/时间/体能/黄牌/主帅 `Nrot` & `Nint` 属性？）。
   - 结合 `captures/wave1/staff_live_3000.json` 验证 AI 主帅相关属性分布。
3. **交付**：`REPORT.md`、`oi_ai_counter_rva_chain.json`、`reimpl_oi_ai_counter_v2.py`、`verify_w3_a2.py`、`verification.json`。
"""
    ),
    "w3_a3_match_duels_gk_setpieces": (
        "W3-A3：比赛 4 大对抗数学（传射盘抢）+ 门将 AI + 定位球执行深层闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave3\w3_a3_match_duels_gk_setpieces\`

## 核心任务（攻克旧 `t32_pass_shoot_dribble_tackle_math` & `t37_match_duels_math` 6/8 FAIL）
1. **从实机捕获的 22 条赛中 `0x4700000–0x4980000` 热路径 RIP + 旧 T32/T35/T37 锚点（`0x492D060`, `0x348B00`, `0x35D890`, `0x1B6640`）出发，向内深挖 4 大对抗与门将/定位球原生函数**：
   - **传球（Pass）**：传球目标评分、落点误差/球速公式、属性消费（Passing/Vision/Technique/Decisions）。
   - **射门与门将扑救（Shoot & GK）**：射门偏转/球速、门将反应/选位/扑救掷骰判定（对接旧 `t32_goalkeeper_ai_engine`）。
   - **盘带与抢断/拦截（Dribble / Tackle / Interception）**：攻防双方属性对比公式、铲球成功 vs 犯规分支。
   - **争顶（Aerial Duel）**：身高 `+0x22E` vs Jumping Reach / Heading / Strength / Balance 消费确认（验证 FM 社区“身高只影响动画还是直接进公式”真相！）。
   - **定位球（角球/任意球）**：对接旧 `t32_setpiece_routine_ai`，核验站位与得分判定链。
2. **所有提取到的浮点常量、公式、属性偏移必须给出精确 RVA 与 `.rdata` 十六进制字节**；未闭合分支诚实标明并给出下轮精确 Hook RVA。
3. **交付**：`REPORT.md`、`match_duels_gk_rvas.json`、`reimpl_match_duels_v2.py`、`verify_w3_a3.py`、`verification.json`。
"""
    ),
    "w3_a4_teamtalk_press_dynamics_promises": (
        "W3-A4：球队谈话 / 发布会 / 更衣室层级 / 75 项承诺违约系数矩阵闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave3\w3_a4_teamtalk_press_dynamics_promises\`

## 核心任务（攻克旧 `t36_deep_teamtalk_press_interaction_matrix` & `t37_teamtalk_coefficients` 5/7 FAIL）
1. **深度反汇编 `game_plugin.dll` 中的 3 大互动管理器（Team Talk / Press Conference / Player Interaction & Promises）**：
   - 沿旧 T26/T36/T37 定位的 3 大管理器 RTTI、vtable 与核心处理函数向内深挖 3–5 层 callee，提取：
     - 语调（Tone：鼓励/冷静/愤怒/扔水瓶等）× 性格属性（Professionalism / Determination / Pressure / Temperament / Ambition / Controversy）对士气（Morale）与比赛专注度/紧张度的真实查表或权重算术；
     - 赛中/半场/赛后比分情境（领先/平局/落后、实力强弱差）门控分支；
     - 更衣室层级（Team Leader / Highly Influential / Core Social Group）对队内士气传导与承诺（Promises）违约爆发的精确权重与触发阈值。
2. **结合本波 8 日/46 日实机动态差分（`clean_7day_players_diff.json`、`clean_snap_t0/t1/t30`）**：核查实机球员对象中士气/快乐度相关动态变化偏移的值域分布。
3. **交付**：`REPORT.md`、`teamtalk_promises_matrix.json`、`reimpl_teamtalk_dynamics_v2.py`、`verify_w3_a4.py`、`verification.json`。
"""
    ),
    "w3_a5_momentum_prng_referee_qme_truth": (
        "W3-A5：动量 / 脚本传言 / PRNG / 主场优势 / QME vs 完整 ME 偏差机器级定案",
        r"""## 专属输出目录
`<fm-dynamic>\wave3\w3_a5_momentum_prng_referee_qme_truth\`

## 核心任务（用机器码 + 实机数据对 FM 社区最具争议的“脚本/动量/QME黑箱”给出权威定案）
1. **动量（Momentum）与“脚本/橡胶带（Rubber-banding）”机器码审计**：
   - 深挖 `0x34B0E0`（旧标注动量处理区）及其调用者/callee（3–5 层）、TLS PRNG（乘数 `0x5851F42D4C957F2D` 等）在比赛引擎与每日模拟中的真实消费方式。
   - 给出明确证据裁决：是否存在“玩家连胜后暗改 AI 属性/强行输球”的代码分支？抑或真实存在的是体能衰减、自满/紧张情绪、主场优势、AI 心态切换与独立 PRNG？
2. **QME（快速比赛演算）vs 完整 ME 偏差核验**：
   - 结合旧 `t28_qme_quick_match_engine_decomp`、`t32_qme_vs_full_me_delta`、`t29_weather_pitch_home_advantage_travel` 与本波 22 条实机赛中热路径 RIP，量化 QME 与完整 ME 在主场优势、战术/CA 权重、体能/伤病消耗、红黄牌上的核心公式差异。
3. **交付**：`REPORT.md`、`momentum_prng_qme_audit.json`、`verify_w3_a5.py`、`verification.json`。
"""
    ),
    "w3_a6_finance_ffp_dynamic_rep_46day": (
        "W3-A6：46 天真机俱乐部与声望动态差分 + 财务/FFP/赞助/董事会信心闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave3\w3_a6_finance_ffp_dynamic_rep_46day\`

## 核心任务（用本波新鲜 46 天实机俱乐部与球员快照差分，实证闭合财务、赞助与动态声望！）
1. **全量对比 `clean_snap_t0/` (`2026-d210`) → `clean_snap_t1/` (`2026-d218`) → `clean_snap_t30/` (`2026-d256`) 中的 2,000+ 家实机俱乐部原始二进制（`clubs_sample.bin` + `clubs_sample.json`）与 13,316 名球员声望变化**：
   - 精确统计 46 天内哪些俱乐部偏移发生变化（声望 `+0xA8`、财务指针/余额、预算、董事会信心、青训/训练设施等），逐字节做俱乐部对象动态变化直方图！
   - 分析 8 天与 46 天内发生球员声望（`+0x25E/+0x260/+0x262`）变化的全部样本（与 `CA`/`PA`/年龄/出场的关联规律）。
2. **复核并深化旧 T26/T36 财务与声望核心公式**：
   - 在本地 `game_plugin.dll` 交叉验证预算分配 `0x1475350`、赞助结算 `0x143CAA0`、董事会信心 `0x21CBDD0` 以及动态声望/上座率/商业收入公式，区分 `[L4-真机46天实锤]` 与 `[L3-静态反汇编确认]`。
3. **交付**：`REPORT.md`、`finance_rep_46day_diff.json`、`reimpl_finance_rep_v2.py`、`verify_w3_a6.py`、`verification.json`。
"""
    ),
}

for wid, (title, body) in TASKS.items():
    p = PDIR / f"{wid}.md"
    p.write_text(f"# {title}\n\n{HEADER}\n---\n\n{body.strip()}\n", encoding="utf-8")
    print(f"Wrote {p.name} ({p.stat().st_size} B)")
