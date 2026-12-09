# W1-04：战术角色注册表 (`0x587ED58..60`) 与角色适应度公式彻底修复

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
`<fm-dynamic>\wave1\w1_04_role_registry_fix\`

## 任务目标（彻底攻克旧 `t37_role_registry_fix` 0/8 FAIL）
你手上有本波新鲜实机抓取的 `role_registry_live.json` + `role_registry_raw.bin`（19 条完整 `0x58`-byte 原始记录 + 内部全部有效指针的 64 字节解引用 + 邻近全局变量 `0x587ED00..0x587EE00`）以及 `singleton_tactics_manager.bin` + 本地 `game_plugin.dll`！
1. **彻底查清 19 vs 23 vs 539 之谜**：
   - 解析 `role_registry_raw.bin` 19 条 `0x58`-byte 记录的每一个字段（key、指针、浮点、数组长度），对照 `0xF38470` 二分查找和 `0xF38330`（及所有 `xref-call` 上游调用者，追深 3–5 层！）。
   - 搞清楚 `[0x587ED58..0x587ED60]` 到底装的是“位置大类/职责容器（所以只有 19 或 23 条）”还是动态懒加载缓存？真正的全量战术角色/职责属性权重表（539 条或完整 JSB/内存表）究竟存在 `tactics_manager` 还是哪个全局地址/子向量里？
2. **完整还原角色适应度（Role Suitability / Role Rating）原生计算公式**：
   - 在 `game_plugin.dll` 中沿 `0xF38330` / `0xF38470` 的调用者与消费者向下追穿：定位读取“关键属性（Key）/ 次要属性（Preferable）”权重、归一化分母、位置熟练度系数及 `95`（或实际阈值）的真实机器指令！
   - 结合 `players_corpus_all.json`（12,815 名实机球员）验证角色评分计算范围、排序合理性与一致性。
3. **交付**：`REPORT.md`、`role_registry_decoded.json`、`reimpl_role_suitability.py`、`verify_w1_04.py`、`verification.json`。
