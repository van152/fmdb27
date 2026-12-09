# Track T26-09: FM27 比赛物理参数、定位球（角球/任意球/点球）、球员指令与战术磨合度原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存采样（当前运行中的 `fm.exe` PID 2436）**，深入挖出 FM27 比赛战术与定位球系统的原始游戏逻辑：
1. **球员指令与战术磨合度单件（已标定实机地址）**：
   - `PLAYER_INSTRUCTIONS_MANAGER`: global `0x587C560` (`vt=0x5095750`)
   - `TEAM_BLEND_MANAGER`: global `0x587C548` (`vt=0x5094F48`)
   - `TACTIC_SERVER`: global `0x587C588` (`vt=0x4DFC5E0`)
   - 反汇编它们的虚函数表与核心计算函数，还原**战术熟练度（Tactical Familiarity）增长/衰减公式**与**球员个人指令（Player Instructions）位掩码/冲突规则**。
2. **定位球引擎（Set Pieces: Corner / Free Kick / Penalty / Throw-in）**：
   - 从 `rtti_all.txt` 检索 `SET_PIECE`、`CORNER`、`FREE_KICK`、`PENALTY`、`THROW_IN`、`ROUTINE` 相关类与 vtable，反汇编定位球主罚者评分函数（Penalty/Free Kick/Corner Taker 选择公式）与定位球战术槽位结构。
3. **比赛物理与引擎配置参数（`.jsb` / `simatch` 常量）**：
   - 追踪 `game_plugin.dll` 中加载/解析比赛引擎物理参数（球速、摩擦、传球误差、射门精度、体能消耗速率、天气/场地影响）的字符串 xref 与常量表。
4. **实机只读验证脚本**：
   - 编写 `verify_tactics_setpieces_live.py`（落盘在 `out/` 目录内），只读验证 `PLAYER_INSTRUCTIONS_MANAGER`、`TEAM_BLEND_MANAGER`、`TACTIC_SERVER`、活跃战术/定位球池及反汇编常量表，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（`t25_live_broker.py` 或 `Win32ProcessMemory(pid, read_only=True)`）。
2. 复用 `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`、`active_pools_enriched.json`、`<fm27game>\runtime\live_t25\rtti_all.txt`、`<fm27game>\scripts\t25_re_toolkit.py`。
3. 所有公式、常量、RVA、字段偏移必须有真实反汇编与实机验证证据。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t26_match_physics_jsb_setpieces\out\`）
1. `REPORT.md`
2. `tactics_setpieces_catalog.json`
3. `verify_tactics_setpieces_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
