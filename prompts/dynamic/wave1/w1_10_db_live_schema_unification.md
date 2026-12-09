# W1-10：`fm27-db` 静态词典 ↔ `fm27game` 实机内存偏移统一映射台账（含 FM24 差异桥）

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
