# W1-06：星级评定（CA/PA 星级）与球探 JPA/JPP 误差公式深挖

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
