# Track T19: `GameAssembly.dll` 关键子系统静态 x64 反汇编还原（Lattice 皮肤加载器 + Match 3D 帧管线 + Tactics 映射）

## 工作风格指令
- **放开手脚、直接切入未加壳的 `GameAssembly.dll` (57.13 MB) `.text`/`il2cpp`/`.rdata` 静态 x64 指令流与交叉引用分析！**
- 纯离线 Python (`py -V:3.12 -B`)；可直接用纯 Python 写轻量 x64 RIP-relative 指令/call/lea/mov 解码器（或若环境已装 capstone 可选使用，但 `--selftest` 必须零外部依赖可跑通）。
- 直接复用 T06（`lib/usym_parser.py`, `lib/il2cpp_v39.py`）、T14（`lib/il2cpp_enums.py`）和 T16（`tracks/t16_gameassembly_deep_re/out/*.json`）。绝不启动游戏、不动态调试、不碰 `game_plugin.dll` 加密段。

## 三大静态反汇编攻坚目标

### 1. Lattice 官方皮肤与本地资产加载器静态还原（最高价值！）
- 从 T16 找到的精确 RVA 与类型切入：`SkinCatalog`, `SkinManifest`, `SkinReloadInput`, `FileSkinAssetLoader`, `ConfinedSkinResolver`, `StyleSheetLocalResourceProvider`, `SIStylesheetParser`, `UssAssetResolver`, `FM.UI.GameUISkinManager`。
- 通过 `il2cpp.usym` 定位上述类全部方法在 `GameAssembly.dll` 中的精确 RVA 区间，做静态 x64 RIP-relative 引用分析（`lea reg, [rip+disp]`、`call rel32`）与元数据字段/属性/字符串引用还原：
  - 精确还原 `SkinManifest` / `SkinCatalog` 的字段结构、JSON/YAML/XML 序列化键名、文件路径拼接逻辑、允许的文件扩展名、以及 `ConfinedSkinResolver` 的沙箱约束与热重载触发链！
  - 给出**基于静态机器码与元数据的 FM27 官方 Lattice Skin 规范还原**。

### 2. `FM.Match` 3D 回放与帧同步管线静态还原
- 定位 `FM.Match` / `SI.Match` / `SI.Anim` 中核心帧更新/球体位置/球员变换/事件派发方法（如 `MatchPlayback*` / `Ball*` / `Player*` / `Commentary*`），通过 USYM 函数边界 + 静态调用图（call graph）+ 结构体字段偏移，还原 Unity 端消费 `game_plugin` 比赛帧数据到 3D 渲染与 `SIAnim` 动画驱动的完整调用链。

### 3. `FM.Tactics` 槽位 / 角色 / 指令桥接逻辑静态还原
- 定位 `FM.UI` / `FM.Tactics` 中读写 `TacticMentalities`、`InPossessionRole`、`PlayerInstruction`、`Formation` 与 `TacticalStyles` 的关键方法，通过调用图和常量/字段引用，核验 Unity 前端如何把枚举/位图传递给底层 `game_plugin` 通道。

## 交付物与自检
- `<fm27game>\lib\x64_static_probe.py`（纯 Python 轻量 x64 RIP-relative / call / string-ref / function-slice 静态分析库）
- `<fm27game>\tracks\t19_gameassembly_disasm\out\lattice_skin_loader_re.json`
- `<fm27game>\tracks\t19_gameassembly_disasm\out\match_tactics_callgraph.json`
- `<fm27game>\tracks\t19_gameassembly_disasm\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t19_verify.py`（支持 `--selftest`，独立验证 RVA 定位、x64 静态调用图提取与 `SkinManifest`/Match/Tactics 还原一致性，退出码 `0`）。完成后自行运行确认 `RC=0`。
