# T16 — GameAssembly 双工 ABI、UI/Skin 与 Match 3D 静态深度逆向

> 只读源 `<steam-lib>\steamapps\common\Football Manager 27`；使用 `py -V:3.12 -B`；未启动游戏、未动态调试。`game_plugin.dll` 只读 PE 导出**名称表**，不读代码、入口 RVA 或节内容。每个 JSON 都由 `scripts/t16_verify.py` 从静态输入重建并自检。

## 1. 取证基线与方法

- `GameAssembly.dll`：59,904,472 bytes，SHA-256 `8b5707a924a6c8cb493cd67bc620be25a456ae5dc6b6f313f3f1d4f70fdeb552`；`.rdata` 字符串扫描限 ASCII NUL 终止、最短 4 字节，记录 raw file offset 与 RVA。
- `global-metadata.dat` / `il2cpp.usym` 的 SHA-256 分别为 `a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd` / `cd1c31ca5d86538ddc2d7eee5ac2e4e59ab3ce5be1056f5ba0dc3670caaa0f1b`。托管方法/类型/USYM 来自 T06 验证工具 `UnityFrontend`；结构字段/枚举来自 T14 的 800 条类型/字段记录及枚举产物。
- `game_plugin.dll`：脚本只 seek 读取定位 PE 导出名称所需的头部/节映射、导出名称数组与具名字符串；不读取整个 DLL、不取导出 RVA/序数/机器码、不计算 DLL 全文件 hash。具名导出数为 284。

## 2. Unity ↔ Plugin 双工 C ABI

### 2.1 可观察边界

T06 记录托管侧原生桥接方法 **108**（`Marshal_*` **99**），自动生成 marshalling 类型 **109**；本脚本另从 global-metadata 直接展开每个 `_NativeWrapper` 的完整方法名表，避免 T06 展示层的 24 项截断。本次在 `.rdata` 命中 182 个 `game_plugin` / `marshalling_` / `si_` / `fm_` 名族字符串；从 plugin 导出表读出 284 个名称，其中 180 个与 `.rdata` 名称精确相同（例如 `game_plugin__fm__gameplugin__i_game_plugin_handle_input_method_change`、`game_plugin__fm__gameplugin__i_game_plugin_initialise`、`game_plugin__fm__gameplugin__i_game_plugin_open_channels`、`game_plugin__fm__gameplugin__i_game_plugin_perform_channel_actions`、`game_plugin__fm__gameplugin__i_game_plugin_send_event`、`game_plugin__fm__gameplugin__i_game_plugin_send_sicore_event`、`game_plugin__fm__gameplugin__i_game_plugin_shutdown`、`game_plugin__fm__gameplugin__i_game_plugin_tick`）。完整偏移、RVA、名称及未匹配项见 `gameplugin_abi_protocol.json`。

### 2.2 双向方向

- **Unity → plugin（托管发起）**：导出名称存在 `i_game_plugin_initialise/shutdown/tick/send_event/send_sicore_event/open_channels/perform_channel_actions/update_channel_data/handle_input_method_change`；T06/T14 元数据可见 `EventToPlugin`、`EventToPluginContext`、`EventToPluginBoundIdContext`、`UiRecordID` 等数据类型/字段。这里只把符号与字段清单作为接口证据，不把名字扩张成未经验证的参数 ABI。
- **plugin → Unity（回调/数据返回）**：导出名称存在 `IPluginDataReceiver_*_set_func_ptr`，托管端有逆向 P/Invoke delegate 类型；结合 T06 `InteropDataHandler.BindingTree`、`OnBindingTreeOnOnChanged`、`UpdateChannel`、`OnChannelDataChanged`，可确认回调注册与绑定树更新的托管边界。
- **layout**：`*_layout_signature`、`*_pod_signature` 名称以及 `*_Extras.CheckLayoutSignature` 显示生成绑定具备布局一致性校验入口；T06 列出的 9 个 marshalling wrapper struct 与本次从 metadata 展开的全部 `_NativeWrapper` 方法表见 JSON。当前证据没有给出字段字节偏移、具体 calling convention、native 参数宽度或完整签名，故不输出虚构的 C struct 布局。

### 2.3 取证边界

