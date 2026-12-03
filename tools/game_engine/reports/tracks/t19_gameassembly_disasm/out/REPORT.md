# T19 — GameAssembly x64 静态分析：Lattice、Match 与 Tactics

## 1. 取证方法与边界

- 只读离线分析 `GameAssembly.dll`、`global-metadata.dat` v39、`il2cpp.usym` v2；没有启动游戏、动态调试或读取 `game_plugin.dll`。
- GameAssembly SHA-256：`8b5707a924a6c8cb493cd67bc620be25a456ae5dc6b6f313f3f1d4f70fdeb552`；metadata：`a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd`；USYM：`cd1c31ca5d86538ddc2d7eee5ac2e4e59ab3ce5be1056f5ba0dc3670caaa0f1b`。
- PE `.pdata` 中 AMD64 RuntimeFunction `177,439` 条边界作为函数切片依据。USYM 方法 RVA 表示源/方法映射点，不保证是函数入口；机器码调用目标依 relative displacement 计算，RIP 相对目标按 `next_ip + disp32` 解出。
- 产物中有 `351` 个已切片函数、`2674` 条 direct call/jmp 记录，含字节序列、RVA、函数范围与 `.rdata`/`.data` 归属。间接 vtable/delegate 调用保留为间接，不强行补边。

## 2. Lattice 官方皮肤与本地资产 loader

### 2.1 静态结构 / manifest

- `FM.Lattice.SkinCatalog` metadata 声明字段顺序：`m_skinsRoot, m_registration, m_skins`；方法包括 `Resolve`、`Rescan`、`CollectSkin`。对应 USYM RVA、源文件行、`.pdata` 起止区间见 `lattice_skin_loader_re.json`。
- `FM.Lattice.SkinManifest` 声明字段顺序：`Name, Sheets`，且有 `TryParse`。全局 IL2CPP string-literal 表中存在 `skin.json`；同表另有 `[Skins] Failed to parse skin.json: ` 和 `skin.json is malformed or lists no sheets` 诊断文本。由此可确定 manifest 文件名、类型字段名以及有 sheets 相关校验/失败路径。
- `Name`、`Sheets` 是 metadata 字段名，能作为候选序列化成员名；仅凭这些信息不能证明 JSON serializer 的大小写/缺省值策略，更不能推出 YAML/XML 格式。完整 literal index、数据表 offset 与方法切片见 JSON。

### 2.2 文件加载、扩展名和解析器

- `SI.Lattice.uss.FileSkinAssetLoader` 有 `Load`、`LoadTexture`、`LoadFont`、`IsSupportedImage`、`IsSupportedFont`；这些方法的 native RVA 与代码切片见 callgraph。`IsSupportedImage` / `IsSupportedFont` 的 USYM 映射落入相同 `.pdata` 代码范围，不能仅按两个托管名推断两套不同 native 实现。
- 全 metadata literal 表确实含 `.jpeg, .jpg, .otf, .png, .ttf`。这些是**字符串池证据**；`IsSupportedImage/IsSupportedFont` 调用 `System.String.Equals` 并引用 `.data` metadata-usage 槽，但该槽到 literal index 的映射尚未闭合，因而不会把上述后缀当成已证实的 predicate 白名单。`Load` 切片可见 `UnityEngine.Texture2D` 构造及 `ImageConversion.LoadImage` 调用。
- `SIStylesheetParser.Parse`、`UssAssetResolver.Invoke` 与 `StyleSheetLocalResourceProvider.Provide/CanProvide` 代码边界亦被切片；日志字面量可核验“skin sheet/asset decode/read”错误路径。

### 2.3 沙箱与热重载链

- `SkinCatalog.Rescan` 的机器码在 `0x41DAD3` 调 `System.IO.File.Exists`，在 `0x41DAF8` 调 `SkinManifest.TryParse`；之后对 sheets 项逐个调用 `ConfinedSkinResolver.TryConfinePath`（`0x41DBE6`），成功后再次 `File.Exists`（`0x41DBFA`），再进入本地加载/缓存路径。`SkinReloadInput.OnReloadPerformed`（`0x41E540-0x41E57E`）先取 subsystem，再调用 `0x41D4B0`。
- `TryConfinePath/IsWithin` 共用 `0x194F990-0x194FB15`。反汇编可见对两字符串分别调用 `String.TrimEnd(char[])`，各自拼接分隔符，再以 `System.String.StartsWith` 作前缀比较；调用前 `r8d=5`（`StringComparison.OrdinalIgnoreCase` 的枚举值）。这证明 helper 做词法边界前缀检查，阻止 `root` 与 `root2` 这种 sibling-prefix 混淆；该函数本身未见 `Path.GetFullPath`/realpath，故 `..` 折叠、符号链接和调用方是否先规范化仍未知。完整代码引用与偏移在 JSON。
- T16 也明确未证明完整目录优先级或通用 Addressables 覆盖 precedence。

