# T03 — FM27 Unity 6 IL2CPP 前端架构、原生桥接与 UI 皮肤管线测绘报告

> 全部结论来自 **纯离线静态分析**（`py -V:3.12 -B` + Python 标准库）。
> 只读源：`<steam-lib>\steamapps\common\Football Manager 27`。
> 未启动 `fm.exe`，未附加调试器，未对任何 DLL 脱壳或动态调试。
> 验证入口：`py -V:3.12 -B scripts/t03_verify.py --selftest`（RC=0）。

---

## 1. 源文件与取证基线

| 文件 | 大小（字节） | 用途 |
|---|---:|---|
| `Z:\...\fm_Data\il2cpp_data\Metadata\global-metadata.dat` | 15,803,380 | IL2CPP 元数据主表 |
| `Z:\...\fm_Data\il2cpp_data\il2cpp.usym` | 88,070,009 | Unity 符号/源码路径表 |
| `Z:\...\GameAssembly.dll` | 59,904,472 | IL2CPP 生成代码 + PE 导入表 |
| `Z:\...\fm_Data\StreamingAssets\aa\catalog.bin` | 3,315,302 | Addressables 主目录 |
| `Z:\...\fm_Data\StreamingAssets\aa\settings.json` | 1,148 | Addressables 运行配置 |
| `Z:\...\fm_Data\StreamingAssets\aa\AddressablesLink\link.xml` | 164,652 | 托管代码裁剪保留清单 |
| `Z:\...\fm_Data\ScriptingAssemblies.json` | 6,917 | 脚本程序集清单 |
| `Z:\...\fm_Data\RuntimeInitializeOnLoads.json` | 16,296 | `[RuntimeInitializeOnLoad]` 入口 |

各文件 SHA-256 与逐表偏移已写入三个 JSON 产物，`--selftest` 会重算并逐项比对。

---

## 2. `global-metadata.dat` 头部与表布局（实证）

### 2.1 与任务提示的差异

任务提示称 "metadata v38"，但**实测版本为 39**：

```
offset 0x00000000: af 1b b1 fa  -> sanity = 0xFAB11BAF  ✓
offset 0x00000004: 27 00 00 00  -> version = 39 (0x27)
```

USYM 中的构建路径进一步给出精确 Unity 版本：

```
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/...
```

即 **Unity 6000.3.18f1（Unity 6.3）自定义构建**，与 metadata v39 相符。

### 2.2 头部不是 (offset,size) 对，而是 (offset,size,count) 三元组

按传统 (offset,size) 解释会出现表区间重叠（例如 T0=380/129300、T1=32325/129680）。实测发现头部为：

```
sanity:u32 | version:u32 | 31 × (offset:i32, size:i32, count:i32)
头部总长 = 8 + 31×12 = 380 = T0.offset   （自洽）
```

交叉验证：`size / count` 对绝大多数表给出整数 stride（4 / 20 / 30 / 10 / 76 / 36 …），且 `offset + size` 恰好等于下一表 offset（多数仅差 1~2 字节对齐）。例：

- T0: 380 + 129300 = 129680 = T1.offset
- T5: 4,451,904 + 4,310,850 = 8,762,754 ≈ T6.offset 8,762,756
- T30: 15,790,776 + 12,604 = 15,803,380 = 文件末尾 ✓

### 2.3 31 张表（节选，完整表见 `metadata_summary.json` → `tables`）

