# Track T27-08: FM27 更衣室训话（Team Talk）、场边喊话（Shouts）、新闻发布会与媒体/球迷口碑原始逻辑逆向

你是 FM27 资深逆向工程师。目标：**结合静态反汇编（`<game-root>\Football Manager 27\fm_Data\Plugins\x86_64\game_plugin.dll`，Steam build 26797085）与实机只读内存（`fm.exe` PID 2436）**，完整挖出 FM27 互动与情绪激励系统的原始游戏逻辑：
1. **更衣室训话（Team Talk: Pre-match / Half-time / Full-time）与场边喊话（Touchline Shouts）**：
   - 定位 `TEAM_TALK`、`SHOUT`、`TOUCHLINE`、`BODY_LANGUAGE` / `TONE`、`INTERACTION_MANAGER`（已标定全局 `0x586BE58`, `vt=0x4E6D2F0`）、`MORALE_MANAGER`（`0x587C6D8`, `vt=0x4F6CBB8`）相关 RTTI 类族与虚函数。
   - 反汇编训话/喊话对球员士气、专注度、压力、肢体语言反应的影响公式（性格如 Pressure / Temperament / Professionalism / Ambition 与主帅激励 Motivating / 声望如何调制正负反应）。
2. **新闻发布会（Press Conference）与媒体关系（Media / Journalist）**：
   - 定位 `PRESS_CONFERENCE`、`MEDIA`、`JOURNALIST`、`MEDIA_HANDLING` 相关类、单件与活跃对象池，反汇编回答选项对媒体关系、球员士气与董事会/球迷印象的影响函数。
3. **实机只读验证脚本**：
   - 编写 `verify_teamtalk_media_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 `INTERACTION_MANAGER`、`MORALE_MANAGER` 及相关媒体/互动对象池与常量表，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 复用 `<fm27game>\tracks\t25_live_singletons_pools\out\live_singletons.json`、`active_pools_enriched.json`、`<fm27game>\runtime\live_t25\rtti_all.txt`、`<fm27game>\scripts\t25_re_toolkit.py`。
3. 所有公式、常量、RVA、字段偏移必须来自真实反汇编指令与实机核验，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_press_teamtalk_shouts_media\out\`）
1. `REPORT.md`
2. `teamtalk_media_catalog.json`
3. `verify_teamtalk_media_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
