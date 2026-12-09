# O9 — FM27 Skin / Localization / Resource Modding：更新报告

## 交付目录

`scratch/w8_deep_overnight/o9_gameassembly_modding_sdk/out/`

- `o9_modding.py`：CLI，支持 LTC patch、完整 FMF member patch/repack、皮肤模板和 UnityFS probe。
- `o9_skin_static.py`：离线读取三份输入，用 `UnityFrontend`（`il2cpp_v39.py` + `usym_parser.py`）和 Capstone 输出指定方法函数/直接调用证据。
- `skin_static_disasm.json`：本次 v27.0.1 文件哈希、47 个相关 metadata 类型记录、299 个与 Skin/UI Toolkit 相关 method 命中、191 个 native function 切片（含指令与直接 call/jmp）和相关 direct callsite。
- `FM27_MODDING_SPEC.md`：更新后的皮肤加载/应用/回调/USS/manifest 与 LTC/FMF规范，明确推断边界。
- `test_patch.json`、`test/languages_o9_probe.fmf`：真实 read-only 安装源生成的独立端到端测试产物。
- `minimal_skin/`：模板生成样例。
- `DONE.md`：验收摘要。

## 1. 静态反汇编进展

本次使用版本目录 `<game-root>\Football Manager 27 v27.0.1` 只读文件；哈希为：

- `GameAssembly.dll`: `a170a2f91ae210b8bef8aafb0273d397bae8090b7f5ab85dabbf125472e0d1c6`
- `global-metadata.dat`: `774da150861300aa49ffc462f40b7798a82da1aa664b647babf32faab649d0ed`
- `il2cpp.usym`: `9fe811d34db04f537adcf2eda1305f34b36ea7dbaf39f27d48efe4f122a58df0`

这些 hash 不同于较早 T19 报告所记录哈希；本报告以本次指定版本二进制切片为准。新定位 LatticeSubsystem 的初始化、注册、选择、重载、资源 override 与 provider 链；精确 RVA、`.pdata` 边界、反汇编指令和 direct calls 在 `skin_static_disasm.json`。发现包括：`SkinCatalog.Rescan` 0x411940、`SkinManifest.TryParse` 0x4121D0、`SkinReloadInput.OnReloadPerformed` 0x412420、`LatticeSubsystem.ReloadSkins` 0x411360、`SelectSkin` 0x40FD3B、应用逻辑 0x4104F0、FileSkinAssetLoader `0x191FBF0` / USS parser `0x1920310`。TryParse 调用 `UnityEngine.JsonUtility.FromJson`（VA `0x180BA9880`，由 USYM `JsonUtility.bindings.cs` 映射）这一点已从二进制调用地址与 USYM闭合。

**已闭合**：manifest 字段名、JsonUtility.FromJson 反序列化边界和空/无 sheet reject 路径、Rescan 中的 path confinement、应用时管理 handles/override families、reload/reapply节点、图片/font/USS pipeline 的主要 native 节点。没有证据证明 Rescan 直接调用 FileSkinAssetLoader.Load，也没有证据证明 reload 操作本身会重新调用 `SkinCatalog.Rescan`；扫描、资源提供和重应用不混为一条已证实链。

**仍不能诚实宣称已闭合**：全绝对 skin root 的来源值及上游唯一初始化链、目录/同名优先级胜出规则、reload 的具体用户输入/事件筛选、JSON serializer 对大小写/未知/缺省属性的精确策略、完整扩展名 allowlist、UXML 是否可作为 skin sheet、路径 canonicalization 与 symlink 防护。静态 direct-call扫描得出 2 个对本次选定 native 目标地址的直接 xref；大量调用是虚调用/回调/泛型共享，而非 direct call，不能称为所有动态调用者。文档明确保留这些项，不猜测。未运行/attach 游戏，L4=0。

## 2. languages.fmf 真实端到端闭环

用 `afe_codec.py` 的 FMF v8 TOC parsing/serialization 和 archive assembly，以及 `ltc_codec.py` 的多帧 LTC 解包/编码。针对 `languages.fmf` 中独立 member 做修改并重建 TOC；其他成员的压缩帧保持原始 bytes，不解压重压。目标 `.ltc` 用 4096-byte zstd frame + index重压，回读输出并逐字节比较新目标明文。

真实源只读：`<game-root>\Football Manager 27 v27.0.1\data\game_simulation\languages.fmf`。

- Member总数 26；选择 `languages/english.ltc`。
- 修改 tag=1 / key=233216 一条；Patch 是 O9 测试文本（只写测试输出）。
- 源大小 209,154,473 B，源 SHA256 `0806a8074d0ddc14319f37d76f77f49d35d9c98e3544274e009a390e699a5b11`。
- 输出 `test/languages_o9_probe.fmf` 210,063,656 B，SHA256 `9a2cc0716261df2d996623f3c054a9a1e9742ce9d7442a84c17c1b49a551357c`。
- 目标 plain SHA256 `b1a09e7252a98641214cda8612743de1f35599890c9021e8d20dfddd0dd9ebb3`；readback exact通过，25个未改成员frame逐个byte-exact通过。
- 源大小与较早 T05快照数值不同；这是另一个本次实际只读文件，不混淆来源。

此处“无损重打包”是**目标成员之外所有压缩帧字节保持完全不变**，目标明文逐字节符合 LTC 编码；FMF TOC与偏移更新、目标压缩帧改变，故整体 FMF 不会与源文件字节相同。输出完全在本任务 out/test 下；游戏路径未写。

## 3. 验收

已执行：

```text
py -V:3.12 -B scratch/w8_deep_overnight/o9_gameassembly_modding_sdk/out/o9_modding.py --selftest
O9 selftest OK: tokens, LTC exact roundtrip, indexed Zstd, synthetic FMF extract-patch-repack-readback, untouched frames exact, config import
```

`--help` 可运行。自检包含合成 FMF 完整 member提取→差分改写→TOC重建→回读，以及未改member压缩帧精确相等。真实 archive端到端额外验证见上节。

执行边界：没有对 `<game-root>\`、用户真实文档或 archive源进行写入；未运行游戏。UnityFS通用序列化资源替换/FSB5/Addressables catalog override仍属于 held，不把 probe包装成已实现。
