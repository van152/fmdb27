# W3-A3：比赛 4 大对抗数学（传射盘抢）+ 门将 AI + 定位球执行深层闭环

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
