# T06 — `GameAssembly.dll` + `il2cpp.usym` v2 + `global-metadata.dat` v39 联合静态逆向报告

> 全部结论来自 **纯离线静态分析**（`py -V:3.12 -B`，仅 Python 标准库）。
> 只读源：`<steam-lib>\steamapps\common\Football Manager 27`。
> 未启动 `fm.exe`、未附加调试器、未对 `game_plugin.dll` 脱壳或做反作弊绕过。
> 验证入口：`py -V:3.12 -B scripts/t06_verify.py --selftest`（RC=0）。

---

## 1. 取证基线与交叉验证方法

| 文件 | 字节数 | SHA-256 |
|---|---:|---|
| `GameAssembly.dll` | 59,904,472 | `8b5707a924a6c8cb493cd67bc620be25a456ae5dc6b6f313f3f1d4f70fdeb552` |
| `il2cpp.usym` | 88,070,009 | `cd1c31ca5d86538ddc2d7eee5ac2e4e59ab3ce5be1056f5ba0dc3670caaa0f1b` |
| `global-metadata.dat` | 15,803,380 | `a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd` |

T03 已验证 metadata v39：`sanity=0xFAB11BAF`、`version=39`、31 张表、143 assemblies /
20,104 types / 143,695 methods / 91,932 fields。本报告直接复用该解析布局（`lib/il2cpp_v39.py`）。

**联合查询的关键发现（本 Track 核心突破）**：USYM 记录的 `method_index` 字段就是
`global-metadata.dat` 的方法表下标。实证三重一致：

```
USYM record 0: address=0x1E29, method_index=143619, file_offset=46, line=52
metadata method[143619]  = "<ApplyAlternateStyle>b__0"
USYM string[46]          = "C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/
                            apps/game/FM Unity/Assets/Scripts/Components/
                            AlternateStyleContainerComponent.cs"
```

即 `原生 RVA → C# 方法名 → 源文件 → 行号` 四元组可以完整还原。该结论已写入
`usym_architecture.json → cross_validation` 并由 `--selftest` 逐次复核。

另一组实证（记录 2/3）：`method_index=124175` → 方法 `Save` →
`BacktraceDatabaseFileContext.cs:365`；记录 1000 → `ToString` →
`com.si.marshalling/Runtime/BlittableTypes.cs:66`。

---

## 2. `il2cpp.usym` 完整格式破译（`lib/usym_parser.py`）

### 2.1 头部与记录布局

T03 只确认了 magic/version 与尾部字符串表；本 Track 完整破译。

```
偏移 0x00: 73 79 6d 2d  -> magic = 0x2D6D7973 ("sym-")
偏移 0x04: 02 00 00 00  -> version = 2
偏移 0x08: dd 78 37 00  -> record_count = 0x3778DD = 3,635,421
偏移 0x0C: 00 00 00 00  -> id_offset = 0
偏移 0x10: 22 00 00 00  -> os_offset = 34
偏移 0x14: 2a 00 00 00  -> arch_offset = 42
```

头部 24 字节；每条记录 24 字节；字符串表起点
`24 + 3,635,421 × 24 = 87,250,128`，与文件尾部 819,881 字节完全吻合。

字符串表为 **NUL 结尾**串池（非 symbolic-il2cpp 所述 `usym` 魔数变体的 u16 长度前缀），
共 6,232 条可枚举字符串；头部三项解析为
`id="E979312841D640818248194953DE800E1"`、`os="Windows"`、`arch="x64"`。

记录结构（`<QIIII`，packed）：

| 偏移 | 字段 | 语义（实证） |
|---:|---|---|
| +0 | `address` u64 | 相对 GameAssembly.dll image base 的 RVA |
| +8 | `method_index` u32 | metadata 方法表下标；`0xFFFFFFFF` 表示无映射 |
| +12 | `file_offset` u32 | 字符串表字节偏移（源码文件路径） |
| +16 | `line` u32 | 源码行号 |
| +20 | `parent` u32 | 内联帧父记录下标；`0xFFFFFFFF` 表示无父 |

