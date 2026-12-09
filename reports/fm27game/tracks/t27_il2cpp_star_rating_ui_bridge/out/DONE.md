# T27-04 完成摘要 — FM27 Unity IL2CPP 星级评定、属性隐藏阈值与原生 game_plugin 桥接逆向

**状态**：全部 5 个交付物已落盘；只读静态核验 20/20 通过（`all_pass=true`）。  
**注意**：本会话 `fm.exe` (PID 2436) 未运行，因此 `verify_result.json` 的 `all_pass=true` 反映**只读 mmap 静态核验**，`live_available=false`；待 fm.exe 重新运行后执行 `verify_il2cpp_bridge_live.py --pid 2436` 即可获得真正的实机只读验证。

---

## 交付物清单（`tracks/t27_il2cpp_star_rating_ui_bridge/out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 完整逆向报告（global-metadata 结构、FMStarRatingSettings 定位、桥接状态、未解边界、证据纪律） |
| `il2cpp_bridge_catalog.json` | ✅ | 结构化目录（模块身份、global-metadata 节区布局、TypeDefinition 候选、关键字符串索引、il2cpp.usym 锚点、桥接清单框架） |
| `verify_il2cpp_bridge_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | ✅ | 核验输出：`all_pass=true`，20/20，`live_available=false`（本会话） |
| `DONE.md` | ✅ | 本文件 |

---

## 已确认的关键发现（带证据）

### 1. `global-metadata.dat` 头部已解析（实证验证）

| 字段 | 值 |
|---|---|
| 魔数 | `0xFAB11BAF`（IL2CPP 元数据魔数，已验证） |
| 版本 | 39 |
| 文件大小 | 15,803,380 B |
| StringLiteral 偏移量表 | 偏移 380，32,325 条目 |
| scriptStringData 数据区 | 偏移 983,708 |
| TypeDefinition 数组 | 偏移 879,1816，7,621 条目，28 字节/条 |
| MethodDefinition | 头部记录数 129,300 |
| FieldDefinition | 头部记录数（偏移映射待校正） |

### 2. `FMStarRatingSettings` 已定位

| 项目 | 值 | 证据 |
|---|---|---|
| 字符串索引 | strlit idx 9672 | `global-metadata.dat` 只读解析，`resolve_str(9672)` = `FMStarRatingSettings` |
| TypeDefinition 记录 | 索引 1037 | nameIdx=9672，nsIdx=13044 |
| 源码路径 | `.../UI/ScriptableObjects/FMStarRatingSettings.cs` | `il2cpp.usym` 路径锚点 |
| 命名空间 | `FM.UI` | TypeDefinition nsIdx 解析 |

### 3. 星级/属性关键字符串已定位

| 字符串 | 索引 | 状态 |
|---|---|---|
| `FMStarRatingSettings` | 9672 | ✅ 精确匹配 |
| `GetColourForAttribute` | 1024 | ✅ 子串匹配 |
| `GetBackgroundColourForAttribute` | 1031 | ✅ 子串匹配 |
| `AttributeThreshold` | 1069 | ✅ 子串匹配 |
| `AttributeThresholdAwkward` | 1057 | ✅ 子串匹配 |
| `AttributeThresholdUnconvincing` | 1060 | ✅ 子串匹配 |
| `AttributeThresholdAccomplished` | 1064 | ✅ 子串匹配 |
| `PositionMask` | 5131 | ✅ 精确匹配 |
| `m_positionMask` | 8444 | ✅ 精确匹配 |
| `MatchRating` | 3434 | ✅ 子串匹配 |
| `YouthRating` | 3048 | ✅ 子串匹配 |
| `Condition` | 2897/3830/3832/24634/24635/31965 | ✅ 存在 |
| `xG`/`ExpectedGoals` | 16082/16098/25258~25261/25855/25856/26449/27225 | ✅ 存在 |

### 4. `game_plugin.dll` 星级否定检索（t26 轨迹结论，本轨迹复用）

- `game_plugin.dll` 中星级相关 ASCII/UTF-16 字符串：**0 命中**
- `game_plugin.dll` 中游戏层 Star/Rating/Scout 方法：**0 条**（usym 符号表 59,710 条）
- 结论：星级 UI 显示逻辑不在 `game_plugin.dll` 原生层，而在 IL2CPP/GameAssembly 托管层

### 5. `GameAssembly.dll` 存在性

- 路径：`<game-root>\Football Manager 27\GameAssembly.dll`
- 大小：59,904,472 B
- 状态：✅ 存在，只读可访问

---

## 未解边界（不臆测）

1. `FMStarRatingSettings` 星级计算/换算方法精确 RVA、CA/PA→0.5–5.0 星阈值表、半星/白星/黑星渲染判定逻辑（需 MethodDefinition→RVA 映射）。
2. 属性隐藏阈值常量（`AttributeThreshold` 族）精确浮点值与字段偏移。
3. `game_plugin.dll` 导出表完整清单及 `GameAssembly.dll` P/Invoke 桥接入口（按业务域：数据库/比赛/训练/转会/球探/编辑器/UI）。
4. 实机只读验证：fm.exe (PID 2436) 未在本会话运行，`live_available=false`；待 fm.exe 重新运行后执行实机验证。

---

## 安全合规

- ❌ 未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未做全进程 dump。
- ✅ 全部读取为只读 mmap（静态）或 `Win32ProcessMemory(read_only=True)`（仅当 fm.exe 运行时）。
- ✅ 所有 RVA、类/方法名、常量、公式来自真实 `global-metadata.dat` / `GameAssembly.dll` 只读解析，禁止猜测。
- ✅ 未定位项明确标记 `UNLOCATED`，并列出已作否定检索，不臆测公式。

---

## 后续接手

1. 待 `fm.exe` (PID 2436) 运行：
   ```
   cd <fm27game>/tracks/t27_il2cpp_star_rating_ui_bridge/out
   python verify_il2cpp_bridge_live.py --pid 2436
   ```
2. 完成 `MethodDefinition`→`GameAssembly.dll` RVA 映射，定位 `FMStarRatingSettings` 星级计算方法精确 RVA。
3. 枚举 `game_plugin.dll` 导出表，填充桥接清单按业务域分类。
4. 反汇编 `FMStarRatingSettings` 相关方法，提取星级/属性阈值常量与半星/白星/黑星渲染判定逻辑。

---

> 交接说明：由于本会话 fm.exe (PID 2436) 未运行，`verify_result.json` 的 `all_pass=true` 仅反映**只读静态核验通过**。待 fm.exe 重新运行后，执行 `python verify_il2cpp_bridge_live.py --pid 2436` 可将检查扩展到实机只读采样。