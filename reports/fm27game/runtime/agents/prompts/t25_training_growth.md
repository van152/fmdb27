# 任务：FM27 原生引擎训练成长、衰退与潜能兑现原始逻辑逆向（动静双闭环）

## 目标
针对当前版本 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085，`406,938,072 B`）及运行中的 `fm.exe`（PID 2436，`base=0x7FF9BBE50000`），彻底挖出 **训练成长、属性分配、年龄衰退与潜能兑现** 的原始引擎逻辑：
1. 从实机 `TRAINING_MANAGER` 单例（全局 RVA `0x586BEE8`，实机 ptr `0xafd2f6b600`，vtable RVA `0x4e8c678`）及 `t25_live_broker.py` 抓到的 `singleton_training_manager.bin` 切入，解析 `TRAINING_MANAGER` 的全部虚函数表与关键成员偏移。
2. 定位 build 26797085 中的核心训练成长与属性结算函数（注意：前序 T23H 报告中的 `0x01407A80` 是旧版 398MB 的 RVA，必须在当前 406MB build 26797085 中通过字符串/常量/特征码/虚表重新定位并实证！）。
3. 还原完整的训练成长数学模型：62 项训练课程权重表、年龄成长/衰退拐点、职业素养/野心/决心等隐藏人格系数、比赛经验 vs 训练权重、训练设施与教练星级系数、以及 CA 逼近 PA 时的衰减与属性写回机制。
4. 结合实机 `fm.exe` 中 `TRAINING_MANAGER` 和抽样球员的训练状态/历史块（含 `player+0x100` 等区域），验证内存结构布局。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`
- 实机基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\`（含 `singleton_training_manager.bin`, `players_sample.json/bin`, `pools_live.json`）
- 已有前序参考：`<fm27game>\tracks\t21c_training_growth\out\REPORT.md`、`<fm27game>\tracks\t23h_growth_code\out\REPORT.md`、`<fm27game>\tracks\t21_plugin_blackbox\out\training_session_ids.json`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁 GB 级全内存 Dump。
- 只读访问 `fm.exe` 请通过 `t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)` 小块靶向读取。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_training_growth\out\`
必须产出：
1. `REPORT.md`：完整技术报告（含 build 26797085 的真实函数 RVA、完整伪代码/公式、权重表、实机 `TRAINING_MANAGER` 结构体布局验证）。
2. `training_formulas.json`：提取的课程权重表、年龄分段常量、关键函数 RVA 映射。
3. `verify_training.py` + `verify_result.json`：可复现验证脚本与运行结果。
4. `DONE.md`：简明交付摘要。