| # | 角色 | offset | size | count | stride | 判定依据 |
|---:|---|---:|---:|---:|---:|---|
| 0 | stringLiteral | 380 | 129,300 | 32,325 | 4 | 4 字节 dataIndex 数组 |
| 1 | stringLiteralData | 129,680 | 854,027 | 32,324 | ~26 | 压缩/字典编码 blob |
| 2 | string | 983,708 | 2,877,112 | 146,581 | ~19.6 | 可读 UTF-8 标识符 blob |
| 3 | events | 3,860,820 | 8,382 | 381 | 22 | nameIndex@0 解析出 `OnRebuilt` / `OnLoginComplete` |
| 4 | properties | 3,869,204 | 582,700 | 29,135 | 20 | nameIndex@0 解析出 `Style` / `Base` / `Wire` |
| 5 | methods | 4,451,904 | 4,310,850 | 143,695 | 30 | nameIndex@0 解析出 `get_Style` 等 |
| 11 | fields | 10,649,940 | 919,320 | 91,932 | 10 | nameIndex@0 解析出 `<Style>i__Field` 等 |
| 15 | nestedTypes | 11,686,124 | 27,980 | 6,995 | 4 | 与类型结构 nested_type_count 求和一致 |
| 16 | interfaces | 11,714,104 | 13,708 | 6,854 | 2 | 与 interfaces_count 求和一致 |
| 17 | vtableMethods | 11,727,812 | 1,036,284 | 259,071 | 4 | 与 vtable_count 求和一致 |
| 18 | interfaceOffsets | 12,764,096 | 145,806 | 24,301 | 6 | 与 interface_offsets_count 求和一致 |
| 19 | typeDefinitions | 12,909,904 | 1,527,904 | 20,104 | 76 | nameIndex@0 / namespaceIndex@4 |
| 20 | images | 14,437,808 | 5,148 | 143 | 36 | nameIndex@0 解析出 `FM.UI.dll` 等 |
| 21 | assemblies | 14,442,956 | 9,724 | 143 | 68 | 与 images 一一对应 |
| 30 | referencedClasses | 15,790,776 | 12,604 | 3,151 | 4 | 表尾 |

### 2.4 关键语义：字符串索引是 **字节偏移**，不是数组下标

这是本次测绘最容易踩坑的一点。T2 是 2,877,112 字节的连续 UTF-8 blob，形如：

