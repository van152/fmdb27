# Track T27-04: FM27 Unity IL2CPP（GameAssembly.dll / global-metadata.dat）星级评定、属性隐藏阈值与原生 game_plugin 桥接逆向

你是 FM27 资深逆向工程师。前序 `t26_pa_stars_youth_intake_rating` 已通过严格否定检索证明：`game_plugin.dll` 中不存在星级 UI 显示函数，而 Unity IL2CPP 层存在 `FMStarRatingSettings.cs`、`DebugNationYouthRatingTableReference` 等托管类！

本任务目标：**解析 `<game-root>\Football Manager 27\` 下的 Unity IL2CPP 资产（`GameAssembly.dll`、`fm_Data\il2cpp_data\Metadata\global-metadata.dat`、以及 `<fm27game>` 已有 `t24b_usym_symbols` 符号）并结合实机只读内存（`fm.exe` PID 2436）**，完整挖出 Unity 托管层中的核心游戏逻辑与原生桥接：

## 核心任务清单
1. **解析 `global-metadata.dat`（或 `il2cpp.usym`）定位核心托管类与方法**：
   - 检索 `StarRating` / `FMStarRatingSettings`、`AttributeMasking` / `AttributeThreshold`、`YouthRating`、`PotentialAbility`、`CurrentAbility`、`MatchRating`、`ExpectedGoals` / `xG`、`Morale`、`Condition`、`Sharpness` 相关全部 Type/Method/Field 定义。
2. **还原 `FMStarRatingSettings` 及星级/属性颜色/隐藏阈值常量**：
   - 反汇编 `GameAssembly.dll` 中星级计算/换算方法与属性区间颜色/遮罩方法，提取精确阈值常量与半星/白星/黑星渲染判定逻辑。
3. **梳理 `GameAssembly.dll` ↔ `game_plugin.dll` 桥接清单（Native P/Invoke / Exports）**：
   - 列出 `game_plugin.dll` 导出表以及 `GameAssembly.dll` 调用原生引擎的桥接入口（按业务域分类：数据库/比赛/训练/转会/球探/编辑器/UI）。
4. **实机只读验证脚本**：
   - 编写 `verify_il2cpp_bridge_live.py`（落盘在 `out/` 目录内），在实机 `fm.exe` (PID 2436) 中只读验证 `GameAssembly.dll` 基址与关键代码段/常量字节、`global-metadata.dat` 头部魔数（`0xFAB11BAF`）与解析出的类/方法数量，输出 `verify_result.json`。

## 安全红线与证据纪律
1. **严禁**附加调试器、下断点、挂起线程、写 `fm.exe` 内存、全进程 dump。实机仅限只读通道（PID 2436 正在运行）。
2. 所有 RVA、类/方法名、常量、公式必须来自真实 `global-metadata.dat` / `GameAssembly.dll` 解析与反汇编，禁止猜测。

## 必须产出的文件（全部写入 `<fm27game>\tracks\t27_il2cpp_star_rating_ui_bridge\out\`）
1. `REPORT.md`
2. `il2cpp_bridge_catalog.json`
3. `verify_il2cpp_bridge_live.py`
4. `verify_result.json`
5. `DONE.md`

请自主推进，直到全部 5 个交付物落盘且验证通过。
