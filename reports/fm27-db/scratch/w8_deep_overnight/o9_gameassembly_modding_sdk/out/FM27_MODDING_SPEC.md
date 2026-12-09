# FM27 v27.0.1 Skinning / 汉化 / 资源 Modding 规范（静态证据更新）

## 0. 范围与版本绑定

本版新增直接读取指定安装下 `GameAssembly.dll`、`global-metadata.dat`、`il2cpp.usym`，用项目 `il2cpp_v39.py`、`usym_parser.py` 与 Capstone 解码函数切片及直接调用。三文件的实际 SHA-256 和对应切片位于 `skin_static_disasm.json`。该组哈希与早先 T19 报告所记哈希**不同**，故本规范不混用 RVA；结论只绑定本次读取的 `<game-root>\Football Manager 27 v27.0.1` 三个输入。

未运行游戏、未 attach、未联网、未写游戏目录；无 L4 声明。函数 RVA 是 image-relative。Capstone输出由 `.pdata` RuntimeFunction 范围限制；USYM 方法点可能在函数体内部，多个托管方法也可能共享/落入同一个 native 函数。直接 call/jmp 已收集，但虚调用、委托、反射、接口派发的调用者不可能仅由 direct-call xref 穷尽。

## 1. 皮肤链路：已闭合部分

### 1.1 对象、注册与应用

本次二进制中确认 `FM.Lattice.LatticeSubsystem` 字段包括 `Skins`、`AppliedSkin`、`SkinsChanged`、`StyleSheetProvider`、`m_appliedHandles`、`m_reloadSkinEventCallback`、`m_fontOverrides`、`m_defaultSkinName`；方法有 `Initialise`, `RegisterSkins`, `Reload`, `ReloadSkins`, `SelectSkin`, `ApplySelectedSkin`, `ReleaseApplied`, `CollectOverriddenFamilies`, `ResolvesToAsset`, `ResolveFamilyOriginal`。`FM.Lattice.SkinCatalog` 字段 `m_skinsRoot`, `m_registration`, `m_skins`，方法 `Resolve`, `Rescan`, `CollectSkin`。Catalog 与 subsystem 的发现/应用是两层：扫描候选并构造 skins，选择应用时再处理 stylesheet/resource provider 和加载句柄。

静态调用边中 `LatticeSubsystem.ReloadSkins`（RVA 0x411366）先调内部 helper（0x411DE0），继而进入选择应用路径（0x4104F0）；`SelectSkin`（0x40FDC3）随后进入 `ApplySelectedSkin`/`Resolve`（0x4104F0）。应用逻辑涉及释放旧 applied state、逐项处理 handles、收集 overridden families，并调用 `SI.UI.SetAdditionalStyleSheets`（RVA 0x1965800）一类 UI 样式表桥接。`LatticeSubsystem.Initialise`（0x410DB0）和 `RegisterSkins`（0x4111FE）参与初始化/注册；细粒度 native 指令、被映射的托管方法名和机器码均在 JSON 中。

### 1.2 Skin manifest 和扫描校验

- `FM.Lattice.SkinManifest` 仅有字段 `Name`, `Sheets` 和 `TryParse`；当前二进制 TryParse 方法映射到 RVA `0x4121DD`，函数边界 `0x4121D0–0x41225D`。
- TryParse 调用 `UnityEngine.JsonUtility.FromJson`（VA `0x180BA9880`，USYM source path 为 Unity `JsonUtility.bindings.cs`），将结果写到 out 参数；因此可确认用 Unity JsonUtility 反序列化 JSON，而不是 YAML/XML。metadata 字段/诊断为 `skin.json`, `Name`, `Sheets` 及 “malformed or lists no sheets”。该 native wrapper 本身并未闭合 JsonUtility 对字段大小写/未知字段/默认值的逐项策略；除非另行用独立反序列化实验验证，不作大小写兼容承诺。
- `SkinCatalog.Rescan` RVA `0x411940`，native 范围 `0x411940–0x411DD3`。它先取得目录/注册上下文，利用 `Path.ChangeExtension` 形成 manifest 路径并经文件读/JSON解析；扫描 `Sheets` 集合，拒绝空/缺失输入，逐个将候选 sheet 路径送到 `ConfinedSkinResolver.Create`/`TryConfinePath`。该函数构造扫描结果/跳过结果并更新 catalog 集合。静态 direct-call中未发现它直接调用 `FileSkinAssetLoader.Load`；不要把后续 USS URL资源加载与目录扫描时序混同。
- 本次二进制提供给 managed manifest 的成员仍为 `Name` 和 `Sheets`。空/缺失 Sheets 会导致失败/跳过；`Name` 的必填、重复名冲突、大小写、未知 JSON 字段处理与路径分隔符 JSON 解码策略**仍未通过 serializer 实现/真机闭合**。因此模板仅是探针，不能称已验证 manifest schema。

