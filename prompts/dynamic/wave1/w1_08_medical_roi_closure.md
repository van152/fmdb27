# W1-08：医疗/运动科学 ROI、全库职员效率实测与伤病日更新链闭合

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
