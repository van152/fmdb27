# Track T29-04: FM27 天气系统、球场草皮状况/尺寸、主场优势与客场旅途疲劳原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）、磁盘 `simatch.fmf` 参数与实机只读内存（`fm.exe` PID 2436）**，深入挖出 FM27 外部比赛环境因子的原始游戏逻辑：

## 核心任务清单
1. **天气系统（Weather: Wind / Rain / Snow / Temperature / Humidity / Season Climate）**：
   - 从 `rtti_all.txt` 与 `active_pools_enriched.json` 定位 `WEATHER`、`CLIMATE`、`PITCH_CONDITION`、`PITCH_TYPE` 相关类、vtable 与活跃对象池。
   - 反汇编天气生成或天气对比赛引擎（球速/传球误差/体力消耗/高空球/滑铲）的影响函数 RVA 与常量。
2. **球场尺寸（Pitch Length / Width）与草皮状况（Pitch Condition / Turf Type）**：
   - 结合前序 `t27_stadium_attendance_ticket_broadcast` 已证实的 `db::STADIUM` 池（`0x587B760`, 18,396 球场 × 192B，`capacity=0x7C`），在实机 PID 2436 上抽样 500+ 座球场解码 `pitch_length`、`pitch_width`、`pitch_condition`、`pitch_type`（草皮/人工草皮/混合草皮）等字段偏移与值域分布！
3. **主场优势（Home Advantage）与旅途距离/海拔（Altitude / Travel Fatigue）**：
   - 搜索 `HOME_ADVANTAGE`、`ALTITUDE`、`TRAVEL`、`CROWD`、`ATMOSPHERE` 相关 RTTI/字符串/函数，定位主场加成或高海拔体能消耗惩罚的真实函数 RVA 与常量。
4. **实机只读验证脚本**：
   - 编写 `verify_weather_pitch_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读验证 `STADIUM` 池 500+ 球场的尺寸/草皮字段分布、天气/气候池与反汇编常量字节，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump，**严禁**全 `.text` 反汇编以防爆内存（只用 `t25_re_toolkit.py` 定点反汇编目标函数！）。实机仅限只读通道（PID 2436 正在运行）。
2. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t29_weather_pitch_home_advantage_travel\out\`）
1. `REPORT.md`
2. `weather_pitch_catalog.json`
3. `verify_weather_pitch_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
