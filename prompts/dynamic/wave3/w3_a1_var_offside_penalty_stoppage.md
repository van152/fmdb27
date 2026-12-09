# W3-A1：VAR 裁决 / 越位几何容差 / 点球概率 / 补时累计语义闭环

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
`<fm-dynamic>\wave3\w3_a1_var_offside_penalty_stoppage\`

## 核心任务（攻克旧 `t32_var_offside_stoppage_time` & `t37_var_offside_closure` 1/6 FAIL）
1. **以旧 `tracks/t32_var_offside_stoppage_time/out/`、`tracks/t37_var_offside_closure/out/`、`tracks/t29_referee_foul_card_var_engine/out/` 与 `rtti_all.txt` 为起点，在本地 `game_plugin.dll` 深挖 4 大模块（追深 3–5 层 callee）**：
   - **VAR 触发与改判链**：定位 VAR review 触发条件（禁区犯规/手球/越位/直红）、改判概率或几何复核判定函数、以及 `simatch` 配置常量引用。
   - **越位几何判定链**：定位越位线坐标比较（防守方倒数第二人 X 坐标 vs 攻方接球者 X 坐标）、是否存在厘米级/浮点容差常量（从 `.rdata` 精确提取 IEEE-754 float 位型！）与传球瞬间帧判定。
   - **点球/禁区犯规判罚与扑救/主罚概率链**：定位禁区边界几何判断、裁判 `0x03195A20` 吹罚分支、点球射门/扑救消费属性（Penalty Taking / Composure / Finishing / GK Reflexes / Anticipation）与随机数掷骰。
   - **伤停补时（Stoppage Time）累计规则**：定位补时秒数/分钟累加事件类型（进球、换人、伤病、VAR、拖延时间）及最低/最高截断。
2. **对照 `rip_active_vs_idle_diff.json`（22 条实机赛中热路径）**：核查是否有热路径直达裁判/事件/越位判定链。
3. **交付**：`REPORT.md`、`var_offside_penalty_stoppage_rvas.json`、`reimpl_var_offside_v2.py`、`verify_w3_a1.py`、`verification.json`。