该布局与 Unity `DebugSymbolReader.cpp` 体系及公开 `sym-` v2 解析器描述一致，
并由上述三重一致实证确认。

### 2.2 统计结果（`usym_architecture.json`）

```
records                 3,635,421
mapped_to_method        3,493,256   (96.1%)
unmapped                  142,165   (3.9%，全部字段为 -1 的“无源码”记录)
inlined_with_parent       508,102   (含内联链)
distinct_method_indices   124,600
distinct_source_files       6,229
address 范围              0x1E29 .. 0x241596E
```

命名空间分布（按记录归属；`FM.*` / `SI.*` / `SportsInteractive.*` 为本任务重点）：

| 命名空间 | 记录数 | 不同方法数 |
|---|---:|---:|
| FM.UI | 282,708 | 18,688 |
| SI.Bindable | 136,350 | 6,707 |
| SI.Core | 102,657 | 1,230 |
| SI.Bindable.Reference.Core | 52,659 | 130 |
| SI.VisualScripting | 35,646 | 1,505 |
| SI.UI | 33,463 | 1,569 |
| FM.Match | 23,570 | 1,308 |
| FM.Graphics.CharacterBuilder.AppearanceController | 11,546 | 568 |
| SI.CityGen | 9,697 | 448 |

全局 Top 还包括 `System.Collections.Generic`(348,864)、`System`(266,649)、
`UnityEngine.UIElements`(141,162)、`Unity.Collections`(68,773)、`MagicaCloth2`(52,731)。
`SportsInteractive.*` 前缀在本文件中未观察到独立命名空间。

**注意**：USYM 字符串表使用后缀共享（suffix sharing）以节省空间，因此部分记录的
`source_file` 是完整 TeamCity 路径的后缀片段（例如 `ty/work/fm27-6000.3.18f1-.../Foo.cs`）。
`source_tree_top` 中出现的截断目录名是文件内的真实存储形态，并非解析错误；
报告不将其补全为猜测的完整路径。

**地址有序性**：3,635,420 对相邻记录中仅 1 对出现递减（索引 1,588,602：
`0x11079BD → 0x1107979`），其余严格不减。二分查找仍可用（误差局限于该单点附近）。

---

## 3. `GameAssembly.dll` PE 结构与导出/导入边界

### 3.1 PE32+ 节表

```
Machine=0x8664, ImageBase=0x180000000, SectionAlignment=0x1000,
SizeOfImage=0x3BD0000, 8 sections
```

| 节 | RVA | VirtualSize | RawPtr | RawSize |
|---|---:|---:|---:|---:|
| `.text` | 0x00001000 | 0x2A66AC | 0x00000400 | 0x2A6800 |
| `il2cpp` | 0x002A8000 | 0x216D97C | 0x002A6C00 | 0x216DA00 |
| `.rdata` | 0x02416000 | 0xE22DA4 | 0x02414600 | 0xE22E00 |
| `.data` | 0x03239000 | 0x62FBE0 | 0x03237400 | 0x382000 |
| `.pdata` | 0x03869000 | 0x207D74 | 0x035B9400 | 0x207E00 |
| `_RDATA` | 0x03A71000 | 0x30 | 0x037C1200 | 0x200 |
| `.fptable` | 0x03A72000 | 0x100 | 0x037C1400 | 0x200 |
| `.reloc` | 0x03A73000 | 0x15C010 | 0x037C1600 | 0x15C200 |

USYM 地址落在 `.text` 与 `il2cpp` 两节内（`il2cpp` 节 35 MB 为 IL2CPP 生成的
C++ 代码主体），RVA 直接可用，无需重定位即可与 USYM 对齐。

### 3.2 导出表（373 项）