`GameAssembly.dll` 的 import 表不含 `game_plugin.dll`（T06 已验证），所以可见的是 Unity/IL2CPP 的包装器、字符串和 plugin 的公开导出名，不能据此还原插件内部实现。导出名只读扫描，不对 Denuvo 段做任何操作。

## 3. UI / Skin / 用户目录 / Addressables

### 3.1 实证 hook

元数据与 T03 USYM 源路径指向 `SkinCatalog`、`SkinManifest`、`SkinReloadInput/Report`、`StyleSheetLocalResourceProvider`、`FileSkinAssetLoader`、`ConfinedSkinResolver`、`SIStylesheetParser`、`UssAssetResolver`、`FM.UI.GameUISkinManager`、binding/language/panel stylesheet config。`SkinCatalog` 具有 `Resolve/Rescan/CollectSkin`，`FileSkinAssetLoader` 具有 `Load/LoadTexture/LoadFont/IsSupportedImage/IsSupportedFont`，`ConfinedSkinResolver` 具有 `TryConfinePath/IsWithin`；具体 RVA 与能关联到 USYM 的源码路径/行号见 `ui_skin_mod_hooks.json`。源码路径可定位到 Lattice `SkinCatalog.cs`、`SkinReloadInput.cs`、`FileSkinAssetLoader.cs` 和 `ConfinedSkinResolver.cs`。

### 3.2 文件覆盖能力：不把“存在字符串”误写成“支持覆盖”

GameAssembly `.rdata` 对目标关键词的命中计数（均为字符串子串匹配，不等同于运行时分支）：`skins=0`、`graphics=153`、`panels=0`、`languages=0`、`tactics=0`、`editor data=0`、`matches=15`、`games=1`、`user_folder=0`、`StreamingAssets=1`、`config.xml=0`、`StyleSheet=0`、`ThemeStyleSheet=0`、`override=26`。另附 metadata string pool 的独立扫描结果；零命中只表示该字符串字面量未命中，不证明没有动态拼接路径。

安装目录 `data/game_simulation/templates` 实际包含 user/shared_user_folder 的 `editor data`、`games`、`matches` 模板，以及 `user_folder/languages/example.zip`、`user_folder/crash dumps`；其 `config.xml` 包含 `dont_scan` / `dont_recurse` 配置。它们支持的是模拟数据/用户目录布局结论，不能直接等同于 UI 素材覆盖路径。

### 3.3 UI 资源交付路径和保守优先级结论

`fm_Data/StreamingAssets/aa/StandaloneWindows64` 实际 bundle 数 537，T03 catalog 计数 537；相关 bundle 组：
- `graphics`：1 bundle
- `ui-backgrounds`：6 bundle
- `ui-bounds`：1 bundle
- `ui-calendar`：1 bundle
- `ui-credits`：1 bundle
- `ui-datacollections`：1 bundle
- `ui-dynamiccardcollections`：1 bundle
- `ui-factoryxml`：1 bundle
- `ui-fonts`：10 bundle
- `ui-globalnavigation`：1 bundle
- `ui-icons`：6 bundle
- `ui-iconspriteatlases`：4 bundle
- `ui-mainmenu-assets`：1 bundle
- `ui-managercreation`：1 bundle
- `ui-managercreationimages`：1 bundle
- `ui-match`：1 bundle
- `ui-panelids`：1 bundle
- `ui-prematch-backgrounds`：5 bundle
- `ui-settings`：1 bundle
- `ui-staticdataentries`：1 bundle
- `ui-styles`：8 bundle
- `ui-tablefactories`：1 bundle
- `ui-tableviews`：1 bundle
- `ui-tacticalanimations`：1 bundle
- `ui-tactics`：1 bundle
- `ui-textures`：1 bundle
- `ui-tifo-icons-controller-keyboard`：1 bundle
- `ui-tileslayouts`：1 bundle
- `ui-visualfunctions`：1 bundle
- `ui-visualtreeassets`：6 bundle

可证实的 hook 包含本地 skin 文件资源 loader、受限 resolver、USS parser，以及按 binding/selection/language/panel 状态处理 stylesheet 的组件。Addressables/catalog 提供内置 UI 资源集合。现有静态数据**没有证明完整的目录搜索优先级或通用 Addressables 覆盖 precedence**，因此报告不臆造启动调用链，不声称任意图标、UXML、字体或背景均能靠本地文件替换。证据不足的 skins/graphics/panels/tactics 路径结论列在 JSON 的 `override_conclusion.not_proven`。

