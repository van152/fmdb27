# W5-13｜FM27 + FM24 全局 RTTI/Vtable 管理器图谱与 W2-D2 赛中热路径校验补齐

> 专属独立输出目录：`<fm-dynamic>\wave5\w5_13_fm27_fm24_rtti_vtable_me_hotpath_atlas`
> 所有脚本、中间文件、`REPORT.md`、`verify_w5_13.py`、`verification.json` 必须全部写入此目录。

## 核心任务目标
发挥大批量 `.pdata` / Capstone / RTTI 自动化测绘优势，完成两项硬核基础设施交付：
1. **FM27 + FM24 模拟层 RTTI 与 Vtable 全景图谱**：
   - 批量扫描 `bin\game_plugin.dll` 与 `bin\fm24\fm.exe` 中的 MSVC RTTI（`CompleteObjectLocator` / `TypeDescriptor` / `vtable`），筛选出所有核心模拟管理器与业务实体（`db::*`, `simatch::*`, `ACTUAL_PLAYER`, `CLUB`, `CONTRACT`, `TACTICS_*`, `TRAINING_*`, `TRANSFER_*`, `AWARD_*`, `INJURY_*`, `REGENERATION_*`, `BOARD_*`, `COMPETITION_*` 等）；
   - 建立 FM27 ↔ FM24 同名类的 vtable RVA、虚函数槽数量与关键槽位对照索引（输出 JSON 图谱，供后续全仓及 SDK 秒查）。
2. **彻底清理 W2-D2 遗留缺口与热路径校验**：
   - 复用 `captures\wave2_dynamic\rip_active_vs_idle_diff.json`、`captures\wave4_fm24\fm24_rip_active_vs_idle.json` 及 `wave2\w2_d2_match_engine_hotpaths_rip_bp\` 的脚本；
   - 重新核验全部热 RIP（剔除 W4-08 发现的 `.tls$` CFG `0x9805BA5`、`__fastfail` `0x499C4F5` 与 67× 采集伪影），校验 FM27 22 条与 FM24 503 条热路径 `.pdata` 函数边界与语义分类；
   - **同时对齐 `TRUTH_TABLE.md` G 段待办**：核实 FM27 逼向弱脚 `0x496F840` 与 `0x4970419`/`0x4972891` 的 `.pdata` 函数归属。
3. **注意**：所有大表/图谱写 JSON 落盘，不要向 stdout 倾倒超过 200 KB 文本。
4. **交付**：`rtti_vtable_atlas_fm27_fm24.json`、`verify_w5_13.py`、`verification.json` 与 `REPORT.md`。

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
