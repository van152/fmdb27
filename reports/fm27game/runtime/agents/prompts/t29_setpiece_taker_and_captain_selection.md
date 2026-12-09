# Track T29-02: FM27 定位球主罚者评分（点球/任意球/角球/界外球）与队长/副队长适配度算法逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436，32,881 球员）**，完整挖出 FM27 两大经典排阵子引擎的原始计算公式：

## 核心任务清单
1. **定位球主罚者自动排名算法（Set Piece Takers: Penalty / Direct Free Kick / Corner / Long Throw-in）**：
   - 从 `rtti_all.txt` 与字符串检索 `SET_PIECE_TAKER`、`PENALTY_TAKER`、`FREE_KICK_TAKER`、`CORNER_TAKER`、`THROW_IN_TAKER`、`SET_PIECE_ROUTINE` 相关类、vtable 与函数 RVA。
   - 反汇编点球手、任意球手、角球手、界外球手的评分函数，还原精确属性权重（例如：点球是否由 Penalty Taking / Finishing / Composure / Decisions 线性加权？任意球是否由 Free Kick Taking / Technique / Long Shots / Crossing 加权？提取真实 `.rdata` 浮点或整数系数！）。
2. **队长 / 副队长（Captain / Vice-Captain）适配度与更衣室影响公式**：
   - 检索 `CAPTAIN`、`VICE_CAPTAIN`、`TEAM_CAPTAIN`、`LEADERSHIP` 相关 RTTI/字符串/函数，反汇编队长推荐评分函数（Leadership 领导力、Teamwork 团队合作、Determination 决心、Club Tenure 效力年限、更衣室层级 Hierarchy 权重）。
3. **实机只读验证脚本**：
   - 编写 `verify_setpiece_captain_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验相关 vtable、常量表、以及用抽样球队验证还原的定位球手/队长评分排名结果，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存（只用 `t25_re_toolkit.py` 定点反汇编目标函数！）。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、权重、常量、RVA 必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t29_setpiece_taker_and_captain_selection\out\`）
1. `REPORT.md`
2. `setpiece_captain_catalog.json`
3. `verify_setpiece_captain_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
