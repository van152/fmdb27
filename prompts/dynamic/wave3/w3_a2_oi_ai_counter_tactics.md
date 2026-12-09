# W3-A2：OI（针对性指令）& AI 主帅临场反制/换人/轮换逻辑闭环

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
`<fm-dynamic>\wave3\w3_a2_oi_ai_counter_tactics\`

## 核心任务（攻克旧 `t36_deep_oi_and_ai_counter_tactics_truth` & `t37_oi_ai_counter` 2/5 FAIL）
1. **深度追穿 OI（Opposition Instructions：紧逼/铲球强度/贴身盯防/逼向弱脚）原生消费链**：
   - 从 `TACTICS_MANAGER`（`0x586F940`）、`singleton_tactics_manager.bin`、旧 T36/T37 定位的 OI RTTI/advice 类出发，在 `game_plugin.dll` 追踪 OI bitflags/enum 在比赛引擎 `0x4700000–0x4980000` 及 `0x340000–0x360000` 区的真实读取点与浮点乘数！
   - 特别查清“逼向弱脚（Show onto weaker foot）”和“凶狠铲球（Tackle harder）”到底改了哪些真实参数（压迫距离？犯规率乘数？惯用脚传射惩罚？）。
2. **深度追穿 AI 主帅临场反制战术与换人阈值**：
   - 核实“AI 会读玩家战术作弊针对”这一社区传言的机器码真相：定位 AI 赛前/赛中调整心态（Mentality）、阵型、压迫线与临场换人的真实输入（是否只看声望/比分/时间/体能/黄牌/主帅 `Nrot` & `Nint` 属性？）。
   - 结合 `captures/wave1/staff_live_3000.json` 验证 AI 主帅相关属性分布。
3. **交付**：`REPORT.md`、`oi_ai_counter_rva_chain.json`、`reimpl_oi_ai_counter_v2.py`、`verify_w3_a2.py`、`verification.json`。
