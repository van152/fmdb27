#!/usr/bin/env python3
"""Generate the 10 zero-overlap Wave 1 prompts for FM27 dynamic closure & data overhaul."""
from pathlib import Path
import os

PROMPT_DIR = Path(os.environ.get("FM_DYNAMIC_ROOT", ".") + "/" + "prompts" + "/" + "wave1")
PROMPT_DIR.mkdir(parents=True, exist_ok=True)

COMMON_HEADER = r"""# 任务总则（FM27 动态逆向闭环与旧数据重构 · Wave 1）

## 本地工作区地图（全部在本地 SSD，禁止自行 SSH 操作远程 fm.exe）
- **主工作区**：`<fm-dynamic>\`
- **本波新鲜实机动态数据包**（2026-12-09 实机直采，FM27 Steam build `26797085`，存档 `FM27-DIAG-CLEAN-NO-FMF-0409.fm`，日期 `2026-d099`，全库 12,815 名实机球员 + 5,000 俱乐部 + 3,000 职员 + 435 对象池 + 原生 x64 Oracle 直调真值）：
  - `<fm-dynamic>\captures\wave1\wave1_capture_summary.json`
  - `<fm-dynamic>\captures\wave1\players_corpus_all.json`（12,815 名实机球员核心字段）
  - `<fm-dynamic>\captures\wave1\clubs_corpus_5000.json`（5,000 家实机俱乐部）
  - `<fm-dynamic>\captures\wave1\staff_live_3000.json`（3,000 名实机职员）
  - `<fm-dynamic>\captures\wave1\role_registry_live.json` + `role_registry_raw.bin`
  - `<fm-dynamic>\captures\wave1\managers_and_pools_meta.json` + `contracts_pool_live.json` / `agents_pool_live.json` / `injuries_pool_live.json`
  - `<fm-dynamic>\captures\wave1\native_oracles_wave1.json`（原生 `0x0175C030` 234 组 + `0x017590D0` 205 组扫频真值）
  - `<fm-dynamic>\captures\wave1\live_players_native_ca_oracle_2000.json`（2,000 名实机球员直调 `0x017590D0` & `0x0175CC50` 结果）
  - `<fm-dynamic>\captures\wave1\live_snapshot\`（原始二进制 `players_sample.bin` 17.5MB 含每名球员的完整对象体与合同体、`players_sample.json` 含精确 `bin_offset`/`shift`/`contract_bin_offset`/`contract_bin_size`、`clubs_sample.bin` 7.6MB、`pools_live.json`、`singleton_*.bin`）
- **本地二进制与反汇编工具**：
  - `<fm-dynamic>\bin\game_plugin.dll`（`406,938,072 B`，ImageBase `0x180000000`，与实机完全一致）
  - 本地 `python`（Python 3.14）已预装 `capstone`, `pefile`, `numpy`, `scipy`, `pandas`！可直接用 `pefile` + `capstone` 高速定点反汇编/常量读取/xref，切勿对 406MB 做低效纯 Python 逐字节循环（用 `bytes.find` / `re` / `mmap` / `.pdata` 定位）。
- **旧项目只读镜像**：
  - `<fm-dynamic>\legacy_mirror\fm27game\`（含全部旧 `reports/`、`tracks/*/out/`、`scripts/`、`rtti_all.txt`）
  - `<fm-dynamic>\legacy_mirror\fm27db\`（含 `AGENTS.md`、`fm27_field_dictionary.json`、`ext1_people_l3_schema.json`、`ext3_master_l3_schema_v2.json`、`fm27_vs_fm24_atlas.json`）

## 铁律（违反任意一条视为失败）
1. **严格只写自己专属输出目录**（下方指定），绝不修改 `captures/`、`bin/`、`legacy_mirror/` 或其他子代理目录。
2. **最高诚实与证据分级（fail-closed）**：每条结论必须标明 `[L4-动态实机闭环]`、`[L3-静态反汇编确认]`、`[已证伪旧结论]` 或 `[待Wave2/3动态Hook]`。绝不编造公式或系数，绝不把合成测试冒充实机回测。
3. **必须可执行且亲自跑通验证**：必须编写并实际运行 `verify_<id>.py`，输出 `verification.json`，所有宣称的样本数、MAE、最大误差、命中率、RVA、常量必须由脚本真实算出。
4. **中文精炼高质量交付**：结构清晰、表格式呈现、消除旧报告的啰嗦与口径矛盾；若某子问题确实必须等待 Wave 2（赛中 Hook/RIP）或 Wave 3（跨日硬件写断点/快照差分），必须给出可直接执行的 **精确目标 RVA + 寄存器/内存偏移 + 触发配方**。
5. **安全边界**：绝不涉及 Denuvo/保护层/反调试/破解，仅分析纯游戏模拟逻辑。
"""

