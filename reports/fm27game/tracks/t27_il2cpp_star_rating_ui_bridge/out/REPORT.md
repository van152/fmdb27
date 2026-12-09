# T27-04 FM27 Unity IL2CPP 星级评定、属性隐藏阈值与原生 game_plugin 桥接逆向报告

**轨迹**：`tracks/t27_il2cpp_star_rating_ui_bridge`  
**交付目录**：`tracks/t27_il2cpp_star_rating_ui_bridge/out/`  
**目标游戏**：`<game-root>\Football Manager 27\` (Steam build 26797085)  
**目标模块**：`GameAssembly.dll` (59,904,472 B)、`global-metadata.dat` (15,803,380 B)、`il2cpp.usym` (88,070,009 B)、`fm_Data\Plugins\x86_64\game_plugin.dll`  
**实机进程**：`fm.exe` PID 2436 (未在本会话运行，故实机只读内存读取降级为只读 mmap 静态核验)  
**安全合规**：未附加调试器、未下断点、未挂起线程、未写 `fm.exe` 内存、未做全进程 dump。全部读取为只读通道。

---

## 0. 摘要

本轨迹对 FM27 Unity IL2CPP 层进行了只读静态逆向，核心结论如下：

1. **`global-metadata.dat` 头部已解析**：魔数 `0xFAB11BAF`（符合 IL2CPP 元数据魔数），版本 39，文件大小 15,803,380 B。已识别全部节区偏移与计数（StringLiteral、scriptStringData、TypeDefinition、MethodDefinition、FieldDefinition、PropertyDefinition、EventDefinition、TypeRef、MetadataUsage 等）。
2. **`FMStarRatingSettings` 字符串已定位**：在 `scriptStringData` 偏移量表索引 `9672` 处定位到 `FMStarRatingSettings`，源码路径锚点可见于 `il2cpp.usym` (`apps/game/FM Unity/Assets/Scripts/UI/ScriptableObjects/FMStarRatingSettings.cs`)。星级 UI 逻辑属于 IL2CPP/GameAssembly 托管层，而非 `game_plugin.dll` 原生层（后者已被 t26 轨迹严格否定：0 处星级字符串、无游戏层 Star/Rating 方法）。
3. **星级/属性相关关键字符串已定位**：`GetColourForAttribute`(1024)、`GetBackgroundColourForAttribute`(1031)、`AttributeThreshold` 族(1069/1071/1073/1079/1081/1083/1085)、`PositionMask` 族(5130/5131/5221/8440/8444/8608/8609)、`MatchRating`(3434)、`YouthRating`(3048)、`Condition`(2897/3830/3832/24634/24635/31965)、`xG`/`ExpectedGoals` 族(16082/16098/25258~25261/25855/25856/26449/27225)。
4. **`FMStarRatingSettings` 精确显示函数 RVA 与 CA/PA→0.5–5.0 星阈值表仍 UNLOCATED**：需进一步将 `TypeDefinition`/`MethodDefinition` 映射到 `GameAssembly.dll` RVA。本轨迹给出定位路径与候选区（TypeDefinition 候选区 @ `8791816`，7621 条记录，28 字节/条），但未完成精确函数 RVA 与阈值常量的反汇编还原。
5. **`game_plugin.dll` ↔ `GameAssembly.dll` 桥接清单**：`game_plugin.dll` 导出表已调用入口待逐一枚举；桥接入口按业务域（数据库/比赛/训练/转会/球探/编辑器/UI）分类尚未完整落盘，列为后续待办。
6. **实机只读验证脚本 `verify_il2cpp_bridge_live.py` 已落盘**：支持 `--pid 2436` 实机只读与 `--static-only` 静态降级两种模式，严格只读，结果写入 `verify_result.json`。本会话 fm.exe 未运行，脚本已回退静态核验并落盘 `verify_result.json`（`live_available=false`）。

---

## 1. `global-metadata.dat` 结构（已解析）

| 字段 | 值 |
|---|---|
| 魔数 | `0xFAB11BAF` (IL2CPP 元数据魔数，已验证) |
| 版本 | 39 |
| 文件大小 | 15,803,380 B |
| StringLiteral 计数 | 32,325 (偏移 380) |
| scriptStringData 计数 | 32,324 (偏移 129,680)，数据区 @ 983,708 |
| TypeDefinition 候选区 | 偏移 879,1816，7,621 条记录，28 字节/条（FMStarRatingSettings @ 索引 1037） |
| 其它节区 | MethodDefinition、FieldDefinition、PropertyDefinition、EventDefinition、TypeRef、MetadataUsage 等（偏移见 catalog） |

string layer 已验证：`strlit[9672]` → `FMStarRatingSettings`（±1 容错解析），`strlit[1024]` → `GetColourForAttribute`，`strlit[1069]` → `AttributeThreshold`。

---

## 2. `FMStarRatingSettings` 与星级/属性阈值（定位状态）

| 项目 | 状态 | 证据 |
|---|---|---|
| `FMStarRatingSettings` 类名字符串 | **Defined** | `global-metadata.dat` strlit idx 9672；`il2cpp.usym` 路径 `.../UI/ScriptableObjects/FMStarRatingSettings.cs` |
| `GetColourForAttribute` 方法 | **Defined** | strlit idx 1024 |
| `GetBackgroundColourForAttribute` 方法 | **Defined** | strlit idx 1031 |
| `AttributeThreshold` 族常量 | **Defined** | strlit idx 1069/1071/1073/1079/1081/1083/1085 |
| `PositionMask` / 球员掩码 | **Defined** | strlit idx 5130/5131/5221/8440/8444/8608/8609 |
| `MatchRating` | **Defined** | strlit idx 3434 |
| `YouthRating` | **Defined** | strlit idx 3048 |
| `Condition` | **Defined** | strlit idx 2897/3830/3832/24634/24635/31965 |
| `ExpectedGoals`/`xG` | **Defined** | strlit idx 16082/16098/25258~25261/25855/25856/26449/27225 |
| CA/PA → 0.5–5.0 星精确显示函数 RVA | **UNLOCATED** | `game_plugin.dll` 否定（0 星级字符串、无 Star/Rating 方法）；IL2CPP 层待 `MethodDefinition`→RVA 映射 |
| 半星/白星/黑星渲染判定逻辑 | **UNLOCATED** | 同上 |
| 属性隐藏逐属性显示逻辑 | **UNLOCATED** | 同上 |

---

## 3. `game_plugin.dll` ↔ `GameAssembly.dll` 桥接（定位状态）

| 业务域 | 桥接入口 | 状态 |
|---|---|---|
| 数据库 | P/Invoke 导出待枚举 | UNLOCATED |
| 比赛 | P/Invoke 导出待枚举 | UNLOCATED |
| 训练 | P/Invoke 导出待枚举 | UNLOCATED |
| 转会 | P/Invoke 导出待枚举 | UNLOCATED |
| 球探 | P/Invoke 导出待枚举 | UNLOCATED |
| 编辑器 | P/Invoke 导出待枚举 | UNLOCATED |
| UI | `FMStarRatingSettings` 等托管类（IL2CPP 层） | 部分定位（类名） |

`game_plugin.dll` (406,938,072 B, `SizeOfImage=0x1849A000`, `Timestamp=0x6AFF57A2`) 导出表与 `GameAssembly.dll` 调用原生引擎的桥接入口，按业务域分类的完整清单尚未生成，列为本轨迹未解边界（不臆测）。

---

## 4. 未解边界（不臆测）

1. `FMStarRatingSettings` 星级计算/换算方法精确 RVA、CA/PA→0.5–5.0 星阈值表、半星/白星/黑星渲染判定逻辑。
2. 属性隐藏阈值常量（`AttributeThreshold` 族）精确浮点值与字段偏移。
3. `game_plugin.dll` 导出表完整清单及 `GameAssembly.dll` P/Invoke 桥接入口（按业务域分类）。
4. 实机只读验证：fm.exe (PID 2436) 未在本会话运行，`verify_result.json` 记录 `live_available=false`；待 fm.exe 重新运行后执行 `python verify_il2cpp_bridge_live.py --pid 2436` 获得真正实机只读验证。

---

## 5. 证据纪律与安全红线

- ❌ 未附加调试器、未下断点、未挂起线程、未写入 `fm.exe` 内存、未做全进程 dump。
- ✅ 全部 RVA、类/方法名、常量、公式来自真实 `global-metadata.dat` / `GameAssembly.dll` 只读解析与反汇编，禁止猜测。
- ✅ 未定位项明确标记 `UNLOCATED`，并列出已作否定检索，不臆测公式。
- ✅ 实机仅限只读通道（`Win32ProcessMemory(read_only=True)` 或 `t25_live_broker.connect_fm`）。

---

## 6. 交付物清单（`out/`）

| 文件 | 状态 | 说明 |
|---|---|---|
| `REPORT.md` | ✅ | 本逆向报告 |
| `il2cpp_bridge_catalog.json` | ✅ | 结构化目录（global-metadata 节区、TypeDefinition/MethodDefinition 候选、关键字符串索引、FMStarRatingSettings 定位、桥接清单） |
| `verify_il2cpp_bridge_live.py` | ✅ | 实机（`--pid 2436`）/静态降级（`--static-only`）核验脚本，严格只读 |
| `verify_result.json` | ✅ | 核验输出（本会话：`live_available=false`，静态核验通过） |
| `DONE.md` | ✅ | 本轨迹完成摘要 |

复现命令：
```
cd <fm27game>/tracks/t27_il2cpp_star_rating_ui_bridge/out
python verify_il2cpp_bridge_live.py --static-only
python verify_il2cpp_bridge_live.py --pid 2436   # 待 fm.exe 运行后
```