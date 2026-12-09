# W1-02：33 个 reimpl 模块 + 原生 CA/RCA Oracle 12,815 实机大回测与纠偏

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
`<fm-dynamic>\wave1\w1_02_reimpl_5000_backtest\`

## 任务目标（彻底攻克旧 `t37_large_sample_backtest_all_reimpl` 2/6 FAIL）
利用本波新鲜实机数据包（`12,815` 名完整实机球员 + `5,000` 俱乐部 + `3,000` 职员 + **2,000 名实机球员直调 `0x017590D0` & `0x0175CC50` 原生 Oracle 结果** + **234 组 `0x0175C030` + 205 组 `0x017590D0` 合成扫频原生真值**）：
1. **先彻底查明 Pass 2 里 `live_players_native_ca_oracle_2000.json` 与 `native_oracles_wave1.json` 中 `0x017590D0` / `0x0175CC50` 返回值编码/参数 ABI 的真相！**
   - 注意：刚才 Pass 2 跑 `0x0175CC50` 时发现 `rax & 0xFFFF` 与 `stored_ca` 差值很大（~31809）！请立刻反汇编 `game_plugin.dll` 中的 `0x017590D0`（函数尾部 `ret` 前 `eax`/`xmm0` 返回什么？参数 `rcx` 是 `player` 还是 `person69`？偏移是 `+0x148` 还是 `+0x150`？）和 `0x0175CC50`，查清真实调用约定与返回值语义（是 float 在 `xmm0`？还是 `person69` 起始偏移差 8 字节？还是第 2 参数 `edx` 传错了？），把真实原理解释清楚并对照 `0x0175C030` 234 组原生真值逐条验证！
2. **对旧 `legacy_mirror\fm27game\tracks\t3*\out\reimpl_*.py`（全部 33 个模块）及 `t29` 公式库做系统实机大样本回测**：
   - 将 33 个模块按“可直接实机 12,815/5,000 样本回测”、“仅静态基元/需赛中或跨日动态数据”、“旧公式存在明显偏差”精确分桶。
   - 对每个可实机回测的模块（CA/RCA 求解器、位置惩罚 `0x0175C030`、财务/预算/俱乐部声望、职员/教练星级、身价旧公式、PPM、弱脚等），在 **全部可用实机样本（最高 12,815 球员 / 5,000 俱乐部 / 3,000 职员）** 上真实运行回测，给出精确的 `N`, `MAE`, `RMSE`, `max_abs_err`, `within_1pct` / `exact_match` 指标。
   - 对误差超标或发现 bug 的模块，直接写出修复后的参考实现 `reimpl_fixed_core.py` 并对比修复前后误差。
3. **交付**：`REPORT.md`、`BACKTEST_MATRIX_LIVE.json`、`reimpl_fixed_core.py`、`verify_w1_02.py`、`verification.json`。