```
offset 0 : "FM.UI\0"          （5 字符 + NUL）
offset 10: "FM.UI.dll\0"
offset 20: "<Module>\0"
offset 29: "<>f__AnonymousType0`8\0"
offset 51: "get_Style\0"
```

若按数组下标解析，image[0].nameIndex=10 会得到第 10 个字符串 `get_Style`（错误）；
按字节偏移解析则得到 `FM.UI.dll`（正确）。所有 name/namespace 解析均已按字节偏移实现。

### 2.5 `Il2CppTypeDefinition`（76 字节）字段偏移实证

用"各候选偏移的 u16 求和是否等于已知表 count"的方法反推，结果唯一确定：

| 字节偏移 | 字段 | 求和 | 对应表 |
|---:|---|---:|---|
| 20 | fieldStart | — | 100% 类型范围合法（强校验） |
| 24 | methodStart | — | 100% 类型范围合法（强校验） |
| 52 | method_count | 143,695 | T5 methods |
| 54 | property_count | 29,135 | T4 properties |
| 56 | field_count | 91,932 | T11 fields |
| 58 | event_count | 381 | T3 events |
| 60 | nested_type_count | 6,995 | T15 nestedTypes |
| 62 | vtable_count | 259,071 | T17 vtableMethods |
| 64 | interfaces_count | 6,854 | T16 interfaces |
| 66 | interface_offsets_count | 24,301 | T18 interfaceOffsets |
| 72 | token | — | 形如 0x02000001 递增，合法元数据 token |

`methodStart` / `fieldStart` 的强校验：对全部 20,104 个类型，`methodCount==0 ⇒ start∈{0,-1}`，
否则 `0 ≤ start < 表长度 且 start+count ≤ 表长度`，**20,104/20,104 全部通过**（其余候选偏移均大量失败）。
`game_plugin_*` 三个方法正是靠该映射定位到 `FM.GamePlugin.Bindings.MarshallingWrappers`。

---

## 3. 程序集、类型、命名空间统计

```
程序集(images): 143      类型(typeDefinitions): 20,104
方法:          143,695   字段:                  91,932
属性:           29,135   事件:                     381
字符串字面量:   32,325   标识符字符串:         146,581
```

143 个程序集中包含 SI/FM 自研程序集：
`FM.UI.dll`、`FM.GamePlugin.dll`、`FM.GameSimulation.dll`、`FM.Match.dll`、`FM.Graphics.dll`、
`FM.Input.dll`、`SI.Bindable.dll`、`SI.Core.dll`、`SI.UI.dll`、`SI.Lattice.dll`、
`SI.Marshalling.dll`、`SI.Interop.dll`、`SI.Addressables.dll`、`SIShared.Skinning.dll`、
`SI.MatchTypes.dll`、`SI.VisualScripting.dll`、`FM.GameConfig.dll` 等。

自研命名空间 Top（按类型数）：

| 命名空间 | 类型数 |
|---|---:|
| FM.UI | 1,875 |
| SI.Bindable | 566 |
| SI.VisualScripting | 223 |
| SI.Core | 168 |
| SI.UI | 160 |
| FM.Match | 156 |
| SI.CityGen | 92 |
| SI.Bindable.Events | 82 |
| FM.Match.Cutscene | 68 |
| SI.Match | 65 |

全局 Top 还包括 `UnityEngine.UIElements`(672)、`ExCSS`(450) —— 前者是 UI Toolkit 运行时，
后者是 **在 IL2CPP 侧运行的 CSS/USS 解析器依赖**，说明 FM27 的皮肤样式解析是自研管线而非纯引擎内建。

---

## 4. `il2cpp.usym` 与原生桥接层

### 4.1 USYM 格式

文件头 8 字节：

```
73 79 6d 2d  -> ASCII "sym-"
02 00 00 00  -> version = 2
```

即 **Unity USYM v2**。其后为二进制地址/源码行记录区（u64 代码地址与 i32 索引交错，呈约 24 字节周期），
文件尾部 819,881 字节（约 800 KiB）为以 NUL 分隔的字符串表（6,230 条可打印串，其中 6,228 条含 `.cs`）。
实证：首条可打印串在 offset 87,250,128，字符串区直至 EOF 88,070,009。

关键源码路径线索（原文，未加工）：

```
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/apps/game/packages/com.fm.gameplugin/Runtime/GamePlugin.cs
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/apps/game/packages/com.fm.gameplugin/Runtime/Events/EventToPlugin.cs
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/apps/game/packages/com.fm.gameplugin/Runtime/FM.GamePlugin.AutogenBindings.cs
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/apps/game/packages/com.fm.gameplugin/Runtime/GameInteropSubsystem.cs
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/shared/packages/com.si.lattice/Runtime/USS/ExCSS/Parser/SelectorConstructor.cs
C:/TeamCity/work/fm27-6000.3.18f1-custom-xcode-26.2/apps/game/FM Unity/Assets/Scripts/UI/GameModules/PluginContextMenuContributor.cs
```

`FM.GamePlugin.AutogenBindings.cs` 是**代码生成**的绑定文件，与 metadata 中的
`FM.GamePlugin.Bindings.MarshallingWrappers` 类直接对应。

### 4.2 `GameAssembly.dll` PE 导入表

静态解析 PE32+ 导入目录（RVA `0x3236F4C`，320 字节）得到 15 个 DLL：

```
KERNEL32, USER32, ADVAPI32, ole32, OLEAUT32, SHELL32, WS2_32, IPHLPAPI,
api-ms-win-core-winrt-* (4 个), bcrypt, dbghelp, baselib.dll
```

注意：**`GameAssembly.dll` 并不直接导入 `game_plugin.dll`**；它导入 `baselib.dll`（游戏根目录自带）。
`game_plugin.dll` 本体在本次可见文件集中不存在，桥接由 `FM.GamePlugin.dll` 托管程序集 + 自动生成的编组包装器承担。
这是本次取证的重要边界：可以完整测绘 C# 侧 API 目录，但不能声称看到了原生 DLL 的导出函数（未做也不允许脱壳/动态分析）。

### 4.3 桥接 API 目录（核心成果）

关键类（完整 56 个桥接类见 `game_plugin_bridge_api.json` → `bridge_types`）：

| 类 | 方法数 | 说明 |
|---|---:|---|
| `FM.GamePlugin.Bindings.MarshallingWrappers` | 78 | 原生编组总入口；自动生成 |
| `FM.GamePlugin.GameInteropSubsystem` | 25 | 通道数据事件、初始化/反初始化/Tick |
| `FM.UI.InteropDataHandler` | 11 | UI ↔ 插件绑定树、优先级 |
| `FM.GamePlugin.EventToPluginContext` | 8 | 事件序列化上下文 |
| `FM.GamePlugin.EventToPluginBoundIdContext` | 9 | 绑定 ID 版本 |
| `FM.GamePlugin.EventToPlugin` | 8 | DTO：Target / ID / DataToSend |
| `FM.UI.InteropChannels` | 4 | `Open` / `Close` / `Route` |
| `SI.Marshalling.SpecialCaseMarshallingWrappers` | 5 | string / bool 特殊编组 |
| `SI.Core.IPluginLogger` / `PluginLogger` | — | 插件日志抽象 |

`MarshallingWrappers` 的 78 个方法中，70 个为 `Marshal_*_ToNative` / `Marshal_*_FromNative` 命名，
覆盖的数据类型包括：

- 基础类型：`int` / `uint` / `sbyte` / `byte` / `float` / `IntPtr` / `Span<T>` / `NativeArray<T>`
- FM 自研：`FM_GamePlugin_InputType`、`FM_GamePlugin_ChannelAction`、`FM_GamePlugin_ChannelData`
- 比赛：`SI_Match_MatchState`、`SI_Match_MatchEventsUpdate`、`SI_Match_PluginMatchSetup`、
  `SI_Match_MatchBallData`、`SI_Match_HawkeyeReplayInfo`、`SI_Match_OffsideReplayInfo`、
  `SI_Match_CameraFocalPoint`、各类 `*Setup`（环境、球场、灯光天气、看台着色）等
- 动画：`SI_Anim_CharacterID`、`SI_Anim_Sample`、`SI_Anim_HeldObjects`
- 数学：`Unity_Mathematics_float3/float4/quaternion/RigidTransform`、`UnityEngine_Vector3`
- 接口：`FM_GamePlugin_IPluginDataReceiver`、`SI_Core_ICrashReporter`、`SI_Core_IPluginLogger`、
  `SI_Translation_IFormatter`、`SI_Match_IPluginMatchPlaybackInterface`

三个原生入口点（均在 `MarshallingWrappers`，方法索引 118263–118265）：

```
118263  game_plugin_plugin_build_timestamp
118264  marshalling_init_game_plugin
118265  marshalling_shutdown_game_plugin
```

同类的收尾方法：`InitialisePlugin`、`ShutdownPlugin`、`SetManagedCallbacks`、
`FreeCsharpObject_SetFuncPtr`、`ReportNativeError_SetFuncPtr` —— 构成完整的
"初始化 → 注册回调 → 编组调用 → 释放 C# 对象 → 错误上报 → 关闭" 生命周期。

元数据中同时存在 `DllImportAttribute`、`GetDllImportAttributeData`、`MonoPInvokeCallbackAttribute`、
`PInvokeAttributes`、`GetCallingConvention` 等字符串，佐证 P/Invoke + 反向 P/Invoke 回调双向桥接。

### 4.4 调用层级（依据类名/方法名/特征串推导，非动态跟踪）

```
[原生模拟引擎 / game_plugin.dll]  (本体不在此文件集；由 baselib.dll 支撑加载)
        │  marshalling_init_game_plugin / game_plugin_plugin_build_timestamp
        ▼
