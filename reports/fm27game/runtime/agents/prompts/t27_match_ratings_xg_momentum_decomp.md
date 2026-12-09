# Track T27-01: FM27 比赛评分（Match Rating）、xG 预期进球模型与比赛动量（Momentum）机器码逐行还原

你是 FM27 资深逆向工程师。目标：**直接基于前序 `t25_match_engine_logic` 已精确定位的 3 个比赛引擎核心原生消费位点**，对 `<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`（Steam build 26797085）做逐行 capstone 反汇编，**完整还原 FM27 比赛评分、xG 与动量三大核心算法公式与常量表**，并结合实机 `fm.exe`（PID 2436）做只读交叉验证！

## 已锚定的精确入口（直接从这里开挖！）
- 参考：`<fm27game>\tracks\t25_match_engine_logic\out\REPORT.md` 与 `match_engine_map.json`
1. **比赛球员评分（Match Performance Rating）**：
   - 原生位点：`0x1C5CA0–0x1C60D7`（含 `Calculated performance rating is @0x1C5FD4`）
   - 管理器 vtable：`MATCH_PLAYER_RATINGS_MANAGER` (`0x50E0DA8`)
2. **预期进球（xG）198-model 原生求值函数**：
   - 原生位点：`0x348B00–0x349815`（`xg_map`/`xg_table`）
   - 类 vtable：`XG_SHOT_DATA` (`0x4F94388`)
3. **比赛动量（Match Momentum）权重与衰减公式**：
   - 原生位点：`0x34B0E0–0x34D3F8`（`?momentum_weightings_data @0x34C89F`、`MOMENTUM`、`maximise_tactical_understanding`）
   - 管理器 vtable：`MATCH_MOMENTUM_MANAGER` (`0x4F81D88`)

## 核心任务清单
1. **逐行反汇编评分函数链（`0x1C5CA0` 附近 + `MATCH_PLAYER_RATINGS_MANAGER` 虚函数）**：
   - 还原初始基础分（如 6.5/6.7？）、正负事件加减分公式、位置修正系数、最终 clamp 区间（如 `[1.0, 10.0]`）与舍入规则，提取所有 `.rdata` 浮点常量。
2. **逐行反汇编 xG 求值链（`0x348B00` 附近 + `XG_SHOT_DATA` 虚函数）**：
   - 还原 link function（sigmoid/logistic `1/(1+exp(-z))` 还是缩放查表？）、坐标/角度/距离/防守压力/门将位置特征输入与全局缩放因子 S。
3. **逐行反汇编比赛动量函数链（`0x34B0E0` 附近 + `MATCH_MOMENTUM_MANAGER` 虚函数）**：
   - 还原动量累加、时间衰减、上限/下限以及对场上表现/体能/士气的反馈作用。
4. **实机只读验证脚本**：
   - 编写 `verify_match_formulas_live.py`（落盘在 `out/` 目录内），在实机 `fm.exe` (PID 2436) 上只读验证全部关键浮点常量地址、vtable 指针、以及 Python 移植的评分/xG/动量计算器单元测试，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行！）。
2. 所有公式、系数、常量、RVA 必须逐条对应真实反汇编指令与字节，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_match_ratings_xg_momentum_decomp\out\`）
1. `REPORT.md`
2. `match_formulas_catalog.json`
3. `verify_match_formulas_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机只读验证通过。