TASKS = {
    "w1_01_canonical_audit_cleanup": (
        "W1-01：全量旧资产清洗 & 唯一权威真值台账重建",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_01_canonical_audit_cleanup\`

## 任务目标（解决“旧的数据整理质量不够好”的头号任务）
彻底盘点并清洗 `<fm-dynamic>\legacy_mirror\fm27game\` 中的 **全部历史轨道（T01–T37 共 100+ 轨，特别把从未纳入总审计的 14 轨 T37 完整并入）** 以及 `fm27game/reports/` 里的旧总报告与审计 JSON，建立唯一、干净、机读、无口径冲突的新权威总账。

## 必须完成的分析与交付
1. **全轨道机器扫描与真相归档**：
   - 扫描 `legacy_mirror\fm27game\tracks\*` 下全部轨道的 `REPORT.md`、`DONE.md`、`verify_result.json`、`reimpl_*.py`。
   - 核查旧审计 `T25_T36_UNIFIED_REGRESSION_AUDIT.json` 中的 87 轨 + 新增 14 轨 T37 + 早期 T01–T24 轨道。
   - **逐条识别口径冲突/质量缺陷**：例如同一子系统在 T25–T29 宣称“100% 闭环”但到了 T36/T37 被实证反驳或退回未闭环的条目（如 role registry 539 vs 23 vs 19、PPM 12/13 互斥被 11 例反例推翻、valuation MAE 4.7M、contract vtable 错位等）。
2. **输出统一权威目录**（`CANONICAL_CATALOG.json`）：
   - 按业务域分组（CA/RCA 与属性、训练/成长/重训、比赛引擎 ME/QME、战术/角色/OI、转会/身价/合同、财务/董事会/声望、球探/星级/新星、医疗/伤病/体能、社交/谈话/承诺、赛事规则/裁判/VAR、引擎底座/单件/对象池/IL2CPP）。
   - 每条记录包含：`domain`, `topic`, `tracks_involved`, `evidence_level` (`L4_DYNAMIC_CLOSED` / `L3_STATIC_PARTIAL` / `DISPROVEN_LEGACY` / `NEEDS_WAVE2_MATCH` / `NEEDS_WAVE3_MULTIDAY`), `key_rvas`, `verified_formulas`, `known_conflicts_with_legacy`, `next_dynamic_recipe`。
3. **产出一份极高质量的《FM27 历史研究清洗总账与动态攻关路线图》**（`REPORT.md`），并编写 `verify_w1_01.py` 校验 `CANONICAL_CATALOG.json` 覆盖 100% 轨道、无悬空引用、统计口径自洽，落盘 `verification.json`。
"""
    ),
    "w1_02_reimpl_5000_backtest": (
        "W1-02：33 个 reimpl 模块 + 原生 CA/RCA Oracle 12,815 实机大回测与纠偏",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_02_reimpl_5000_backtest\`

## 任务目标（彻底攻克旧 `t37_large_sample_backtest_all_reimpl` 2/6 FAIL）
利用本波新鲜实机数据包（`12,815` 名完整实机球员 + `5,000` 俱乐部 + `3,000` 职员 + **2,000 名实机球员直调 `0x017590D0` & `0x0175CC50` 原生 Oracle 结果** + **234 组 `0x0175C030` + 205 组 `0x017590D0` 合成扫频原生真值**）：
1. **先彻底查明 Pass 2 里 `live_players_native_ca_oracle_2000.json` 与 `native_oracles_wave1.json` 中 `0x017590D0` / `0x0175CC50` 返回值编码/参数 ABI 的真相！**
   - 注意：刚才 Pass 2 跑 `0x0175CC50` 时发现 `rax & 0xFFFF` 与 `stored_ca` 差值很大（~31809）！请立刻反汇编 `game_plugin.dll` 中的 `0x017590D0`（函数尾部 `ret` 前 `eax`/`xmm0` 返回什么？参数 `rcx` 是 `player` 还是 `person69`？偏移是 `+0x148` 还是 `+0x150`？）和 `0x0175CC50`，查清真实调用约定与返回值语义（是 float 在 `xmm0`？还是 `person69` 起始偏移差 8 字节？还是第 2 参数 `edx` 传错了？），把真实原理解释清楚并对照 `0x0175C030` 234 组原生真值逐条验证！
2. **对旧 `legacy_mirror\fm27game\tracks\t3*\out\reimpl_*.py`（全部 33 个模块）及 `t29` 公式库做系统实机大样本回测**：
   - 将 33 个模块按“可直接实机 12,815/5,000 样本回测”、“仅静态基元/需赛中或跨日动态数据”、“旧公式存在明显偏差”精确分桶。
   - 对每个可实机回测的模块（CA/RCA 求解器、位置惩罚 `0x0175C030`、财务/预算/俱乐部声望、职员/教练星级、身价旧公式、PPM、弱脚等），在 **全部可用实机样本（最高 12,815 球员 / 5,000 俱乐部 / 3,000 职员）** 上真实运行回测，给出精确的 `N`, `MAE`, `RMSE`, `max_abs_err`, `within_1pct` / `exact_match` 指标。
   - 对误差超标或发现 bug 的模块，直接写出修复后的参考实现 `reimpl_fixed_core.py` 并对比修复前后误差。
3. **交付**：`REPORT.md`、`BACKTEST_MATRIX_LIVE.json`、`reimpl_fixed_core.py`、`verify_w1_02.py`、`verification.json`。
"""
    ),
    "w1_03_valuation_0x1605d50_closure": (
        "W1-03：球员身价引擎 `0x1605D50` 深度反汇编 + 12,815 实机闭环",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_03_valuation_0x1605d50_closure\`

## 任务目标（攻克旧 `t34_valuation` + `t37_valuation_closure` 4/7 FAIL，原 MAE 474 万英镑 / R² 0.20）
结合本地 `game_plugin.dll`（Capstone 深度静态 CFG + callee 追踪）与本波新鲜 **12,815 名实机球员（含 `players_sample.bin` 完整 `0x560` 字节对象 + 关联合同二进制 `contract_bin_offset/size` + 5,000 家俱乐部 `clubs_sample.bin`）**：
1. **深度拆解 `0x1605D50` 及其关键 callee（`0x1639A60` / `0x163A3C0` / `0x163AE40` 及主函数内前 15 个高权重算术/查表块）**：
   - 追踪从 `player` 指针（及 `contract_ptr`、`club_ptr`、`nation/league rep`）读取的**每一个精确偏移**，并与 `players_sample.bin` 实机内存逐一核对字段值域！
   - 彻底搞清为什么旧 T34 公式在高 CA（180+）球员上低估 94%（实际 245M–283M vs 旧预测 13M–16M），以及 `300,000,000` 哨兵值、0 值、租借/合同到期/挂牌/青训球员分别走哪条分支。
   - 还原 `0x1407F89–0x1407FBB` 迟滞更新与主估值之间的完整关系。
2. **基于实机 12,815 球员 + 合同 + 俱乐部数据做严格分层回归与原生公式重建**：
   - 必须从 `players_sample.bin` 与 `players_sample.json` 真实读取年龄/出生日、CA/PA、声望（`+0x25E/+0x260/+0x262`）、合同工资/剩余年限（从 `contract_bin_offset` 解码！）、俱乐部声望（关联 `team_ptr` / `clubs_sample.bin`）、位置等真实字段。
   - 实现 `reimpl_valuation_v2.py` 并在 **全部非哨兵实机球员（N > 5,000）** 上实测 R²、MAE、中位相对误差、<1% / <5% / <10% 命中率，以及按 CA/年龄/声望/合同余期分层的离群诊断。
   - 若仍存在必须通过动态 Hook `0x1605D50` 入参/中间寄存器才能闭合的虚函数或联赛系数表，必须诚实标注并给出 **精确的 Wave 2 动态 Hook/Call 配方（精确 RVA、寄存器、需 dump 的对象偏移）**。
3. **交付**：`REPORT.md`、`valuation_fields_and_branches.json`、`reimpl_valuation_v2.py`、`verify_w1_03.py`、`verification.json`。
"""
    ),
    "w1_04_role_registry_fix": (
        "W1-04：战术角色注册表 (`0x587ED58..60`) 与角色适应度公式彻底修复",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_04_role_registry_fix\`

## 任务目标（彻底攻克旧 `t37_role_registry_fix` 0/8 FAIL）
你手上有本波新鲜实机抓取的 `role_registry_live.json` + `role_registry_raw.bin`（19 条完整 `0x58`-byte 原始记录 + 内部全部有效指针的 64 字节解引用 + 邻近全局变量 `0x587ED00..0x587EE00`）以及 `singleton_tactics_manager.bin` + 本地 `game_plugin.dll`！
1. **彻底查清 19 vs 23 vs 539 之谜**：
   - 解析 `role_registry_raw.bin` 19 条 `0x58`-byte 记录的每一个字段（key、指针、浮点、数组长度），对照 `0xF38470` 二分查找和 `0xF38330`（及所有 `xref-call` 上游调用者，追深 3–5 层！）。
   - 搞清楚 `[0x587ED58..0x587ED60]` 到底装的是“位置大类/职责容器（所以只有 19 或 23 条）”还是动态懒加载缓存？真正的全量战术角色/职责属性权重表（539 条或完整 JSB/内存表）究竟存在 `tactics_manager` 还是哪个全局地址/子向量里？
2. **完整还原角色适应度（Role Suitability / Role Rating）原生计算公式**：
   - 在 `game_plugin.dll` 中沿 `0xF38330` / `0xF38470` 的调用者与消费者向下追穿：定位读取“关键属性（Key）/ 次要属性（Preferable）”权重、归一化分母、位置熟练度系数及 `95`（或实际阈值）的真实机器指令！
   - 结合 `players_corpus_all.json`（12,815 名实机球员）验证角色评分计算范围、排序合理性与一致性。
3. **交付**：`REPORT.md`、`role_registry_decoded.json`、`reimpl_role_suitability.py`、`verify_w1_04.py`、`verification.json`。
"""
    ),
    "w1_05_contract_agent_closure": (
        "W1-05：合同对象体解码、条款向量 & 经纪人谈判逻辑动态核验",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_05_contract_agent_closure\`

## 任务目标（攻克旧 `t26_contract_agent_negotiation` + `t37_contract_negotiation_fix` 2/4 FAIL）
旧 T26/T37 卡在“拿不到实机合同样本 + 基址错位 + Linux 环境无法回测”。本波新鲜抓包已经把 **上万份真实实机合同二进制直接抓进了 `live_snapshot\players_sample.bin`（每条在 `players_sample.json` 中带 `contract_ptr`, `contract_bin_offset`, `contract_bin_size`）**，并且抓到了新鲜模块基址下的 `contracts_pool_live.json` / `agents_pool_live.json` 和 `managers_and_pools_meta.json`！
1. **全量实机合同对象（N > 5,000）字段级解码与核验**：
   - 从 `players_sample.bin` 按 `contract_bin_offset/size` 解析全部非空合同：精确核验工资（周薪/年薪单位与偏移）、起止日期、奖金/解约金/条款向量 `+0x68`（逐字节解码条款 kind 枚举分布，验证/修正 T29 的 28 种条款表！）、球队角色/承诺字段。
   - 修复旧 T26 `AGENT_MANAGER` / `CONTRACT_MANAGER` 基址与 pool header 解析（结合 `contracts_pool_live.json` 与 `agents_pool_live.json`）。
2. **深度反汇编 `0x24136A0`、`0x2413CA0`、`0xDBB790`、`0x1AD84E0`、`0x1AD8BE0`、`0x1D53250` 及其下游 3–5 层 callee**：
   - 追踪工资要求计算、1.1x 续约乘数触发条件（`r8b` 来源）、`30,000,000` 上限分支、经纪人耐心/佣金字段、以及报价接受/拒绝判定链。
   - 在实机 5,000+ 合同样本上做实证回归（工资 vs CA/声望/年龄/联赛，条款出现率与金额分布），产出 `reimpl_contract_negotiation_v2.py`。
   - 对必须靠真实谈判事件触发 Hook 才能观测的交互状态机，给出精确 Wave 3 动态 Hook 配方。
3. **交付**：`REPORT.md`、`contracts_live_decoded_summary.json`、`reimpl_contract_negotiation_v2.py`、`verify_w1_05.py`、`verification.json`。
"""
    ),
    "w1_06_star_rating_scouting_closure": (
        "W1-06：星级评定（CA/PA 星级）与球探 JPA/JPP 误差公式深挖",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_06_star_rating_scouting_closure\`

## 任务目标（攻克旧 `t37_star_rating_formula` 4/5 FAIL）
旧 T31 只找到了 Unity UI 的 `FMStarRatingSettings`（除 2 显示半星布局），而真正的 **CA/PA → 星级换算、队内相对基准/俱乐部声望基准、青年潜力白星/灰星不确定区间、球探 JPA/JPP + 球探知识度误差函数** 全部留在原生 `game_plugin.dll` 中尚未闭合。
1. **原生 `game_plugin.dll` 深度定向搜索与调用链追踪**：
   - 结合 `legacy_mirror\fm27game\runtime\live_t25\rtti_all.txt` 中所有与 `SCOUT` / `REPORT` / `STAR` / `RECOMMENDATION` / `ABILITY_RATING` / `KNOWLEDGE` 相关的 RTTI 与 vtable，在 `game_plugin.dll` 中追穿 3–5 层 callee！
   - 重点定位：① 读取 `player+0x264 (CA)` / `+0x266 (PA)` 并结合 `club+0xA8`（球队声望）或队内平均 CA 输出 `0..10`（或 `0..20` 半星 / `0..100`）评分的函数；② 读取 `staff+0x2C (JPA)` / `+0x2D (JPP)` 与知识度生成评估误差/白星范围的函数。
2. **结合本波新鲜实机样本实证分析**：
   - 利用 `players_corpus_all.json`（12,815 球员 CA/PA/声望）、`clubs_corpus_5000.json`（5,000 俱乐部 `+0xA8` 声望）、`staff_live_3000.json`（3,000 职员 JPA/JPP/CA）以及 `managers_and_pools_meta.json` 中的球探报告池（`scout`/`report` pools），核验数据分布与原生逻辑输入范围。
   - 若定位到纯计算星级/误差函数，写出精确 `reimpl_star_rating_v2.py` + 给出 Wave 2 可直接用我们 Win32 x64 跳板批量直调的 **精确 RVA + 参数签名**！
3. **交付**：`REPORT.md`、`star_scouting_rva_chain.json`、`reimpl_star_rating_v2.py`、`verify_w1_06.py`、`verification.json`。
"""
    ),
    "w1_07_ppm_64_consumers": (
        "W1-07：全 64 项 PPM 实机共现审计、40 条规则表解码与 ME 消费点精筛",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_07_ppm_64_consumers\`

## 任务目标（攻克旧 `t37_ppm_mutex_consumers` 6/7 FAIL）
旧 T36/T37 发现了 `1,160` 个 `[reg+0x348]` 指令但没能区分哪些是真正的 `ACTUAL_PLAYER+0x348`（64-bit PPM 位掩码）消费点、哪些只是无关类的 vtable/字段偏移；也没能解码 `0x04F1BD50` 的 40 条 `(mask_a, mask_b)` 表与各 PPM 编号的精确映射。
1. **12,815 新鲜实机球员 64-bit PPM 完整普查**：
   - 统计全部 64 个 bit 的活跃人数、64×64 二元共现矩阵、与旧 T37（32,886 人存档）交叉比对（核验 bit 12/13、14/15 及全部 40 条 `0x04F1BD50` pair 在新存档中的交集计数与反例）。
2. **在 `game_plugin.dll` 中精确过滤出真正的 PPM 消费点（剔除 vtable / 无关对象）**：
   - 对 64-bit `bt`/`test`/`and` 指令读取 `[reg+0x348]`（或通过已知 `player` getter 调用）做指令形态与上下文模式过滤（区分 `call qword ptr [rax+0x348]` 虚函数调用 vs 数据加载 `mov reg, [reg+0x348]` + bitmask 测试！）。
   - 对筛选出的真正 PPM 数据消费函数按模块/调用上下文分类（传球/射门/盘带/跑位/防守/定位球/门将/训练学习 `0x03E2C270`/遗忘 `0x03E2C390`），还原 `0x01659FA0` 附近读取 `0x04F1BD50` 40 条表的精确循环与 PRNG 分支语义！
   - 结合 `legacy_mirror\fm27db\reports\fm27_field_dictionary.json` / 枚举表尽量补齐 bit 0..63 到官方 PPM 英文/中文名称的可证实映射（未证实的诚实标 `UNCONFIRMED`）。
3. **交付**：`REPORT.md`、`ppm_64_consumers_and_matrix.json`、`reimpl_ppm_v2.py`、`verify_w1_07.py`、`verification.json`。
"""
    ),
    "w1_08_medical_roi_closure": (
        "W1-08：医疗/运动科学 ROI、全库职员效率实测与伤病日更新链闭合",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_08_medical_roi_closure\`

## 任务目标（攻克旧 `t37_medical_roi_closure` 4/6 FAIL）
旧 T37 已经拿到了 `0x2F1F1A0` → `0x2F36F40` / `0x11D7AC0` / `0x11D8150` 的部分算术，但完全缺少实机职员/球员/伤病数据验证，也未追穿 `0x2F379D0`、`0x2F37C10`、`0x305E560`、`0x305EE10` 和伤病触发/复发/恢复完整链。
1. **深度追穿医疗与伤病原生函数链（`game_plugin.dll` 本地反汇编）**：
   - 完整拆解 `0x2F1F1A0`（daily injury update）、`0x2F36F40`（staff/player injury factor）、`0x2F379D0`、`0x2F37C10`、`0x305E560` / `0x305EE10`（packed-date 恢复日期运算）以及 `0x11D7AC0`（队医选择器）与 `0x11D8150`（运动科学选择器）。
   - 重点查清：队医 `physio (+0x30)`、运动科学家 `sports_science (+0x31)`、`people_management (+0x2E)`、职员 `CA (+0xDA)` 与球员 `Injury Proneness` / `Natural Fitness` / 负荷/设施在机器码中各自进入哪个公式（新伤概率 vs 严重度 vs 恢复天数 vs 复发）。
2. **基于本波新鲜实机样本（3,000 职员 + 12,815 球员 + `injuries_pool_live.json`）做大样本量化实证**：
   - 用 `staff_live_3000.json` 实测全部 3,000 名职员的 `0x2F36F40` 队医效率得分与 `0x2F37911` 局部系数分布，量化“20 队医 vs 10 队医”、“满 CA 队医 vs 低 CA 队医”的实际数值差异。
   - 检查 `players_sample.bin` 中伤病指针与 `injuries_pool_live.json` 的活跃伤病池统计。
   - 给出 Wave 3 跨日动态实测伤病率/恢复天数的精确 Hook/写断点配方。
3. **交付**：`REPORT.md`、`medical_injury_chain.json`、`reimpl_medical_v2.py`、`verify_w1_08.py`、`verification.json`。
"""
    ),
    "w1_09_consistency_weakfoot_closure": (
        "W1-09：原生 Oracle 100% 校验弱脚/多位置 CA 模型 + Consistency/大赛发挥链深挖",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_09_consistency_weakfoot_closure\`

## 任务目标（攻克旧 `t37_weakfoot_retraining_growth` 5/7 FAIL + `t37_consistency_important_matches`）
1. **用本波真实原生引擎 Oracle 100% 核验弱脚 & 多位置 CA 成本模型**：
   - 你手上有本波从实机 `game_plugin.dll` 直接调用 **`0x017590D0`（205 组弱脚/单属性/多位置扫频真值）** 与 **`0x0175C030`（234 组位置槽惩罚真值）** 拿到的原生数据（`native_oracles_wave1.json`）+ 12,815 名新鲜实机球员数据（`players_corpus_all.json`）！
   - 注意先检查 `0x017590D0` 在 `native_oracles_wave1.json` 中的输出值（结合反汇编核对 `person69` 布局与返回类型，如实汇报任何 ABI 发现），把 `0x0175C030` 234 组原生输出与旧 Python 复现做到 **100.0% 精确逐项匹配（234/234）**，并量化全库 12,815 球员弱脚、双足、多位置及身高（`+0x22E`）分布。
2. **深挖 Consistency (`+0x18B`) / Important Matches (`+0x18E`) / Pressure (`+0x2FB`) 调用链**：
   - 在 `game_plugin.dll` 中追穿 `0x2550CE0` → 上游 `0x2520E40` / `0x2561CB0`（再追 2–3 层 caller，查清它到底属于球探评估、比赛初始化还是 AI 排阵！）以及 `0x344E820` 与其他读取 `+0x18B` / `+0x18E` / `+0x2FB` 的真正消费者！
   - 追查位置重训（`PLAYER_TRAINING_NEW_POSITION_ACTION` 与 `Versatility +0x190`）在训练日 tick 中的真实写入候选函数，为 Wave 3 硬件写断点（监控 `pos15` 与 `height +0x22E`）提供精确目标地址清单！
3. **交付**：`REPORT.md`、`oracle_and_consistency_audit.json`、`reimpl_weakfoot_consistency_v2.py`、`verify_w1_09.py`、`verification.json`。
"""
    ),
    "w1_10_db_live_schema_unification": (
        "W1-10：`fm27-db` 静态词典 ↔ `fm27game` 实机内存偏移统一映射台账（含 FM24 差异桥）",
        r"""## 专属输出目录
`<fm-dynamic>\wave1\w1_10_db_live_schema_unification\`

## 任务目标（打通旧 `fm27-db`、`fm27game` 与未来 Wave 4 `FM24` 的数据底座）
旧项目最大痛点之一是：`fm27-db` 的 12,930 个 wire 字段 / 4CC 码与 `fm27game` 运行期内存偏移完全脱节，且 `fm27-db` 里的 `EXT1-EXT3`、`W6`、`fm27game_import` 各自为政、互不对齐。
1. **构建唯一统一映射总表（`UNIFIED_SCHEMA_ATLAS.json`）**：
   - 以 `legacy_mirror\fm27db\reports\fm27_field_dictionary.json`、`ext1_people_l3_schema.json`、`ext3_master_l3_schema_v2.json`、`fm27_vs_fm24_atlas.json` 为静态权威源；
   - 以本波新鲜实机抓取的 `players_corpus_all.json`（12,815 人）、`clubs_corpus_5000.json`（5,000 俱乐部）、`staff_live_3000.json`（3,000 职员）、`live_snapshot\players_sample.bin`（含合同）、`managers_and_pools_meta.json` 及 `fm27game` 各轨道实机偏移为动态权威源；
   - 对核心 5 大实体（**`ACTUAL_PLAYER`**, **`STAFF/NON_PLAYER`**, **`CLUB`**, **`CONTRACT`**, **`CLUB_FINANCE`**）逐字段打通：`field_name_en`, `field_name_zh`, `fourcc`, `db_wire_type`, `live_mem_offset`, `live_c_type`, `verified_on_wave1_n`, `value_range_observed`, `fm24_vs_fm27_delta`, `evidence_level`。
2. **实机值域自检与异常排查**：
   - 在本波 12,815 球员 + 5,000 俱乐部 + 3,000 职员上跑全量字段值域校验（例如检查 `CA ∈ [0,200]`、`PA ∈ [-10,200]`、`pos15 ∈ [1,20]`、`attrs54 ∈ [1,100]`、`rep ∈ [0,10000]`、`staff JPA/JPP/physio` 分布、`height` 范围），标记任何越界或偏移漂移（尤其是 `shift=0xF8` 的 player-coach 混合对象！）。
3. **为 Wave 4（FM24 动态对比）产出《FM24 vs FM27 关键逻辑字段变更清单》**，聚焦影响比赛/身价/训练/AI 轮换换人（如 `Nrot`/`Nint`）的字段变化。
4. **交付**：`REPORT.md`、`UNIFIED_SCHEMA_ATLAS.json`、`verify_w1_10.py`、`verification.json`。
"""
    ),
}

for wid, (title, body) in TASKS.items():
    content = f"# {title}\n\n{COMMON_HEADER}\n---\n\n{body.strip()}\n"
    p = PROMPT_DIR / f"{wid}.md"
    p.write_text(content, encoding="utf-8")
    print(f"Wrote {p.name} ({len(content)} chars)")
