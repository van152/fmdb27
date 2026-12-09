# Track T14: `global-metadata.dat` v39 全量枚举值（`fieldDefaultValues`）与核心结构体/字段签名全解

## 目标与定位
在 T06 已完成 `lib/il2cpp_v39.py` 与 `lib/usym_parser.py` 的基础上，本任务把 **`global-metadata.dat` v39** 的剩余核心元数据表彻底打穿：
1. 破译 `fieldDefaultValues`、`fieldAndParameterDefaultValueData`、`parameters`、`properties`、`events`、`customAttributes` 等元数据表结构（适配 Unity 6.3 v39）。
2. **提取 FM27 全游戏所有 `enum`（尤其是 `FM.*` 和 `SI.*` 命名空间）的精确 `枚举成员名 → 真实整数值` 完整字典！**
   - 重点覆盖：Tactics（角色 Role、职责 Duty、心态 Mentality、指令 Instruction、阵型 Formation、IP/OOP 状态）、Match（比赛事件类型、球状态、球员动作/状态、3D 镜头/回放）、Positions/Attributes、UI/Skin/Theme、Database/Entity/Competition、SIAnim、GamePlugin 消息与错误码。
3. **提取 `FM.GamePlugin` / `SI.Marshalling` / `FM.Match` / `FM.Tactics` 核心值类型结构体（`struct`）的完整字段列表与类型签名**，结合 `GameAssembly.dll` `.rdata`/`.text` 静态常量，还原前后端桥接的核心枚举与数据结构。

## 严格红线
- 只读：`<steam-lib>\steamapps\common\Football Manager 27`。
- 纯离线 Python (`py -V:3.12 -B`)；直接复用 `lib/il2cpp_v39.py` 与 `lib/usym_parser.py`（不得破坏 T06 已验证接口，新增能力写入 `lib/il2cpp_enums.py`）。
- 严禁编造任何枚举值或偏移；每一个整数值必须通过 `fieldDefaultValues` 真实二进制解码得出，并交叉验证至少 3 个已知标准 Unity/System 枚举（如 `System.DayOfWeek` = 0..6、`UnityEngine.KeyCode` 等）作为铁证！

## 交付物
- `<fm27game>\lib\il2cpp_enums.py`（v39 `fieldDefaultValues` + `defaultValueData` + 枚举全量提取器）
- `<fm27game>\tracks\t14_il2cpp_enums_types\out\all_fm_si_enums.json`（全部 `FM.*` / `SI.*` 枚举完整 `name -> value` 字典）
- `<fm27game>\tracks\t14_il2cpp_enums_types\out\tactics_match_enums.json`（Tactics / Match / Position / Role / Duty / Event / UI-Skin 专题枚举汇总）
- `<fm27game>\tracks\t14_il2cpp_enums_types\out\core_structs_fields.json`（核心桥接结构体与字段列表）
- `<fm27game>\tracks\t14_il2cpp_enums_types\out\REPORT.md` & `DONE.md`
- `<fm27game>\scripts\t14_verify.py`（支持 `--selftest`，校验标准枚举铁证 + 全量 `FM.*`/`SI.*` 枚举解析无报错，退出码 `0`）。完成后自行运行确认 `RC=0`。
