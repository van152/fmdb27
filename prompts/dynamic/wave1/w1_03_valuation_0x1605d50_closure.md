# W1-03：球员身价引擎 `0x1605D50` 深度反汇编 + 12,815 实机闭环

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
`<fm-dynamic>\wave1\w1_03_valuation_0x1605d50_closure\`

## 任务目标（攻克旧 `t34_valuation` + `t37_valuation_closure` 4/7 FAIL，原 MAE 474 万英镑 / R² 0.20）
结合本地 `game_plugin.dll`（Capstone 深度静态 CFG + callee 追踪）与本波新鲜 **12,815 名实机球员（含 `players_sample.bin` 完整 `0x560` 字节对象 + 关联合同二进制 `contract_bin_offset/size` + 5,000 家俱乐部 `clubs_sample.bin`）**：
1. **深度拆解 `0x1605D50` 及其关键 callee（`0x1639A60` / `0x163A3C0` / `0x163AE40` 及主函数内前 15 个高权重算术/查表块）**：
   - 追踪从 `player` 指针（及 `contract_ptr`、`club_ptr`、`nation/league rep`）读取的**每一个精确偏移**，并与 `players_sample.bin` 实机内存逐一核对字段值域！
   - 彻底搞清为什么旧 T34 公式在高 CA（180+）球员上低估 94%（实际 245M–283M vs 旧预测 13M–16M），以及 `300,000,000` 哨兵值、0 值、租借/合同到期/挂牌/青训球员分别走哪条分支。
   - 还原 `0x1407F89–0x1407FBB` 迟滞更新与主估值之间的完整关系。
2. **基于实机 12,815 球员 + 合同 + 俱乐部数据做严格分层回归与原生公式重建**：
   - 必须从 `players_sample.bin` 与 `players_sample.json` 真实读取年龄/出生日、CA/PA、声望（`+0x25E/+0x260/+0x262`）、合同工资/剩余年限（从 `contract_bin_offset` 解码！）、俱乐部声望（关联 `team_ptr` / `clubs_sample.bin`）、位置等真实字段。
   - 实现 `reimpl_valuation_v2.py` 并在 **全部非哨兵实机球员（N > 5,000）** 上实测 R²、MAE、中位相对误差、<1% / <5% / <10% 命中率，以及按 CA/年龄/声望/合同余期分层的离群诊断。
   - 若仍存在必须通过动态 Hook `0x1605D50` 入参/中间寄存器才能闭合的虚函数或联赛系数表，必须诚实标注并给出 **精确的 Wave 2 动态 Hook/Call 配方（精确 RVA、寄存器、需 dump 的对象偏移）**。
3. **交付**：`REPORT.md`、`valuation_fields_and_branches.json`、`reimpl_valuation_v2.py`、`verify_w1_03.py`、`verification.json`。
