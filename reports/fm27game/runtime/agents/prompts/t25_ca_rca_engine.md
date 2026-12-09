# 任务：FM27 原生引擎 CA / PA / RCA 精确计算公式与位置权重表逆向（动静双闭环）

## 目标
在 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085，`SizeOfImage=0x1849A000`，`406,938,072 B`）中，结合当前运行中的 `fm.exe`（PID 2436，`base=0x7FF9BBE50000`，已加载存档，32,881 名实机球员），彻底挖出 FM27 引擎的 **CA / PA / RCA（Recommended Current Ability）精确原始计算逻辑**：
1. 定位引擎中计算球员 RCA / CA 权重的核心函数 RVA 链（从 `.xtext` 反汇编给出精确机器码/伪代码）。
2. 提取引擎内部真实的位置权重表（GK / DC / DL / DR / WBL / WBR / DM / MC / ML / MR / AMC / AML / AMR / ST 对 54 项属性的权重）、左右脚权重、位置熟练度权重、以及最终归一化/取整/上限公式。
3. **动态实机真值验证**：编写 Python 脚本，通过只读内存读取 `fm.exe` 中至少 2,000 名实机球员（覆盖各位置、门将/非门将、不同年龄与双脚）的 54 项属性 + 位置熟练度 + 左右脚 + 实机 CA/PA，用你从引擎中挖出的原始公式做复算，报告精确误差分布（MAE / RMSE / 最大误差 / 0 误差比例）。
4. 顺带查明 CA 与星级（Star Rating）、能力换算及潜在能力上限（PA clamp / -1..-10 映射）的原生逻辑。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`（支持 `rtti`, `vtable`, `vtable-name`, `disasm`, `xref-call`, `xref-data`, `pdata`, `read-f32`）
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`（支持 `read-rva`, `read-va`, `probe-vtable`）
- 实机基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\`（含 `meta.json`, `players_sample.json/bin`, `pools_live.json`）
- 已有实机只读播放器解码器：`<work-root>\fmrte\fmrte2.0\backend\` 与 `<work-root>\fmrte\fmrte2.0\profiles\fm27\steam-26797085.toml`、`layout.toml`（可直接复用其只读读取球员 54 属性 / 位置 / CA / PA 的逻辑！）
- 已有静态前序参考：`<fm27game>\tracks\t21d_ca_pa\out\REPORT.md`、`<fm27game>\tracks\t21b_attr_space\out\REPORT.md`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁做 GB 级全内存 Dump。
- 所有对 `fm.exe` 的读取仅限只读 `Win32ProcessMemory(pid, read_only=True)` 或调用 `t25_live_broker.py`。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_ca_rca_engine\out\`
必须产出：
1. `REPORT.md`：完整技术报告（含定位到的核心函数 RVA、完整伪代码/数学公式、提取出的真实权重表、实机 2000+ 球员复算误差统计、已实证 vs 未实证边界）。
2. `weights_extracted.json`：从 `game_plugin.dll` 提取的原始权重表与常量。
3. `verify_rca_live.py`：可一键复现的实机只读验证脚本，并运行保存结果到 `verify_result.json`。
4. `DONE.md`：简明交付摘要。
