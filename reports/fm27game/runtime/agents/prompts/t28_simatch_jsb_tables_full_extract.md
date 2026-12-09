# Track T28-03: FM27 比赛引擎 .jsb 参数表（评分/xG/动量/物理/AI权重）全量提取与实机全局 0x586B5B8 配置池对照

你是 FM27 资深逆向工程师。前序 `t27_match_rating_xg_momentum_true_arith` 已经用严格反汇编证明：FM27 比赛评分、xG 198 模型与比赛动量并非硬编码内联常量，而是由**数据驱动的 `.jsb` / `simatch` 运行时参数表**驱动，且共享全局根指针 **`0x586B5B8`**！

本任务目标：**结合磁盘游戏资产（`<game-root>\Football Manager 27\` 与项目内已有 `<fm27game>` 前序解包/研究产物）+ `game_plugin.dll` 反汇编 + 实机只读内存（`fm.exe` PID 2436）**，彻底摸清 FM27 比赛引擎的数据驱动参数表与全局 `0x586B5B8` 配置树！

## 核心任务清单
1. **定位并全量清点 FM27 比赛引擎 `.jsb` / `simatch` 配置文件与权重表**：
   - 检查 `<game-root>\Football Manager 27\` 与 `<fm27game>\` 下所有已存在的 `.jsb` / `player_ratings_data` / `momentum_weightings_data` / `xg` / `physics` / `simatch` 参数表（如打包在 `.fmf` 中则读取对应元数据或复用已有解包结果）。
   - 提取并结构化导出核心数值表：
     a) **`player_ratings_data`**：基础分、进球/助攻/关键传球/射正/抢断/拦截/失误/乌龙/红黄牌等各事件加减分与位置倍率；
     b) **`momentum_weightings_data`**：动量事件权重、衰减速率与上下限；
     c) **`xG` 参数表**：射门距离/角度/身体部位/防守压力/门将位置系数；
     d) **物理与体力参数**：球速/摩擦/传球误差/冲刺体能消耗等核心物理常量。
2. **解析全局根指针 `0x586B5B8`（被 `MATCH_MOMENTUM_MANAGER` / `MATCH_OOP_SCORING_PROVIDER` / `MATCH_WEIGHTS_PROVIDER` / `BOARD_TAKEOVER_MANAGER` 共同引用！）**：
   - 在实机 PID 2436 只读读取 `0x586B5B8` 指向的对象结构与 vtable，通过 `xref-data 0x586b5b8` 统计引用者并确认它在引擎中的真实角色（例如配置仓库 / 资产注册表 / 内存分配器 / 数据库根）。
3. **实机只读验证脚本**：
   - 编写 `verify_jsb_config_live.py`（落盘在 `out/` 目录内），在实机 PID 2436 上只读核验 `0x586B5B8` 指针、vtable、关键字段以及导出的 `.jsb` 数值表完整性（非空、值域合理），输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有提取的数值表、RVA、结构字段必须来自真实磁盘文件或实机内存读取，禁止编造。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t28_simatch_jsb_tables_full_extract\out\`）
1. `REPORT.md`
2. `jsb_match_tables_catalog.json`
3. `verify_jsb_config_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且实机验证通过。