除标准 `il2cpp_*` API（如 `il2cpp_add_internal_call` @0x238E50、
`il2cpp_class_from_il2cpp_type` @0x1E1690）与 `mono_*` 兼容层外，
**游戏/运行时特有的具名导出**包括：

| 导出名 | Ordinal | RVA |
|---|---:|---:|
| `CloseNLSocket` / `CreateNLSocket` | 1 / 3 | 0x21FD40 / 0x21FE10 |
| `ReadEvents` | 8 | 0x21FFB0 |
| `ReadZStream` / `WriteZStream` / `CloseZStream` | 9 / 11 / 2 | 0x21FFD0 / 0x2200D0 / 0x21FD60 |
| `SI_GcOccupancyDump` | 10 | 0x5E00 |
| `check_for_supported_cpu` | 12 | 0x2B70 |

完整 373 项见 `native_bridge_full.json → pe.exports.named_exports`。

### 3.3 导入表（15 个 DLL）

`KERNEL32.dll`(157) / `USER32.dll`(2) / `ADVAPI32.dll`(12) / `ole32.dll`(6) /
`OLEAUT32.dll`(10, 按序号) / `SHELL32.dll`(2) / `WS2_32.dll`(36) /
`IPHLPAPI.DLL`(3) / 4 个 `api-ms-win-core-winrt-*` / `bcrypt.dll`(1, `BCryptGenRandom`) /
`dbghelp.dll`(2, `SymInitialize`/`SymFromAddr`) / `baselib.dll`(12, Baselib 线程/定时器/动态库 API)。

**关键边界**：`GameAssembly.dll` **不直接导入 `game_plugin.dll`**，而是导入
`baselib.dll`。这与 T03 结论一致，说明原生比赛引擎本体不在本次可见文件集内，
桥接由托管程序集 `FM.GamePlugin.dll` + 自动生成的编组包装器承担。

---

## 4. P/Invoke 与原生桥接边界全景（`native_bridge_full.json`）

### 4.1 原生入口点与生命周期

| 方法 | method_index | RVA | 声明类型 |
|---|---:|---:|---|
| `game_plugin_plugin_build_timestamp` | 118263 | 0x34034C | `FM.GamePlugin.Bindings.MarshallingWrappers` |
| `marshalling_init_game_plugin` | 118264 | 0x3403D0 | 同上 |
| `marshalling_shutdown_game_plugin` | 118265 | 0x340340 | 同上 |
| `InitialisePlugin` | 118266 | 0x34034C | 同上 |
| `ShutdownPlugin` | 118267 | 0x3402B0 | 同上 |
| `FreeCsharpObject_SetFuncPtr` | 118268 | 0x3402B6 | 同上 |
| `ReportNativeError_SetFuncPtr` | 118269 | 0x340986 | 同上 |
| `SetManagedCallbacks` | 118270 | 0x340A1A | 同上 |

`native_methods` 共 **108** 项：`Marshal_*` 系列 **99** 个 + 上述 3 个原生入口 +
6 个生命周期/回调注册方法，全部来自 143 个程序集的方法表全量扫描，
并尽可能用 USYM 补齐 RVA。T03 报告的 84 个 DllImport 是子集；本次全量边界更宽。

`DllImportAttribute`、`MonoPInvokeCallbackAttribute`、`UnmanagedFunctionPointer`、
`MarshalAs`、`PreserveSig`、`CallingConvention`、`NativeArray` 均在 metadata 字符串池中被实证命中。

### 4.2 自动生成编组类型

metadata 中存在 **109** 个自动生成编组辅助类型（`autogen_marshalling_types`）：

- `SI_Match_*_Extras` / `FM_GamePlugin_*_Extras` / `SI_Anim_*_Extras` /
  `Unity_Mathematics_*_Extras`（各含 `Get_<TYPE>_LayoutSignature` 等方法，
  例如 `SI_Match_MatchState_Extras`、`SI_Match_MatchEventsUpdate_Extras`）；