## 3. `FM.Match` / `SI.Match` / `SI.Anim` 回放帧管线

- T16 metadata 结构证据把流程分为 setup/identity（`PluginMatchSetup`、`MatchInfo`、`UniqueIds`、`MatchEntitySetup`）、playback state（`MatchState`）、事件/评论（`MatchEventsUpdate`、`MatchEvent`、`StopTimeInfo`）、3D/动画（`MatchObjectState`、`BallContact`、`BallVelocity`、`SI_Match_Anim_IMatches`、`SI_Anim_ICharacters`）及 playback accessor。
- 本次将 `MatchPlaybackController`、`Match3DBuilder`、`Match3DAnimation`、commentary/event/frame types 与 native-wrapper method tables 定位至 USYM RVA，并按 `.pdata` 切片 `Initialise/Start/Update/LateUpdate/OnEventFromPlugin`、`Match3DAnimation.MatchTick`、`GetBallWorldTransform/GetEntityWorldTransform/UpdateToTime/GetObjectsStates` 等相关实现。`Match3DBuilder.MatchTick` 有 USYM RVA `0x450060`，但不落入有效 `.pdata` 范围，故不伪造它的函数边界或调用体。具体实边、目标函数及 RIP 引用见 `match_tactics_callgraph.json`。
- Wrapper 名称确有 `GetBallPosition`、`GetBallWorldTransform`、`GetEntityWorldTransform`、`RequestMatchEventsUpdate`、`Tick`、`SI_Match_Anim_IMatches_UpdateToTime/GetObjectsStates` 等；这些名称证明托管访问边界，不等于解释了原生缓冲区 ABI。
- 不宣称固定 22 人帧数组、不把 `BallContact.position` 当连续球坐标帧，也不把 managed 字段顺序当作 native byte offset。字段 tag/顺序与尚缺 offset 的状态都显式保留。

## 4. `FM.UI` Tactics 槽位 / 角色 / 指令桥接

- metadata enum 对 `TacticMentalities`、`TacticalStyles`、`Formation`、`PlayerInstruction`、`InPossessionRole`、`OutOfPossessionRole`、`TeamInstructionPhaseID`、`TacticTeamInstructions` 等字段默认值作原始解码；无可靠解码值不臆造。enum 表和选定 UI 类型/事件上下文字段见 JSON。
- `RoleOptionEvent/Context`、`TacticTeamSelectionDropdownEventContext`、`TacticsPositionButtonEventContext`、`ModifyTacticEventContext`、`QuickChangeTacticInstructionEventContext`、`RevertPlayerInstructionsEventContext` 公开的字段包含 `PositionMask`、`InPossession`、`TeamSelectionIndex`、`Data` 等桥接载体；`TacticActiveSectionTrackerModule.ReadTactic/ReadSubCard`、`TacticRoleMenuModule` callback 与相关事件上下文 native 函数边界列入调用图。
- T15 独立 TAC 产物确认了 24-byte slot child record：3 个 big-endian u32 mask、固定 `02 02`、8 个零字节与 `FF 00`；15-byte suffix 的 8-byte tail 是高置信 bit-structured candidate，但具体低位到 `InPossessionRole/OutOfPossessionRole/PlayerInstruction` 的一一映射仍属 hypothesis。此 TAC 证据不自动证明 GameAssembly 将相同字节逐字传入 plugin。
- 可确认 Unity 托管侧有 event/context、`EventToPlugin`/channel 与 wrapper 命名边界；无法仅靠当前静态数据证明每一个 tactic enum/bitmap 的 native packing/calling convention 或 plugin 内部处理。`game_plugin.dll` 代码没有被读取。

## 5. 复现与验证

```text
py -V:3.12 -B scripts/t19_verify.py --build
py -V:3.12 -B scripts/t19_verify.py --selftest
```

自检重新校验输入 hash、USYM method→RVA→`.pdata` 函数定位、输出内每条 direct relative call/RIP 位移与原始 GameAssembly 字节一致，并以无外部依赖的合成指令验证 fallback 解码器。所有输出仅位于 `tracks/t19_gameassembly_disasm/out/`；新增 probe 位于 `lib/x64_static_probe.py`。
