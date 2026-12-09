# Track T16: `GameAssembly.dll` 核心子系统静态深度逆向（UI/Skin 加载钩子 + `game_plugin` 完整 C ABI 绑定表 + Match 3D 回放管线）

## 目标与定位
在 T06（`lib/usym_parser.py` + `lib/il2cpp_v39.py`，已打通 `RVA -> 方法名 -> 源文件 -> 行号`）与 T14（`lib/il2cpp_enums.py`，已打通全游戏 2,143 个枚举 / 800 个结构体）之上，本任务直接深入 **未加壳的 `GameAssembly.dll` (57.13 MB) `.text`/`il2cpp`/`.rdata`/`.data`**，做纯离线静态深度逆向，彻底还原三大核心子系统的真实实现细节：

## 严格红线
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`。
- 不启动 `fm.exe`、不动态调试、不碰 Denuvo 保护的 `game_plugin.dll` 加密代码段（仅可静态读取 `game_plugin.dll` 标准未加密 PE 导出表名称用于交叉对照，或完全只分析 `GameAssembly.dll` 侧）。
- 纯离线 Python (`py -V:3.12 -B`)；严禁修改 T06/T14 已有文件。

## 三大攻坚任务

### 1. Unity ↔ `game_plugin.dll` 完整双工 C ABI 绑定协议还原
- 扫描 `GameAssembly.dll` `.rdata` 中的全部 `game_plugin` / `marshalling_` / `si_` / `fm_` 原生导出符号名字符串，并与 T06 的 108 个原生桥接方法、`FM.GamePlugin.AutogenBindings`、以及（如可只读解析 PE 导出表）`game_plugin.dll` 导出函数名做精确交叉对齐！
- 还原 Unity → Plugin（命令/事件发送 `EventToPlugin`、`UiRecordID`）与 Plugin → Unity（回调、数据推送、`SI.Bindable` 绑定更新）的完整双工通信架构与结构体清单。

### 2. UI / Skin / User Folder / Addressables 本地覆盖加载机制全解
- 在 `GameAssembly.dll` 字符串池、USYM 源码路径与 `FM.UI` / `SI.UI` / `Addressables` 类方法里，全面追踪：
  - 所有本地路径常量与配置开关（`skins`, `graphics`, `panels`, `languages`, `tactics`, `editor data`, `matches`, `games`, `user_folder`, `StreamingAssets`, `config.xml`, `StyleSheet`, `ThemeStyleSheet`, `override`, `mod`）。
  - 还原 FM27 启动与加载 UI 样式表/皮肤/图形覆盖的精确类调用链与优先级，实证回答「FM27 原生支持哪些用户目录覆写、哪些必须走 `.bundle` 替换」。

### 3. `FM.Match` 3D 回放引擎与 `SIAnim` 动画驱动静态协议
- 基于 T06 的 1,308 个 `FM.Match` 方法与 T14 的 `FM.Match.*` / `SI.MatchTypes.*` 枚举，完整梳理 Unity 端接收比赛帧（球坐标/旋转/状态、22 名球员坐标/朝向/动作 ID、裁判、镜头、事件播报、球场天气）的核心数据类、字段清单与 `SIAnim` 驱动接口。

## 交付物与自检
- `<fm27game>\tracks\t16_gameassembly_deep_re\out\gameplugin_abi_protocol.json`
- `<fm27game>\tracks\t16_gameassembly_deep_re\out\ui_skin_mod_hooks.json`
- `<fm27game>\tracks\t16_gameassembly_deep_re\out\match_3d_playback_schema.json`
- `<fm27game>\tracks\t16_gameassembly_deep_re\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t16_verify.py`（支持 `--selftest`，退出码 `0`）。完成后自行运行确认 `RC=0`。
