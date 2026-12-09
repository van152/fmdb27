# W3-A4：球队谈话 / 发布会 / 更衣室层级 / 75 项承诺违约系数矩阵闭环

# 任务总则（FM27 剩余硬核黑箱全闭环 · Wave 3 · `gpt-6.2-astra:high@CH-A`）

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

---

## 专属输出目录
`<fm-dynamic>\wave3\w3_a4_teamtalk_press_dynamics_promises\`

## 核心任务（攻克旧 `t36_deep_teamtalk_press_interaction_matrix` & `t37_teamtalk_coefficients` 5/7 FAIL）
1. **深度反汇编 `game_plugin.dll` 中的 3 大互动管理器（Team Talk / Press Conference / Player Interaction & Promises）**：
   - 沿旧 T26/T36/T37 定位的 3 大管理器 RTTI、vtable 与核心处理函数向内深挖 3–5 层 callee，提取：
     - 语调（Tone：鼓励/冷静/愤怒/扔水瓶等）× 性格属性（Professionalism / Determination / Pressure / Temperament / Ambition / Controversy）对士气（Morale）与比赛专注度/紧张度的真实查表或权重算术；
     - 赛中/半场/赛后比分情境（领先/平局/落后、实力强弱差）门控分支；
     - 更衣室层级（Team Leader / Highly Influential / Core Social Group）对队内士气传导与承诺（Promises）违约爆发的精确权重与触发阈值。
2. **结合本波 8 日/46 日实机动态差分（`clean_7day_players_diff.json`、`clean_snap_t0/t1/t30`）**：核查实机球员对象中士气/快乐度相关动态变化偏移的值域分布。
3. **交付**：`REPORT.md`、`teamtalk_promises_matrix.json`、`reimpl_teamtalk_dynamics_v2.py`、`verify_w3_a4.py`、`verification.json`。