- `*_NativeWrapper`：`FM_GamePlugin_IGamePlugin_NativeWrapper`、
  `SI_Match_IPluginMatchPlaybackInterface_NativeWrapper`、
  `SI_Match_IPluginMatchInterface_NativeWrapper`、
  `SI_Match_Rec_IRecPlugin_NativeWrapper`、`SI_Anim_IMatches_NativeWrapper` 等，
  均含单个 `nativeRef` 字段（不透明原生指针）；
- 反向 P/Invoke 回调委托：`FM_GamePlugin_IPluginDataReceiver_SendEvent_Delegate`、
  `..._SendDataResponse_Delegate`、`..._LanguageChanged_Delegate`、
  `SI_Translation_Marshalling_IEmbeddedDataCallback_GetEmbeddedData_Delegate`；
- `SI.Marshalling` 运行时支撑：`BlittableBool` / `BlittableChar` / `BlittableString`、
  `ExceptionData` / `NativeExceptionsQueue` / `SpecialCaseMarshallingWrappers` / `Plugin`。

`marshalling_structs` 另列出 9 个具名字段结构体及字段声明顺序。

**取证边界**：metadata 仅提供字段名，不含完整字段类型索引表，故**不推断**字段偏移/大小；
`StructLayout`/`MarshalAs` 的逐方法归属无法仅凭名称确定，报告中未伪造任何 offset。
原生结构体内存布局需由 `*_LayoutSignature` 方法与原生侧共同确定，属于不可见边界。

---

## 5. 四大核心子系统还原（`subsystems_dump.json`）

### 5.1 Match Engine / 3D 回放 / 原生桥接

- 桥接类型 71 个（限 `FM.GamePlugin` / `FM.UI` / `FM.Match*` / `SI.Match*` / `SI.Anim` /
  `SI.Marshalling` 命名空间），含 `FM.UI.InteropChannels`(4 方法)、
  `FM.UI.InteropDataHandler`(11)、`FM.Match.MatchPlaybackController`(**110 方法 / 44 字段**)、
  `FM.Match.MatchEventData` / `MatchEventList` / `MatchPlaybackSettings` /
  `MatchStateCache`、`EventToPluginHandler` 等。
- 回放状态机源码路径实证（USYM）：
  `MatchPlaybackController.cs`、
  `PlaybackStates/{ConfigurationState,LiveMatchPlaybackState,PastMatchPlaybackState,
  FullTimeState,PenaltyTakersState,SetupPlaybackState,TeamLineupState,...}.cs`、
  `MatchCutscenePlaybackComponent.cs`。
- 原生 DTO 经 `Marshal_SI_Match_*` 传输：`MatchState`、`MatchEventsUpdate`、
  `PluginMatchSetup`、`MatchBallData`、`HawkeyeReplayInfo`、`OffsideReplayInfo`、
  `CameraFocalPoint`、`MatchEntitySetup` 等（方法名实证）。
- **`.pkm` 边界 honest note**：metadata 字符串池中未出现 `.pkm` / `PKM` 字面量
  （`metadata_strings['.pkm'] == []`）。因此本报告**不声称**看到 `.pkm` 文件解析逻辑；
  `.pkm` 读写很可能位于不可见的 `game_plugin.dll` 原生侧。可实证的是 Unity 侧的
  `SI_Match_IPluginMatchPlaybackInterface` 回放数据通道与 `LoadMatchPlayback` /
  `LoadPlaybackScene` / `SetPlaybackSpeed` / `PlaybackTime` 等托管 API。

### 5.2 Tactics（IP/OOP 双阵型）数据模型 —— T07 黄金交叉印证

`enum_count=32`，样例枚举值与官方命名（全部由 T7/T8 表解码，非推断）：