## 4. Match 3D 回放与 SIAnim

T06 的 USYM 统计给出 `FM.Match` 1,308 个不同方法；此产物把 managed controller、T14 中 SI.Match/SI.Anim 字段类型记录（含 enum 项）和匹配枚举按原始声明输出。重点托管端类型包括 `FM.Match.MatchPlaybackController`、`Match3DBuilder`、`Match3DAnimation`、`MatchScene`、`MatchFrame`、`FM.UI.MatchStateCache`；T14 可见的数据类型样例：`SI.Anim.CharacterID`、`SI.Anim.LOD`、`SI.Anim.Sample`、`SI.Anim.ObjectID`、`SI.Anim.HeldObjects`、`SI.Anim.OnPlayableCreateEvent`、`SI.Anim.OnPlayableDestroyEvent`、`SI.Anim.OnPlayableBehaviourPlayEvent`、`SI.Anim.OnPlayableBehaviourPauseEvent`、`SI.Anim.CharacterSkeleton`、`SI.Anim.CharacterAnimation`、`SI.Anim.CharacterSample`、`SI.Anim.Character`、`SI.Anim.CharacterClip`、`SI.Anim.CharacterClipPlayable`、`SI.Anim.CharacterStateBehaviour`、`SI.Anim.TeamResult`、`SI.Anim.Role`（完整字段顺序与 raw type tag 见 JSON）。Playback wrapper 的完整托管方法表还明确包括 `GetBallPosition`、`GetBallWorldTransform`、`GetEntityWorldTransform`、`GetCameraFocalPoint`、`RequestMatchEventsUpdate`、`RequestMatchStopTimeInfosUpdate` 与 `Tick`；这些是 accessors/操作名，并不解出返回缓冲区布局。

静态数据流可以落到如下接口层次：

1. **setup**：`SI.Match.PluginMatchSetup` 的 `entityCount`；`MatchInfo`、`UniqueIds`、`MatchEntitySetup` 和 stadium/environment/lighting/weather setup 结构。
2. **playback cursor/state**：`SI.Match.MatchState` 中 time slice、catch-up、time/injury、比分、时钟、事件更新尺寸和 stop-time 更新尺寸；`MatchEventsUpdate` 给出 `FirstEventIndex` 与 `TacticalChange`。
3. **events/commentary**：`MatchEvent` / `StopTimeInfo`，配合 `FM.Match.MatchEventData/List` 与控制器的 `OnEventFromPlugin`。
4. **3D/SIAnim**：`MatchObjectState(transform, visible)`、`BallContact(time, position, id)`、`BallVelocity(incoming, outgoing)`；`IPluginMatchPlaybackInterface` 有 playback initialization/data update/tick，`SI_Match_Anim_IMatches` 有 `UpdateToTime`、`GetObjectsStates`、`UpdateNetsToTime` 等，`SI_Anim_ICharacters` 暴露创建/角色骨架/LOD/动作相关接口。
5. **摄像机/环境**：`CameraFocalPoint(position,type)`、FM.Match Camera 类，以及 setup 级 `MatchLightingAndWeatherSetup` 字段。

### 4.1 明确未知，而非伪造“全帧表”

`entityCount` 是变量字段，证据没有固定 22 的常量/数组；因此不宣称固定 22 球员包。托管声明也没有完整的每帧球员 position/orientation/action ID 映射表。`MatchObjectState.transform` 不足以确定对象 ID 索引关系；`BallContact.position` 不是连续球坐标帧字段；天气为 setup 配置证据而非每帧更新证据。T14 `type_tag` 原样保留但没有在本任务中解码成 native 大小/偏移。

## 5. 复现与验证

```text
py -V:3.12 -B scripts/t16_verify.py --build
py -V:3.12 -B scripts/t16_verify.py --selftest
```

自检会重新解析 GameAssembly、global-metadata、USYM 和 game_plugin 的**导出名称表**，与 T06/T14/T03 上游证据重建三个 JSON 及本报告，逐项比较输出；任何源文件缺失、结构/名称/计数变化或产物不一致都会非零退出。`game_plugin.dll` 仅读导出名；未触碰其代码实现。
