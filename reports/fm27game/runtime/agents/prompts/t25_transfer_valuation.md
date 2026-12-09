# 任务：FM27 原生引擎转会、身价估值、租借与合同条款全量原始逻辑逆向

## 目标
针对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）及运行中的 `fm.exe`（PID 2436，`base=0x7FF9BBE50000`），挖透 **转会系统、球员身价估值（Transfer Value / Asking Price）、租借与合同条款引擎** 的原始逻辑：
1. **全量 `clause kind` 枚举与条件语义解码**：通过 `FULL_CONTRACT` / `LOAN_CONTRACT` / `CONTRACT_CLAUSE` 相关 RTTI 虚表和 `.xtext` 字符串/switch 表，还原全部合同条款类型（`kind`）与条件（`condition`）枚举名及含义，并用 `fm.exe` 中 30,000+ 份实机合同的真实条款数据进行全覆盖统计验证（0 未知高频枚举）。
2. **球员身价估值（Transfer Value / Asking Price）原始算法**：定位引擎计算球员转会身价的核心函数 RVA，还原其输入因子（CA/PA、年龄、剩余合同年限、声望、联赛系数、位置、国籍等）与伪代码公式，并用实机 1,000+ 球员的实机身价做交叉验证。
3. **引擎官方转会与租借变更协议**：从 `TRANSFER_MANAGER`、`MOVE_TO_OTHER_TEAM_ACTION*`、`MOVE_TO_MY_TEAM_ACTION*`、`LOAN_*` 等 RTTI 虚表切入，完整梳理引擎执行一次安全转会/租借时实际修改的所有对象池、向量、注册表、历史记录与通知链。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`
- 实机基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\`
- 已有前序参考：`<work-root>\fmrte\fmrte2.0\research\pools_transfer\fm27_object_pools.json`、`<work-root>\fmrte\fmrte2.0\research\pools_transfer\report.md`、`<work-root>\fmrte\fmrte2.0\research\re_official_editor_report.md`、`<work-root>\fmrte\fmrte2.0\profiles\fm27\layout.toml`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁 GB 级全内存 Dump。
- 只读读取请通过 `t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_transfer_valuation\out\`
必须产出：
1. `REPORT.md`：完整技术报告（含条款枚举全表、身价计算函数 RVA 与公式、官方转会/租借状态机调用图、实机验证统计）。
2. `clause_kinds.json`：完整 `clause kind` / `condition` 枚举映射与实机频次统计。
3. `verify_transfer_live.py` + `verify_result.json`：实机只读验证脚本与结果。
4. `DONE.md`：简明交付摘要。
