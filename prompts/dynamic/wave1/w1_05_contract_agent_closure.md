# W1-05：合同对象体解码、条款向量 & 经纪人谈判逻辑动态核验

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
`<fm-dynamic>\wave1\w1_05_contract_agent_closure\`

## 任务目标（攻克旧 `t26_contract_agent_negotiation` + `t37_contract_negotiation_fix` 2/4 FAIL）
旧 T26/T37 卡在“拿不到实机合同样本 + 基址错位 + Linux 环境无法回测”。本波新鲜抓包已经把 **上万份真实实机合同二进制直接抓进了 `live_snapshot\players_sample.bin`（每条在 `players_sample.json` 中带 `contract_ptr`, `contract_bin_offset`, `contract_bin_size`）**，并且抓到了新鲜模块基址下的 `contracts_pool_live.json` / `agents_pool_live.json` 和 `managers_and_pools_meta.json`！
1. **全量实机合同对象（N > 5,000）字段级解码与核验**：
   - 从 `players_sample.bin` 按 `contract_bin_offset/size` 解析全部非空合同：精确核验工资（周薪/年薪单位与偏移）、起止日期、奖金/解约金/条款向量 `+0x68`（逐字节解码条款 kind 枚举分布，验证/修正 T29 的 28 种条款表！）、球队角色/承诺字段。
   - 修复旧 T26 `AGENT_MANAGER` / `CONTRACT_MANAGER` 基址与 pool header 解析（结合 `contracts_pool_live.json` 与 `agents_pool_live.json`）。
2. **深度反汇编 `0x24136A0`、`0x2413CA0`、`0xDBB790`、`0x1AD84E0`、`0x1AD8BE0`、`0x1D53250` 及其下游 3–5 层 callee**：
   - 追踪工资要求计算、1.1x 续约乘数触发条件（`r8b` 来源）、`30,000,000` 上限分支、经纪人耐心/佣金字段、以及报价接受/拒绝判定链。
   - 在实机 5,000+ 合同样本上做实证回归（工资 vs CA/声望/年龄/联赛，条款出现率与金额分布），产出 `reimpl_contract_negotiation_v2.py`。
   - 对必须靠真实谈判事件触发 Hook 才能观测的交互状态机，给出精确 Wave 3 动态 Hook 配方。
3. **交付**：`REPORT.md`、`contracts_live_decoded_summary.json`、`reimpl_contract_negotiation_v2.py`、`verify_w1_05.py`、`verification.json`。
