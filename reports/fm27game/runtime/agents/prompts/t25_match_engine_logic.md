# 任务：FM27 原生比赛引擎核心逻辑、战术熟练度、评分/体能/xG 与 .jsb 参数联动逆向

## 目标
针对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）及运行中的 `fm.exe`（PID 2436，`base=0x7FF9BBE50000`），深挖 **比赛引擎核心计算与战术系统原始逻辑**：
1. **实机 `TACTICS_MANAGER` 与球员战术熟练度（Tactical Understanding）解码**：
   - 从实机 `TACTICS_MANAGER` 单例（全局 RVA `0x586F940`，实机 ptr `0xb0cfa66f90`，vtable `0x50369f8`）及球员 `+0x100` 候选熟练度指针切入，结合 RTTI 虚表和实机只读内存，完整解析双阶段战术（IP/OOP）内存对象结构与各维度战术熟练度数值存储。
2. **`.jsb` 比赛权重表 → `.xtext` 消费函数精准映射**：
   - 你们 T01/T02 已经解出了 `simatch.fmf` 里的 18 张核心比赛/评分/动量/OOP `.jsb` 权重表和 198 个 xG 模型。
   - 在 `game_plugin.dll` 中通过字符串 xref 与 `MATCH_*` RTTI 虚表，定位真正消费这些参数表的原生 C++ 函数 RVA，还原：**比赛评分（Match Rating）公式、xG 计算入口、体能/疲劳消耗公式、动量（Momentum）与士气对比赛表现的修正公式**。
3. **比赛引擎核心对象与主循环架构**：梳理 `MATCH_ENGINE` / `MATCH_SIMULATOR` / `MATCH_PLAYER` / `MATCH_TEAM` 等核心 RTTI 类及其虚表入口，为下一波深挖比赛 AI 决策树铺平精确坐标。

## 原始材料与工具路径
- 目标 DLL：`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`
- 静态+RTTI+Xref 工具：`py -V:3.12 -B <fm27game>\scripts\t25_re_toolkit.py`
- 静态 RTTI 全量表：`<fm27game>\runtime\live_t25\rtti_all.txt`
- 安全单通道实机 Broker：`py -V:3.12 -B <fm27game>\scripts\t25_live_broker.py`
- 实机基线快照：`<fm27game>\runtime\live_t25\snapshot_t0\`（含 `singleton_tactics_manager.bin`, `players_sample.json/bin`）
- 已有前序参考：`<fm27game>\tracks\t01_jsb_core\out\REPORT.md`、`<fm27game>\tracks\t02_physics_tactics_xg\out\REPORT.md`、`<work-root>\fmrte\fmrte2.0\profiles\fm27\layout.toml`

## 安全红线（防死机）
- 严禁向 `fm.exe` 附加调试器、下断点、挂起线程或写入内存；严禁 GB 级全内存 Dump。
- 只读读取请通过 `t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`。

## 独立输出目录（所有产物写入此目录）
`<fm27game>\tracks\t25_match_engine_logic\out\`
必须产出：
1. `REPORT.md`：完整技术报告（含 `TACTICS_MANAGER` 与熟练度布局、评分/xG/体能/动量原生函数 RVA 与伪代码、比赛核心类虚表地图）。
2. `match_engine_map.json`：核心类、vtable、关键函数 RVA 与 `.jsb` 参数绑定表。
3. `verify_tactics_live.py` + `verify_result.json`：实机只读验证脚本与结果。
4. `DONE.md`：简明交付摘要。