| 枚举 | 成员 | 解码值 |
|---|---|---|
| `FM.UI.TacticMentalities` | None, VeryDefensive, Defensive, Cautious, Balanced, Positive, Attacking, VeryAttacking | 0..7 |
| `FM.UI.TacticalStyles` | Invalid, ControlPossession, Gegenpress, TikiTaka, VerticalTikiTaka, WingPlay, RouteOne, FluidCounterAttack, DirectCounterAttack, Catenaccio, ParkTheBus, BlankSlate, Max | 0..11（Invalid 与 ControlPossession 同为 0） |
| `FM.UI.TacticTeamInstructions` | Invalid, Formation, PassingDirectness, PassingVerticality, AttackingTransition, TeamWidth, CreativeFreedom, PlayForSetPieces, TimeWasting, LineOfEngagement, DefensiveLine, PressingTrigger, DefensiveTransition, Tackling, TacticalStyle, Mentality, … | 0..33 |
| `RoleID` | None, GK, SK, FB, WB, NFB, CWB, IWB, CD, L, BPD, NCB, WCB, DM, DLP, BWM, A, HB, RGA, RP, … | 0..45（46 个） |
| `DutyID` | None, De, St, Co, Su, Au, At, Count | 0..7 |
| `PositionID` | None, GK, DR, DCR, DC, DCL, DL, WBR, DMR, DMC, DML, WBL, MR, MCR, MC, … | 0..38 |
| `FM.UI.PlayerInstruction` | PI_NONE, PI_PASS_SHORTER, PI_PASS_MORE_DIRECT, PI_TAKE_MORE_RISKS, … | 0..42 |
| `FM.UI.Formation` | FormationNotSet, FormationStart, Formation532WB, Formation442, Formation433DMWide, Formation424Wide, Formation352, … | 0..65（72 个成员，65 个可解码） |

**IP/OOP 双套命名实证**：`FM.UI.InPossessionRole`（如 `BallPlayingGoalkeeper`、
`AdvancedWingBack`、`PlaymakingWingBack`）与 `FM.UI.OutOfPossessionRole`
（`OPDefendDuty`、`OPSupportDuty`、`OPAttackDuty`、`OPSweeperKeeper`、
`OPPressingFullBack` 等）并存；`FM.UI.TacticsPitchPositionPanels` 中同时存在
`OpenPlayerRole` 与 `OpenPlayerRoleExplicitOOP` / `OpenPlayerInstructionsExplicitOOP`，
直接证明 UI 层对 IP/OOP 双阵型分别建模。

`FM.UI.TacticTeamInstructionOptions` 的 104 个成员仅 `None=0` 为单字节压缩整数，
其余为 `0xa762` 类型的非平凡编码，JSON 中以 `raw_blob_hex` 原样给出，
**不臆测数值**——这是留给 T07 的后续解码点。

交叉印证样例：`get_PhasesAndTeamInstructions` @RVA `0x4A9170` →
`GenericTacticData.cs:31`；`get_PlayerInstructionGroups` @`0x4B6910` →
`PlayerInstructionEntries.cs:301`。

### 5.3 UI / Skin / StyleSheets / Addressables

- 自研 UI/皮肤类 160 个（`type_count`），含 `FM.UI.GameUISkin`、
  `FM.UI.GameUISkinManager`、`FM.UI.BindingDrivenStylesheetConfig`、
  `FM.UI.BindingSelectableStylesheetConfig`、
  `FM.UI.BindingSelectionDrivenStylesheetConfig`、
  `FM.UI.LanguageDirectionStylesheetConfig`、`FM.UI.LanguageNameOrderStylesheetConfig`、
  `SI.Lattice.uss.*`（T03 已述）、`SI.AddressablesBridge` 等。
- 字符串实证：`ReloadSkinEvent` / `ReloadSkinEventContext`（热重载）、
  `ThemeStyleSheet` / `ApplyThemeStyleSheet` / `ThemeStyleSheetPath` /
  `ProjectSpecificThemeStyleSheet`、`AddressablesInitialised` /
  `reinitializeAddressables` / `SI.AddressablesBridge` / `AddressablesVersion`。