FM.GamePlugin.Bindings.MarshallingWrappers  (78 个 Marshal_* 方法)
        │  Span<T> / NativeArray<T> 零拷贝编组
        ▼
FM.GamePlugin.GameInteropSubsystem  (OnChannelDataChange / Tick / Initialise)
        │  EventToPlugin / EventToPluginContext / EventToPluginBoundIdContext
        ▼
FM.UI.InteropChannels (Open/Close/Route) → FM.UI.InteropDataHandler (BindingTree)
        ▼
SI.Bindable 绑定树 → UI Toolkit VisualElement
        │
        └── SI.Core.IPluginLogger / ReportNativeError_SetFuncPtr  (错误与日志回传)
```

---

## 5. UI 与皮肤（Skinning）架构

### 5.1 Addressables 配置（实测值）

`fm_Data/StreamingAssets/aa/settings.json`：

```
m_buildTarget                 = StandaloneWindows64
m_AddressablesVersion         = 2.7.0
m_SettingsHash                = 212bb833a424f3e6906d27715f47b6aa
m_IsLocalCatalogInBundle      = false
m_DisableCatalogUpdateOnStart = false
m_maxConcurrentWebRequests    = 500
```

`catalog.bin` 3,315,302 字节，SHA-256 见 JSON；`catalog.hash` = `bc824c385acb3bc352c9e5844c19aadc`。
`StandaloneWindows64/` 下共 **537 个 `.bundle`**，`catalog.bin` 内含 31,742 条可打印串，
其中资源定位串形如：

```
{UnityEngine.AddressableAssets.Addressables.RuntimePath}\StandaloneWindows64\ui-styles_xxx.bundle
```

Provider 类型（来自 catalog 原文）：`ContentCatalogProvider`、`SI.Addressables.Runtime.SIAssetBundleProvider`
（**SI 自定义 Bundle Provider**）、`AtlasSpriteProvider`、`SceneProvider`、`BundledAssetProvider`。

### 5.2 与 UI/皮肤直接相关的 bundle 分组

| 分组 | bundle 数 |
|---|---:|
| ui-fonts | 10 |
| ui-styles | 8 |
| gamemodules | 7 |
| ui-backgrounds | 6 |
| ui-icons | 6 |
| ui-visualtreeassets | 6 |
| ui-prematch-backgrounds | 5 |
| ui-iconspriteatlases | 4 |
| ui-visualfunctions / ui-tactics / ui-panelids / ui-settings / ui-mainmenu-assets … | 各 1 |

另有大量 `art-characters-*-skin-*`（按肤色/性别拆分，如 `skinafrican_female`、`skineuropean_male`）
与 `shaders_assets_skinpss` —— 这些是**人物肤色**资源，与"界面皮肤"是不同概念，不应混淆。

### 5.3 UI Toolkit 类链（共 83 个相关自研类，节选）

- **皮肤管理**：`FM.UI.GameUISkin`、`FM.UI.GameUISkinManager`
  （方法：`get_Skin` / `Initialise` / `Deinitialise` / `OnInputDeviceChanged`；字段 `<Skin>k__BackingField`）
- **USS 解析/加载**：`SI.Lattice.uss.SIStylesheetParser`（`Parse` / `HandleError`）、
  `SI.Lattice.uss.FileSkinAssetLoader`（`Load` / `LoadTexture` / `LoadFont` / `IsSupportedImage`）、
  `SI.Lattice.uss.ConfinedSkinResolver`、`SI.Lattice.uss.ISkinAssetLoader`、`SI.Lattice.uss.IFontOriginalProvider`
- **样式配置 DTO**：`FM.UI.BindingDrivenStylesheetConfig`、`BindingSelectableStylesheetConfig`、
  `BindingSelectionDrivenStylesheetConfig`、`PanelDrivenStylesheetConfig`、
  `LanguageDirectionStylesheetConfig`、`LanguageNameOrderStylesheetConfig`
- **UXML 绑定**：`SI.Bindable.BindableUxmlEntry`、`BindableUxmlList`、
  `UxmlEventTemplateAttributeDescription`、`FM.UI.FMpediaUxmlEntry`
- **主题**：`UnityEngine.UIElements.ThemeStyleSheet`，字符串常量含
  `ApplyThemeStyleSheet`、`get_ProjectSpecificThemeStyleSheet`、`m_projectSpecificThemeStyleSheet`
- **热重载事件**：`SI.Bindable.Events.ReloadSkinEvent` / `ReloadSkinEventContext`
- **资源引用助手**：`FM.UI.DatabaseObjectImageHelpers_ConvertObjectIDToAddressableID`、
  `ConvertDynamicReferenceToAddressableID`、`SI.Bindable.VisualFunctionLibrary_AssetReferenceToID`
- **ExCSS**：450 个 `ExCSS.*` 类型在 IL2CPP 侧运行，用于解析 USS/CSS 语法
- **裁剪保护**：`link.xml` 164,652 字节，含 51 个 `<assembly>` 与 1,635 个 `<type preserve="all">` 条目，
  保证 UXML 绑定类型与 VisualFunction 不被 IL2CPP 裁剪

`RuntimeInitializeOnLoads.json` 中 `FM.GamePlugin`(9)、`FM.UI`(7)、`SI.Bindable`(5)、`FM.Match`(4)
等以 `loadTypes:4`（AfterAssembliesLoaded）注册 `ContextRegistration` / `PropertyRegistration` /
`FM_GamePlugin_ReferenceRegistration`，说明皮肤/绑定系统的许多类型是在程序集加载后通过反射式注册建立的。

### 5.4 明确回答：FM27 自定义 UI 皮肤 / 面板的精确技术路径

**可替换（在 Addressables 中，热加载）**

1. `ui-styles`（8 个 bundle）：USS 样式表 / ThemeStyleSheet 资源；
2. `ui-visualtreeassets`（6 个）：UXML 布局编译产物；
3. `ui-fonts`(10) / `ui-icons`(6) / `ui-iconspriteatlases`(4) / `ui-backgrounds`(6) / `ui-prematch-backgrounds`(5)；
4. `gamemodules`(7)：模块面板资源；
5. 各类 `ui-*` 单 bundle：`ui-panelids`、`ui-settings`、`ui-tactics`、`ui-tableviews`、
   `ui-globalnavigation`、`ui-visualfunctions` 等；
6. 人物肤色/发型/服装 bundle（属于 3D 角色外观，不属 UI 皮肤）。

替换方式：保持 bundle 内资源的 **address / key** 与 `catalog.bin` 一致（目录哈希随资源变动需同步），
由 `SI.Addressables.Runtime.SIAssetBundleProvider` 加载；`ReloadSkinEvent` 触发刷新。

**不可直接替换（逻辑固化在 IL2CPP 中）**

- `FM.UI.GameUISkinManager` 的皮肤选择/切换状态机；
- `SI.Lattice.uss.SIStylesheetParser` / `FileSkinAssetLoader` 的解析与加载策略；
- `SI.Bindable` 绑定树、UXML 属性描述、VisualFunction 注册；
- `FM.GamePlugin.Bindings.MarshallingWrappers` 的 78 个编组方法与原生入口点；
- 所有 `RuntimeInitializeOnLoads.json` 注册的初始化入口。

**可行路线图（按侵入性从低到高）**

1. **纯资源皮肤**：用 Addressables 替换 `ui-styles` / `ui-visualtreeassets` / 字体/图标 bundle，
   保留 key，复用 `ThemeStyleSheet` 与 `ReloadSkinEvent`。这是官方设计意图支持的方式。
2. **绑定层扩展**：在 UXML 中使用 `SI.Bindable` 已有的 UxmlAttribute / VisualFunction，
   通过 `BindingDrivenStylesheetConfig` 等 DTO 做条件样式——无需改 IL2CPP。
3. **插件桥接**：通过 `FM.GamePlugin` 的 `EventToPlugin` / `InteropChannels` 与
   `MarshallingWrappers` 暴露的数据结构与原生模拟层交换比赛数据；
   这要求实现 `IPluginDataReceiver` 等接口并遵守 `Marshal_*` 的内存布局。
4. **IL2CPP 逻辑修改**：需要改动 `GameAssembly.dll` 中的 C# 编译结果，本工作区规则禁止动态调试/脱壳，
   本报告不提供该路径；且实际游戏中 `game_plugin.dll` 本体未随可见文件提供。

---

## 6. 不确定项与取证边界（明示）

1. T7 / T9 / T10 / T12 / T14 / T22 / T23 / T25 / T26 / T27 表的精确角色尚未最终定名；
   已按 stride 与计数如实给出，未臆测字段含义。
2. `stringLiteralData`(T1) 854,027 字节仅 52 个 NUL，判定为字典/压缩编码，
   **未强行按 UTF-8 解码**；报告中列出的字符串常量均来自主字符串 blob(T2) 的关键字检索，
   逐字可复核。
3. USYM 二进制记录区的每个 i32 字段语义未逐项定名；已确认 magic/version、
   记录区布局（24 字节 stride）与尾部字符串表，并提取全部 6,228 条源码路径。
4. 未观察 `game_plugin.dll` 本体，故不声称其导出函数清单；`GameAssembly.dll` 仅导入 `baselib.dll`。
5. 版本实测为 **39**，与提示中的 v38 不一致；以本地文件为准。

---

## 7. 交付物与复现

```
scripts/t03_verify.py
tracks/t03_il2cpp_unity_bridge/out/metadata_summary.json
tracks/t03_il2cpp_unity_bridge/out/game_plugin_bridge_api.json
tracks/t03_il2cpp_unity_bridge/out/ui_skin_architecture.json
tracks/t03_il2cpp_unity_bridge/out/REPORT.md
tracks/t03_il2cpp_unity_bridge/out/DONE.md
```

复现命令：

```
py -V:3.12 -B scripts/t03_verify.py --build
py -V:3.12 -B scripts/t03_verify.py --selftest
```

`--selftest` 重新从只读源解析全部头部/表/程序集/类型/方法/字段/命名空间/桥接方法/USYM/Addressables
并与 JSON 逐项比对，全部通过则输出 `T03 SELFTEST PASS` 并返回 0。
