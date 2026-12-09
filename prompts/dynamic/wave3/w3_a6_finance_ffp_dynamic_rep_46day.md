# W3-A6：46 天真机俱乐部与声望动态差分 + 财务/FFP/赞助/董事会信心闭环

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
`<fm-dynamic>\wave3\w3_a6_finance_ffp_dynamic_rep_46day\`

## 核心任务（用本波新鲜 46 天实机俱乐部与球员快照差分，实证闭合财务、赞助与动态声望！）
1. **全量对比 `clean_snap_t0/` (`2026-d210`) → `clean_snap_t1/` (`2026-d218`) → `clean_snap_t30/` (`2026-d256`) 中的 2,000+ 家实机俱乐部原始二进制（`clubs_sample.bin` + `clubs_sample.json`）与 13,316 名球员声望变化**：
   - 精确统计 46 天内哪些俱乐部偏移发生变化（声望 `+0xA8`、财务指针/余额、预算、董事会信心、青训/训练设施等），逐字节做俱乐部对象动态变化直方图！
   - 分析 8 天与 46 天内发生球员声望（`+0x25E/+0x260/+0x262`）变化的全部样本（与 `CA`/`PA`/年龄/出场的关联规律）。
2. **复核并深化旧 T26/T36 财务与声望核心公式**：
   - 在本地 `game_plugin.dll` 交叉验证预算分配 `0x1475350`、赞助结算 `0x143CAA0`、董事会信心 `0x21CBDD0` 以及动态声望/上座率/商业收入公式，区分 `[L4-真机46天实锤]` 与 `[L3-静态反汇编确认]`。
3. **交付**：`REPORT.md`、`finance_rep_46day_diff.json`、`reimpl_finance_rep_v2.py`、`verify_w3_a6.py`、`verification.json`。