### 1.3 根路径与优先级：诚实限定

`SkinCatalog` 明确持有 `m_skinsRoot`，`Rescan`/`CollectSkin` 在该根/registration上下文扫描，confine helper 限制 sheet 路径。`LatticeSubsystem.RegisterSkins` 与 Catalog 构造在 USYM/RVA 上存在合并/相邻 native 函数映射，且 root 值由对象/注册上下文传入，不是 `SkinManifest` 自身设置的字段。

**不能从现有静态证据得出一个硬编码完整目录（例如 Documents 路径）**：本次已定位函数中的参数/字段传递，但 root 的上游初始化调用链未形成完整单值数据流；更不能把 `m_skinsRoot` 字段名当成目录路径值。也未证实多目录优先级、同名 skin 选择顺序、覆盖冲突 winner 规则。现阶段规范：将根目录路径/扫描顺序/皮肤优先级标记为 *runtime/config dependent, unknown*，不要宣称“用户文档/安装目录”或“最后一个优先”。

### 1.4 热重载触发与条件

当前 `FM.Lattice.SkinReloadInput` 字段 `s_instance`、`m_action`，方法 `Initialise`、`OnReloadPerformed`。初始化路径观察到对共享单例/动作上下文的条件检查；`OnReloadPerformed`（RVA `0x412424`）的函数体检查 reload 输入/子系统可用性后调 LatticeSubsystem 构造/获取路径。Subsystem提供 `Reload`/`ReloadSkins`，并有 `m_reloadSkinEventCallback`，全局 metadata 有 `ReloadSkinEvent` / `ReloadSkinEventContext`。

可确认存在 reload 输入回调、`m_reloadSkinEventCallback`、Subsystem `Reload`/`ReloadSkins` 及 ApplySelectedSkin 的静态节点；`ReloadSkins` 切片进入 Resolve/应用路径。当前 direct call graph **没有证据证明该路径调用 `SkinCatalog.Rescan`**，所以扫描/注册和选择后重应用应分开描述。初始化/缺失依赖存在短路；无法静态证明键盘按键/用户命令/UI操作等哪个具体事件触发 callback，也不能给出按键、事件过滤器、节流、debounce 或文件 watcher 语义。方法名 `OnReloadPerformed` 不等同于文件热监控。

### 1.5 USS、图片、字体与 UXML 边界

- `FileSkinAssetLoader.Load` (`0x191FBF0`) 分派资源读取，call graph中出现 `System.IO.File.WriteAllText`（具体用途在当前静态数据中未能确定）、`System.IO.Path.GetFileName`、ImageConversion.LoadImage、texture destroy 和 font load 路径。`LoadTexture` (`0x191FB30`) 以 Texture2D/LoadImage 处理图像；`LoadFont` (`0x191F770`) 调用 Typeface/Font 资源与原始 provider 链，字体 asset 更新代码可见。
- `IsSupportedImage` 与 `IsSupportedFont` 位于同一 native 函数切片 `0x191FA60`，实现为对两个字符串/常量候选的 `System.String.Equals`（OrdinalIgnoreCase 参数）。**后缀白名单具体值在当前 metadata usage 槽到 literal 的映射尚未闭合**，因此不把常见 `.png/.ttf` 列表写成此 build 的证实列表。
- `SIStylesheetParser.Parse` (`0x1920310`) 加入解析数据结构并进入 Unity stylesheet parser/decoder；`UssAssetResolver.Invoke` 与 `USSDecoder.AddValues` 在当前 USYM/native 共享范围需以 JSON 的具体方法映射为准；本地资源提供者 `StyleSheetLocalResourceProvider.CanProvide/Provide/Release` 管理资源按 sheet 的解析、供给及释放。resolver 处理 `url(...)`/颜色/变量/图片/字体等若干USS value 分支，精确分支见函数指令。
- UI Toolkit 的 VisualTreeAsset/UXML 解析方法确实存在于 Unity runtime，本次可见 `VisualTreeAssetExtensions.LoadVisualTreeAsset` 等，但没有证据证明 `skin.json Sheets` 接受 UXML 路径，也没有 manifest→UXML 加载边。皮肤 manifest 现证据只指向 stylesheet sheet。**不得把 UXML 当成 skin Sheets 支持格式**。
- confine helper 的真实切片仍只证明 trim 分隔符 + `StartsWith(OrdinalIgnoreCase)` 前缀校验；是否先 `GetFullPath`、symlink/ junction 处理，以及 `..` 在各调用路径如何规范化均未闭合。主动避免绝对路径、穿越、链接和大小写冲突。

