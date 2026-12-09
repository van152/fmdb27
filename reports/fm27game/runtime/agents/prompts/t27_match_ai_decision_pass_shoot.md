# Track T27-05: FM27 比赛引擎场上 AI 决策（传球/射门/盘带/抢断）与属性→赛场表现映射逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，深入挖出 FM27 比赛引擎（`simatch`）中最核心的场上实时模拟逻辑：

## 已有锚点
- 参考：`<fm27game>\tracks\t25_match_engine_logic\out\REPORT.md` 与 `match_engine_map.json`
- 已定位比赛核心类 vtable：`MATCH_PLAYER` (`0x4F9FD08`)、`MATCH_MANAGER` (`0x4F84A98`)、`MATCH_TEAM_SELECTOR` (`0x5202418`)、`GAME_MATCH_PLAYER_STATS` (`0x4E17268`)、`TACTICAL_ROLE` (`0x4C5E6E8`)。

## 核心任务清单
1. **搜索 `simatch` / `MATCH_PLAYER` / `MATCH_ACTION` / `DECISION` / `PASS` / `SHOOT` / `DRIBBLE` / `TACKLE` / `CROSS` / `INTERCEPT` RTTI 类族与虚函数表**：
   - 从 `rtti_all.txt` 梳理比赛引擎决策/动作/事件相关全部类与 vtable，提取核心评分/执行虚函数 RVA。
2. **还原至少 2–3 个核心场上决策或体能消耗函数的真实机器码逻辑**：
   - 例如：射门精度/成功率（Finishing/Composure/Technique/Distance）、传球选择/拦截概率（Passing/Vision/Decisions）、盘带突破（Dribbling/Agility/Acceleration）或比赛内体能（Condition/Stamina）逐帧消耗速率函数，还原真实公式与 `.rdata` 浮点常量。
3. **追踪 `MATCH_PLAYER` 属性缓存布局**：
   - 确认 `MATCH_PLAYER` 如何从 `db::PLAYER` 拷贝/映射属性（0–100 或 1–200 内部标度）到赛场模拟对象，列出已证实字段偏移。
4. **实机只读验证脚本**：
   - 编写 `verify_match_ai_live.py`（落盘在 `out/` 目录内），在实机 `fm.exe` (PID 2436) 上只读核验相关 vtable、常量地址字节、`TACTICAL_ROLE` / `MATCH_COORDINATOR` 单件及静态反汇编特征，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_match_ai_decision_pass_shoot\out\`）
1. `REPORT.md`
2. `match_ai_catalog.json`
3. `verify_match_ai_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
