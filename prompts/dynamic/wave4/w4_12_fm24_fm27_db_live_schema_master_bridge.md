# W4-12｜FM24 ↔ FM27 数据库 (`.dat`/FMF) 与实机内存结构体统一 Schema 总桥接图谱

> **任务编号**：`w4_12_fm24_fm27_db_live_schema_master_bridge`  
> **你的专属独立输出目录**：`<fm-dynamic>\wave4\w4_12_fm24_fm27_db_live_schema_master_bridge`（请将你产出的所有报告、代码、JSON 数据全部写入此目录，禁止修改其他轨道输出目录）

## 核心任务目标
整合全部历史数据库逆向资产（`legacy_mirror\fm24db\reports\`、`legacy_mirror\fm24db\scripts\`、`legacy_mirror\fm27db\`、`wave1\w1_10_db_live_schema_unification\`）以及最新真机动态快照（`captures\wave1\`、`captures\wave2_dynamic\`、`captures\wave4_fm27\`、`captures\wave4_fm24\`），构建**唯一权威、零冲突的 FM24 ↔ FM27 全量 Schema 桥接总图谱**：
1. **静态 `.dat`/FMF 表级桥接**：统一 `client_db.dat` / `server_db.dat` 核心表（player / club / nation / comp / city / stadium / staff / contract）在 FM24 与 FM27 中的表 ID、行步长、zstd 帧与 FMF 偏移、关键字段 4CC 编码与变动清单。
2. **实机内存结构体代际偏移桥接**：统一整理 `ACTUAL_PLAYER`（`0x3C8` 字节，含已纠偏的 `+0x1F4` 9×i8 训练累加器与 `+0x234` 真身价）、`FULL_CONTRACT`（200B，vtable `0x4C5DFB8`）、`CLUB`（`club+0x18 → team+0xA8` 声望路径）、`NON_PLAYER/STAFF`、以及 FM24 `0x262597d`（`+0x1A8→+0x1E8`）vs FM27 `0x1407F20`（`+0x1EC→+0x22C`）的 `+0x40` 偏移演化规律。
3. **机器可读 Schema JSON + 校验脚本**：输出 `fm24_fm27_master_schema.json`、`verify_w4_12.py`、`verification.json` 与 `REPORT.md`，实测用该 Schema 批量解析 FM27 与 FM24 真机 `.bin` 快照全部校验通过！

## 通用工程规范与硬性交付要求
- **工作目录与核心材料（均在本地高速 SSD）**：
  - FM27 主引擎二进制：`<fm-dynamic>\bin\game_plugin.dll`（406,938,072 B，ImageBase `0x180000000`）
  - FM24 主引擎二进制：`<fm-dynamic>\bin\fm24\fm.exe`（491,339,776 B，ImageBase `0x140000000`，`.sdata` 为代码段 `VA 0x1000..0x557F000`，`.idata` 为只读数据段）
  - FM27 真机快照：
    - Wave 1：`<fm-dynamic>\captures\wave1\`（12,815 实机球员含 9,889 合同块、5,000 俱乐部、3,000 职员、19 条 Role Registry、2,000 原生 CA Oracle）
    - Wave 2：`<fm-dynamic>\captures\wave2_dynamic\`（13,316 球员 8天/46天全量快照、8 人内存扰动因果、1,540 次 14×54 CA 矩阵、22 条赛中热 RIP）
    - Wave 4：`<fm-dynamic>\captures\wave4_fm27\`（多里程碑长周期快照 `snap_t0 / snap_t_hook10 / snap_t_jan / snap_t_feb / snap_t_apr` + 实机 inline detour hook `valuation_inline_hooks.json`）
  - FM24 真机动态快照：`<fm-dynamic>\captures\wave4_fm24\`（1,540 次原生 `0x019CA010` 14×54 CA 矩阵、234 次 `0x019CF510` 位置惩罚、205 次弱脚/多位置扫频、实机发现对象池 `t0/t1` 二进制快照、FM24 实机 Active vs Idle 热 RIP）
  - 历史成果：`<fm-dynamic>\wave1\`、`wave2\`、`wave3\`、`SUMMARY_WAVE1_TO_3.md`、`legacy_mirror\fm27game\`、`legacy_mirror\fm27db\`、`legacy_mirror\fm24db\`
  - 本地 Python：`python`（已装 `pefile`, `capstone`, `numpy`, `scipy`, `pandas`）
- **严禁触碰**：禁止分析或触及任何 DRM/Denuvo/反作弊/加壳保护区段（如 FM24 `.arch` 等保护区段），仅分析纯游戏模拟逻辑代码与实机业务数据。
- **诚实与 Fail-Closed 铁律**：
  - 每一条结论必须明确标注证据分级：`[L4-真机动态实锤]` / `[L3-静态反汇编确认]` / `[已证伪旧结论]` / `[待进一步动态验证]`。
  - 严禁编造偏移、公式或测试结果；推翻旧结论必须给出原始字节/反汇编指令/实测分布证据。
- **强制交付物（全部落盘到你专属的独立输出目录）**：
  1. `REPORT.md`：中文深度技术报告（结构清晰、带精确 RVA/汇编证据、公式、量化统计表、旧结论纠偏表）。
  2. 可执行的复现/重实现脚本与自测验证脚本 `verify_*.py`（必须亲自运行通过）。
  3. `verification.json`：由 `verify_*.py` 真实跑出落盘的结构化机器校验结果（含 `all_pass`、样本数、误差/通过率、关键发现摘要）。
  4. 任务收尾前必须检查 `REPORT.md` 和 `verification.json` 均已实际落盘非空后再结束。