## 2. 可运行模板

`o9_modding.py skin-template <output> --name "My Skin"` 在目标输出创建 `skin.json` 与 `styles/main.uss`。结构依据类型/字段元数据，仅用于离线起步，不等价于完整 schema 或加载验收。测试样例在 `minimal_skin/`。

```json
{"Name":"My Skin","Sheets":["styles/main.uss"]}
```

## 3. LTC Patch + 整包 FMF 端到端

### 3.1 格式与 Patch

沿用 T13 证据：LTC `decode_ltc`/`encode_ltc`，条目由 `(key, tag)` 定位；保留原记录 inline variants，除非 patch 明确提供完整 `variants` 数组。entity token `[%entity#slot[-modifier]]`、brace DSL 与富文本标签作为原文保留；工具进行分隔符和 entity/slot 的基本结构校验，不尝试改写语义未知命令。

```json
{"entries":[{"key":233216,"tag":1,"text":"替换文本 [%person#1]"}]}
```

纯 LTC：`py -V:3.12 -B o9_modding.py localize input.ltc patch.json output.ltc [--compress]`
完整 FMF：

```text
py -V:3.12 -B o9_modding.py fmf-patch INPUT.fmf languages/english.ltc patch.json OUT/languages.fmf
```

### 3.2 FMF 实现/保真保证

`fmf-patch` 接入 `fm27game_import/lib/afe_codec.py` 中的 FMF magic、TOC directory parser/serializer、zstd inflater/compressor 与 `assemble`；对 language members 另用 `ltc_codec.inflate_ltc` 读取多帧 + skippable index。流程为：读取 FMF header/TOC → 解出精准 member → LTC patch → LTC 编码闭环 → 按 4096-byte + XXH64 规则重压目标成员 → 更新 TOC member size/offset → 原封保留其他成员压缩帧 → 写新容器到用户指定 output → 重读输出验证 target plaintext 与其他成员 frame。

“无损”具体保证不是压缩字节与发行版一致：被改的 LTC 逻辑必然变化且目标压缩帧会重压；**未改成员的压缩帧逐字节不变**，target readback 明文与 patch 编码结果逐字节一致，TOC 结构重新序列化且合法。FMF 文件总字节不等于原档案（位置/TOC、改动成员帧改变）。不原位覆盖，不改其他成员，不触碰输入。

实际样本端到端验收保存在 `test/languages_o9_probe.fmf`。输入是指定版本的只读 `languages.fmf`，仅修改英文 tag=1 key 233216 到 O9 测试文本；报告记录源/输出 SHA256、大小、目标明文 hash、changed count 和全体其他成员 frame byte-exact 断言。该文件只是测试产物，不应装入游戏。

## 4. UnityFS / Addressables

`bundle-probe <bundle> --list` 列目录；`--cab <entry> --output <独立目录>` 仅提取 CAB。T10 特定小样本的 UnityFS v8 / SerializedFile v22 单对象重压闭环仍不代表通用 bundle 资产替换。纹理需同步 Texture2D 与 `.resS`，音频需 `.resource`/FSB5，字体/样式需改对象引用和序列化数据；Addressables catalog/hash/dependency precedence 及游戏 acceptance 均未打通。当前明确不提供通用替换 API。

## 5. 验收与状态

```text
py -V:3.12 -B o9_modding.py --help
py -V:3.12 -B o9_modding.py --selftest
py -V:3.12 -B o9_skin_static.py   # needs the three read-only build files at the configured path
```

Selftest涵盖 token 结构、LTC byte-exact roundtrip、indexed zstd语义回环、合成 FMF member提取/patch/repack/readback、所有未改 member 压缩帧 byte-exact、配置导入。具体 real FMF样本亦实测通过。留存未闭合事项：完整 root path 单值解析、遍历触发来源/优先级、serializer exact field policy、动态 skin视觉验证、UXML manifest支持、Addressables一般覆盖/资源替换、L4加载。
