# W1-01：全量旧资产清洗 & 唯一权威真值台账重建

# 任务总则（FM27 动态逆向闭环与旧数据重构 · Wave 1）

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

---

## 专属输出目录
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
