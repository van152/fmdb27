# W5-12｜FM24 ↔ FM27 核心 8 表 4CC 数据库 Schema 与内存布局完整桥接

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_12_fm24_fm27_db_8tables_4cc_master_bridge`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_12.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
彻底补齐 `W4-12`（`PASS_EVIDENCE_BOUNDED`）的缺口，构建可机器校验的 **FM24 ↔ FM27 核心 8 表 4CC 数据库与内存字段完整桥接总表**。
输入材料：
- `bin\fm24\fm.exe` 与 `bin\game_plugin.dll`（静态反序列化器/4CC 标签解析表）
- `legacy_mirror\fm24db\` 与 `legacy_mirror\fm27db\`
- `captures\wave1\`、`captures\wave4_fm24\` 与 `wave4\w4_12_fm24_fm27_db_live_schema_master_bridge\`、`wave4\w4_04_fm24_live_ca_valuation_struct_vs_fm27\`
请完成：
1. **覆盖核心 8 表**：`Player`（球员）、`Club`（俱乐部）、`Non-Player/Staff`（职员）、`Nation`（国家）、`Competition`（赛事）、`Team`（球队）、`Stadium/City`（球场/城市）、`Contract/History`（合同与履历）。
2. **提取并对齐 4CC/字段 ID、字节类型、结构体内存偏移（FM24 vs FM27）及偏移差值**：重点列出新增字段、删除字段、宽度变化字段与重排字段（如已知 `ACTUAL_PLAYER` 中 CA/PA/身价 `+0x64`、`pos15+attrs54` `-0xB8`、训练类 `11→9`）。
3. **1,000+ 样本交叉验证**：用本地快照与 DB 镜像对桥接表做至少 1,000 条记录的解析一致率校验（零错/注明边界）。
4. **交付**：`fm24_fm27_8tables_bridge.json`、`verify_w5_12.py`、`verification.json` 与 `REPORT.md`。

## 通用工程规范与硬性交付要求
- **工作目录与核心材料（均在本地高速 SSD）**：
  - FM27 主引擎二进制：`<fm-dynamic>\bin\game_plugin.dll`（406,938,072 B，ImageBase `0x180000000`，SHA-256 `4781439443abfb4b8197de03f1bed5b76063c862d014cfe01c5f54d83c9875ee`）
  - FM24 主引擎二进制：`<fm-dynamic>\bin\fm24\fm.exe`（491,339,776 B，ImageBase `0x140000000`，`.sdata` 代码段 `VA 0x1000..0x557F000`，SHA-256 `e1059eee82fa7832188831521a3fa633ec3260dd98d03da48b16661147e3ab48`）
  - 权威真值表（所有已知地址/偏移/证伪项唯一仲裁，动手前请先快速查阅）：`<fm-dynamic>\docs\TRUTH_TABLE.md`
  - FM27 真机快照（均以实盘文件名为准）：
    - Wave 1：`<fm-dynamic>\captures\wave1\`（12,815 实机球员含 9,889 合同、5,000 俱乐部、3,000 职员、19 条 Role Registry、2,000 原生 CA Oracle）
    - Wave 2：`<fm-dynamic>\captures\wave2_dynamic\`（`clean_snap_t0 / t1 / t30` 8天/46天全量快照、8 人内存扰动、1,540 次 14×54 CA 矩阵、赛中热 RIP）
    - Wave 4：`<fm-dynamic>\captures\wave4_fm27\`（`snap_t0 / snap_t_hook10 / snap_t_d243` 跨夏窗 33 天快照 + `valuation_inline_hooks.json`）
  - FM24 真机快照：`<fm-dynamic>\captures\wave4_fm24\`（1,540 次 `0x019CA010` CA 矩阵、234 次 `0x019CF510` 位置惩罚、205 次弱脚扫频、`fm24_pool{0,1,2}_t{0,1}.{bin,json}`、Active vs Idle 热 RIP）
  - 历史成果与镜像：`<fm-dynamic>\wave1\`..`wave4\`、`SUMMARY_WAVE1_TO_3.md`、`SUMMARY_WAVE4_FM27_FM24.md`、`legacy_mirror\`
- **Python 环境陷阱**：必须使用 **`py -3.14`**（已装 `pefile`, `capstone`, `numpy`, `scipy`, `pandas`）；裸 `python` 是 3.13 且缺科学计算包！
- **严禁触碰**：禁止分析或触及任何 DRM/Denuvo/反作弊/加壳保护区段（如 FM24 `.arch` 等），仅分析纯游戏模拟逻辑与业务数据。
- **输出控制**：单次命令输出严禁超过 200 KB（大反汇编/扫描结果请先写入本轨 `out/` 目录再读摘要），避免撑爆上下文。
- **诚实与 Fail-Closed 铁律**：
  - 每条结论必须标注证据分级：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
  - 地址一律写 RVA 并注明 ImageBase；偏移写 `+0xNN`；量化结论必须给样本量与误差分布，严禁编造。
- **强制交付物（全部落盘到你专属的独立输出目录，禁止跨轨修改其他目录）**：
  1. `REPORT.md`：中文深度技术报告（含结论摘要、基线与方法、RVA+反汇编/原始字节证据、可执行公式、量化验证、旧结论纠偏、未闭合项与复现命令）。
  2. 可执行的分析/重实现脚本与自测脚本 `verify_<track_id>.py`（必须用 `py -3.14` 亲自跑通）。
  3. `verification.json`：由 `verify_<track_id>.py` 真实运行落盘，必须包含统一字段：
     `all_pass`, `artifact_verification_pass`, `exact_engine_closed`, `samples`, `checks`, `scope`, `binary`。
  4. 收尾前检查 `REPORT.md` 与 `verification.json` 均已落盘非空后再结束。
