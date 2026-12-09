# W1-09：原生 Oracle 100% 校验弱脚/多位置 CA 模型 + Consistency/大赛发挥链深挖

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
`<fm-dynamic>\wave1\w1_09_consistency_weakfoot_closure\`

## 任务目标（攻克旧 `t37_weakfoot_retraining_growth` 5/7 FAIL + `t37_consistency_important_matches`）
1. **用本波真实原生引擎 Oracle 100% 核验弱脚 & 多位置 CA 成本模型**：
   - 你手上有本波从实机 `game_plugin.dll` 直接调用 **`0x017590D0`（205 组弱脚/单属性/多位置扫频真值）** 与 **`0x0175C030`（234 组位置槽惩罚真值）** 拿到的原生数据（`native_oracles_wave1.json`）+ 12,815 名新鲜实机球员数据（`players_corpus_all.json`）！
   - 注意先检查 `0x017590D0` 在 `native_oracles_wave1.json` 中的输出值（结合反汇编核对 `person69` 布局与返回类型，如实汇报任何 ABI 发现），把 `0x0175C030` 234 组原生输出与旧 Python 复现做到 **100.0% 精确逐项匹配（234/234）**，并量化全库 12,815 球员弱脚、双足、多位置及身高（`+0x22E`）分布。
2. **深挖 Consistency (`+0x18B`) / Important Matches (`+0x18E`) / Pressure (`+0x2FB`) 调用链**：
   - 在 `game_plugin.dll` 中追穿 `0x2550CE0` → 上游 `0x2520E40` / `0x2561CB0`（再追 2–3 层 caller，查清它到底属于球探评估、比赛初始化还是 AI 排阵！）以及 `0x344E820` 与其他读取 `+0x18B` / `+0x18E` / `+0x2FB` 的真正消费者！
   - 追查位置重训（`PLAYER_TRAINING_NEW_POSITION_ACTION` 与 `Versatility +0x190`）在训练日 tick 中的真实写入候选函数，为 Wave 3 硬件写断点（监控 `pos15` 与 `height +0x22E`）提供精确目标地址清单！
3. **交付**：`REPORT.md`、`oracle_and_consistency_audit.json`、`reimpl_weakfoot_consistency_v2.py`、`verify_w1_09.py`、`verification.json`。
