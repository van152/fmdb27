# Track T06: `GameAssembly.dll` + `global-metadata.dat` v39 + `il2cpp.usym` 静态符号级逆向与核心子系统协议打穿

## 目标与定位
本任务属于 `<fm27game>` Wave 2「深度打穿」核心攻坚，**不做应用层**。
在 T03 已验证 `global-metadata.dat` v39（143 assemblies / 20,104 types / 143,695 methods / 91,932 fields）的基础上，进一步把 **未加 Denuvo 壳的原生 PE `GameAssembly.dll` (57.13 MB)** 与 **官方完整符号文件 `il2cpp.usym` (83.99 MB)**、**`global-metadata.dat` v39 (15.07 MB)** 三者联合静态逆向，彻底打穿 FM27 Unity 前端的核心代码架构与底层通信协议！

## 严格红线
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`（绝不写入、不启动 `fm.exe`、不动态调试、不对 `game_plugin.dll` 做脱壳/反作弊绕过）。
- 所有输出严格写入 `<fm27game>\tracks\t06_gameassembly_il2cpp\out\`，可复用库写入 `<fm27game>\lib\`，自检脚本写入 `<fm27game>\scripts\t06_verify.py`。
- Python 环境：`py -V:3.12 -B`。先阅读 `<fm27game>\tracks\t03_il2cpp_unity_bridge\out\REPORT.md` 和 `<fm27game>\scripts\t03_verify.py`，直接复用 v39 解析成果。
- 严禁编造任何符号、偏移、结构体字段；全部基于真实二进制解析与交叉验证。

## 具体交付物

### 1. `il2cpp.usym` (83.99 MB) 完整格式解析器（`lib/usym_parser.py`）
- 破译 Unity `USYM` 二进制格式头部、符号表、源码文件表、行号映射表（`address -> (symbol_name, source_file, line_no)`）。
- 统计 `FM.*` / `SI.*` / `SportsInteractive.*` 命名空间下的核心模块分布（源码目录树、函数数量、地址区间）。

### 2. `GameAssembly.dll` (57.13 MB) PE + IL2CPP v39 方法 RVA 映射与 P/Invoke 边界提取
- 解析 `GameAssembly.dll` PE 节表（`.text`, `.rdata`, `.data`, `il2cpp` 等）、导出表、导入表。
- 结合 `global-metadata.dat` v39 与 `il2cpp.usym`（以及 `GameAssembly.dll` 中的 `Il2CppCodeRegistration` / `Il2CppMetadataRegistration` 或 `usym` 符号匹配），建立核心命名空间（`FM.*`, `SI.*`, `Match*`, `Tactics*`, `Skin*`, `Style*`, `Database*`, `Addressables*`, `GamePlugin*`）的方法与原生 RVA 映射。
- **全面提取所有与 `game_plugin.dll` / 原生引擎交互的边界**：
  - 所有 `[DllImport]` / P/Invoke 声明（不仅限于 T03 找到的 84 个，排查全 143 个程序集里全部原生调用、`UnmanagedFunctionPointer` 回调委托、Marshalling 结构体）。
  - 还原关键传参结构体（`StructLayout`、字段类型、偏移/大小推断）。

### 3. 四大核心子系统 C# 类图与协议还原（纯静态元数据 + USYM 源码路径 + 字段/方法签名）
重点提取并输出机器可读 JSON 与中文架构文档：
1. **Match Engine / 3D 回放与 `.pkm` 桥接子系统**：Unity 端如何接收 `game_plugin.dll` 的比赛帧数据、事件、球体物理与球员动画状态（`Match*`, `Playback*`, `SIAnim*`, `Ball*`）。
2. **Tactics（IP/OOP 双阵型）数据模型子系统**：从 C# 类字段与枚举直接还原 FM27 战术角色、职责、心态、指令的官方命名与枚举值（为 T07 `.tac` 语义破译提供黄金交叉印证！）。
3. **UI / Skin / StyleSheets / Addressables 资源加载子系统**：还原 `ui-styles_assets_.bundle`、`USS`/`UXML`、自定义皮肤/主题/字体/图片覆盖机制、热重载或本地覆盖路径（检查是否存在用户目录皮肤/Mod 加载钩子）。
4. **Database / FMF / Save / Network / Licensing 桥接边界**：梳理 Unity 端如何读取 `.fmf` / `.dat` / 存档及关键配置开关。

### 4. 产物与自检（必须完成）
- `<fm27game>\lib\usym_parser.py`
- `<fm27game>\lib\il2cpp_v39.py`（整合可复用的 v39 metadata + PE + usym 联合查询 API）
- `<fm27game>\tracks\t06_gameassembly_il2cpp\out\usym_architecture.json`
- `<fm27game>\tracks\t06_gameassembly_il2cpp\out\native_bridge_full.json`
- `<fm27game>\tracks\t06_gameassembly_il2cpp\out\subsystems_dump.json`（含 Tactics 枚举/字段、Match 桥接类、UI/Skin 加载器类完整定义）
- `<fm27game>\tracks\t06_gameassembly_il2cpp\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t06_verify.py`（支持 `--selftest`，退出码 `0`）。完成后自行运行并确认 `RC=0`。
