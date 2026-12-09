# W3-A5：动量 / 脚本传言 / PRNG / 主场优势 / QME vs 完整 ME 偏差机器级定案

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
`<fm-dynamic>\wave3\w3_a5_momentum_prng_referee_qme_truth\`

## 核心任务（用机器码 + 实机数据对 FM 社区最具争议的“脚本/动量/QME黑箱”给出权威定案）
1. **动量（Momentum）与“脚本/橡胶带（Rubber-banding）”机器码审计**：
   - 深挖 `0x34B0E0`（旧标注动量处理区）及其调用者/callee（3–5 层）、TLS PRNG（乘数 `0x5851F42D4C957F2D` 等）在比赛引擎与每日模拟中的真实消费方式。
   - 给出明确证据裁决：是否存在“玩家连胜后暗改 AI 属性/强行输球”的代码分支？抑或真实存在的是体能衰减、自满/紧张情绪、主场优势、AI 心态切换与独立 PRNG？
2. **QME（快速比赛演算）vs 完整 ME 偏差核验**：
   - 结合旧 `t28_qme_quick_match_engine_decomp`、`t32_qme_vs_full_me_delta`、`t29_weather_pitch_home_advantage_travel` 与本波 22 条实机赛中热路径 RIP，量化 QME 与完整 ME 在主场优势、战术/CA 权重、体能/伤病消耗、红黄牌上的核心公式差异。
3. **交付**：`REPORT.md`、`momentum_prng_qme_audit.json`、`verify_w3_a5.py`、`verification.json`。