- 资源替换路径（沿用 T03 的 Addressables 实证）：`ui-styles`(8 bundle) /
  `ui-visualtreeassets`(6) / `ui-fonts`(10) / `ui-icons`(6) /
  `ui-backgrounds`(6) / `gamemodules`(7) 为可热替换资源；
  `ReloadSkinEvent` 触发刷新。逻辑固化在 IL2CPP 中的皮肤状态机与 USS 解析器不可直接改。

### 5.4 Database / FMF / Save / Network / Licensing

- 相关类型 200 个，含 `FM.UI.DatabaseTableType` / `DatabaseRecordKey` /
  `DatabaseRecordReference` / `DatabaseSelectionReference` / `DatabaseVersionReference` /
  `DatabaseObjectImageHelpers`（含 `_ConvertObjectIDToAddressableID`、
  `_ConvertDynamicReferenceToAddressableID`）、
  `FM.UI.SaveGameReference` / `SaveGameSummaryManagers` / `SaveGameSummaryNations` /
  `SaveGameHandlerModule`、`FM.UI.NetworkConnectionReference`、
  `SI.Live.RemoteCatalogHandler` / `SI.Live.AddressableConfigData`、
  `FM.UI.FMFCDataHandler` / `FMFCReference`（FMFC = 数据库容器格式线索）、
  `EventFmxDatabaseLoaded*` 系列（数据库加载事件）。
- Licensing 实证：`LicensingCaptureTarget` / `LicensingCaptureScope` /
  `LicensingCaptureModule` / `LicensingListLeaguesEvent` / `LicensingListClubsEvent` /
  `LicensingErrorAnalytic` / `LicensingInitAnalytic`。
- **取证边界**：字符串池未出现 `.fmf` / `catalog.bin` 字面量
  （对应 key 均为 `[]`）；FMF 文件读写由原生侧或 T01/T10 已分析的文件格式承担，
  此处只给出 Unity 侧的引用/事件/DTO 层。

---

## 6. 不确定项与取证边界（明示）

1. `game_plugin.dll` 本体不在可见文件集中（PE 仅导入 `baselib.dll`），
   故不声称其导出函数清单、不分析 `.pkm` / `.fmf` 原生解析实现。
2. metadata 的 custom attribute 表无法仅凭名称把每个 `[DllImport]` 精确归属到方法；
   `native_methods` 以原生入口点 + `Marshal_*` + 生命周期方法为可核实边界。
3. `StructLayout` 字段偏移/大小需字段类型索引与原生布局签名共同确定；
   本报告只给出字段声明顺序，不臆测 offset/size。
4. USYM 字符串表的后缀共享导致部分 `source_file` 为路径片段；未做猜测性补全。
5. `FM.UI.TacticTeamInstructionOptions` 等非平凡编码枚举值以 raw hex 给出，未伪造数值。
6. 1 对相邻 USYM 地址递减（索引 1,588,602），已在 `distribution.addresses_monotonic=false` 中如实记录。

---

## 7. 交付物与复现

```
lib/usym_parser.py
lib/il2cpp_v39.py
tracks/t06_gameassembly_il2cpp/out/usym_architecture.json
tracks/t06_gameassembly_il2cpp/out/native_bridge_full.json
tracks/t06_gameassembly_il2cpp/out/subsystems_dump.json
tracks/t06_gameassembly_il2cpp/out/REPORT.md
tracks/t06_gameassembly_il2cpp/out/DONE.md
scripts/t06_verify.py
```

复现命令：

```
py -V:3.12 -B scripts/t06_verify.py --build
py -V:3.12 -B scripts/t06_verify.py --selftest
```

`--selftest` 重新从只读源解析 USYM 头部/记录/统计、metadata 各表计数、PE 节表/导出/导入、
108 个原生方法与枚举值，并与三个 JSON 逐项比对；全部通过输出 `T06 SELFTEST PASS` 并返回 0。
