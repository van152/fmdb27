# T14 报告：`global-metadata.dat` v39 全量枚举值与核心结构体字段

## 1. 任务与边界

- 目标：在 T06 已验证的 `lib/il2cpp_v39.py` / `lib/usym_parser.py` 之上，打穿 Unity 6.3
  IL2CPP v39 元数据中 `fieldDefaultValues` / `fieldAndParameterDefaultValueData` 等表，
  提取 FM27 全部 `FM.*` / `SI.*` 枚举的 `成员名 → 真实整数值`，并给出核心桥接结构体的
  字段列表与类型签名。
- 红线遵守：仅对 `<steam-lib>\steamapps\common\Football Manager 27` 做只读分析；
  未启动 `fm.exe`，未附加调试器，未触碰 Denuvo / `game_plugin.dll`；
  全程 `py -V:3.12 -B` 纯离线 Python；未修改 T06 的任何接口，新增能力独立写入
  `lib/il2cpp_enums.py`。
- 唯一数据源：
  `<steam-lib>\steamapps\common\Football Manager 27\fm_Data\il2cpp_data\Metadata\global-metadata.dat`
  - 大小 `15,803,380` 字节
  - SHA-256 `a307ba7844c35d9e9ee2c63ac6dd2d4dac74ffb730ea903444fc1f0b0baac8fd`
  - sanity `0xFAB11BAF`，version `39`，header 31 张表 / 380 字节。

## 2. 核心破解一：T7 `fieldDefaultValue` 的真实布局（修正 T06 的截断）

T7 表头：`offset=8,791,816, size=213,400, count=21,340, stride=10`。

逐行实证（例如行 400，文件偏移 `8791816 + 400*10 = 8795816`）：
`68 07 00 00 bc 81 f9 06 00 00`

| 偏移 | 宽度 | 含义 | 例值 |
|---|---|---|---|
| `@0` | i32 | `fieldIndex` | `1896`（`FM.UI.TacticMentalities.None`） |
| `@4` | u16 | `typeTag`（枚举 underlying type 编码索引） | `0x81BC` |
| `@6` | u16 | `dataIndex` 低 16 位 | `1785` |
| `@8` | u16 | `dataIndex` 高 16 位 | `0` |

即 **`dataIndex` 是 u32 @6（低 16 @6 | 高 16 @8 << 16）**，而不是 T06
`field_defaults()` 所认为的 `u16 dataIndex + u16 flags`。两条铁证：

1. 全表最大 `dataIndex = 205,921`，恰等于 T8 blob `size - 1`（`205,922 - 1`）；
   若按 u16 解读，最大值不可能超过 65,535。全表有 16,838 行的高 16 位非零。
2. `UnityEngine.KeyCode`（官方已知值）前 11 个成员全部匹配：
   `None=0, Backspace=8, Delete=127, Tab=9, Clear=12, Return=13, Pause=19,
   Escape=27, Space=32, Keypad0=256, Keypad1=257`。
   按 T06 的 u16 解读会得到 `16, 11, 0, …` 等错误值。

本模块因此**独立实现**完整 u32 版本的 `field_defaults()`，不修改 T06 文件。

## 3. 核心破解二：T8 默认值 blob 的压缩整数 + zigzag

T8 表：`offset=9,005,216, size=205,922`。实测编码为 IL2CPP
`ReadCompressedUInt32` + `ReadCompressedInt32`（zigzag），**不是**简单的 `b >> 1`：

| 首字节 | 字节数 | unsigned 解码 |
|---|---|---|
| `0xxxxxxx` | 1 | `val = b` |
| `10xxxxxx xxxxxxxx` | 2 | `val = (b & 0x7F)<<8 \| b1` |
| `110xxxxx` + 3 字节 | 4 | `val = (b & 0x1F)<<24 \| b1<<16 \| b2<<8 \| b3` |
| `11110000` (`0xF0`) + 4 字节 | 5 | `val = u32 LE`（很大或 4 字符码型枚举） |
| `0xFE` / `0xFF` | 1 | `0xFFFFFFFE` / `0xFFFFFFFF` |

符号还原：`signed = (val & 1) ? -(val>>1)-1 : (val>>1)`；
`val == 0xFFFFFFFF` 特判为 `int.MinValue`。

### 铁证（14 个标准枚举，139/139 成员全部逐项匹配）

| 枚举 | 匹配数 | 关键边界值 |
|---|---|---|
| `System.DayOfWeek` | 7/7 | `Sunday=0 … Saturday=6` |
| `System.Runtime.InteropServices.CharSet` | 4/4 | `None=1 … Auto=4` |
| `System.Threading.ThreadPriority` | 5/5 | `Lowest=0 … Highest=4` |
| `System.Diagnostics.TraceLevel` | 4/4→5/5 | `Off=0 … Verbose=4` |
| `System.AttributeTargets` | 16/16 | `All=32767`（4 字节） |
| `System.Reflection.BindingFlags` | 21/21 | `DoNotWrapExceptions=33554432` |
| `System.IO.FileAttributes` | 16/16 | `NoScrubData=131072` |
| `System.Net.Sockets.SocketError` | 12/12 | **`SocketError=-1`**, `Interrupted=10004` |
| `System.Globalization.CalendarId` | 9/9 | `GREGORIAN=1 … HEBREW=8`（原始 u16） |
| `System.Globalization.CompareOptions` | 9/9 | `Ordinal=1073741824`（5 字节） |
| `Microsoft.Win32.RegistryHive` | 7/7 | `ClassesRoot=-2147483648 … DynData=-2147483642` |
| `System.IO.FileOptions` | 7/7 | `Asynchronous=1073741824` |
| `UnityEngine.KeyCode` | 12/12 | `None=0, Delete=127, Keypad0=256` |
| `System.Net.HttpStatusCode` | 9/9 | `Continue=100, OK=200` |

代表性字节证据：
- `System.DayOfWeek.Sunday`：field 11993，dataIndex 8857，T8[8857]=`0x00` → `0`；
  `Saturday`：field 11999，dataIndex 8863，T8[8863]=`0x0C` → `6`。
- `SocketError.SocketError`（官方 -1）：dataIndex 100696，T8[100696]=`0x01` →
  zigzag `-1`。
- `CompareOptions.Ordinal`：T8[di]=`F0 00 00 00 80` → u32 LE `0x80000000` →
  zigzag `0x40000000 = 1073741824`。
- `RegistryHive.ClassesRoot`：T8[di]=`FF` → `int.MinValue`。

### 非 int32 underlying type 的定长原始值

部分枚举在 blob 中以定长 LE 原始整数存放。字节跨度由**相邻成员 dataIndex 差值**
实证确定，前缀不构成压缩格式时按原始 LE 解码：

- 跨度 2 且非 `10xxxxxx` 前缀 → `u16 LE`。例：`CalendarId.GREGORIAN` = `01 00` → 1；
  `SI.MatchTypes.CommentaryEventDefinitions.EventWait` = `40 1F` → `0x1F40 = 8000`。
- 跨度 1 且首字节 ≥ `0x80` → 原始 `u8`。例：`FM.GamePlugin.UiRecordID.TeamTraining`
  = `0x80` → 128（压缩格式至少需要 2 字节，故只能为原始值）。
- 跨度 8 → `u64 LE`。例：`FM.UI.InPossessionRole` 的 64 位 flag 位（
  `BallPlayingGoalkeeper=4096`, `NoNonsenseGoalkeeper=9007199254740992=2^53`）。
- 跨度 4 且非 `110xxxxx` 前缀 → `u32 LE`。

全部 19,340 个成员均得到实证解码值，无 `None`、无臆测：
`compressed_1byte=13109, compressed_2byte=2694, compressed_5byte=1287,
raw_u16_le=1235, compressed_4byte=670, raw_u64_le=255, raw_u8=50,
compressed_special=32, raw_u32_le=8`。

## 4. 其它元数据表布局（stride 由 header 实证）

| 表 | offset | size | count | stride | 结论 |
|---|---|---|---|---|---|
| T3 events | 3,860,820 | 8,382 | 381 | 22 | `nameIndex:i32@0` 已验证（row0=`OnRebuilt`）；其余为编码后的 type/add/remove/raise 索引，保留原字节 |
| T4 properties | 3,869,204 | 582,700 | 29,135 | 20 | `nameIndex:i32@0`（row0=`Style`）、`get:i32@4`、`set:i32@8`（`0xFFFFFFFF`=无）、`token:u32@16`（`0x17000000 \| idx`） |
| T6 parameterDefaultValue | 8,762,756 | 29,060 | 2,906 | 10 | 与 T7 同构：`parameterIndex:i32@0, typeTag:u16@4, dataIndex:u32@6`；`0xFFFFFFFF`=无默认值 |
| T7 fieldDefaultValue | 8,791,816 | 213,400 | 21,340 | 10 | 见第 2 节 |
| T8 defaultValueData | 9,005,216 | 205,922 | 205,922 | 1 | 见第 3 节 |
| T9 customAttributes | 9,211,140 | 61,120 | 6,112 | 10 | `token:i32@0`，`typeTag:u16@4`，`dataIndex:u32@6`（指向 T10）；首行 token=25/81/256… |
| T10 customAttributeData | 9,272,260 | 1,377,680 | 137,768 | 10 | 属性参数 blob |
| T11 fields | 10,649,940 | 919,320 | 91,932 | 10 | `nameIndex:i32@0, typeTag:u16@4, extra:u16@6, flags:u16@8` |
| T12 attributes | 11,569,260 | 63,924 | 4,566 | 14 | token + 索引 |
| T13 attributeTypes | 11,633,184 | 2,940 | 1,470 | 2 | 类型索引池 |

对无法仅凭现有信息无损还原的字段（编码类型引用、自定义属性参数），
产物中保留 `first_row` 原始 hex 与 `hex` 字节串，不臆测含义。

## 5. 全量枚举提取结果

- 全部枚举类型：**2,143** 个；枚举成员总数：**19,340**，全部解码成功。
- `FM.*` / `SI.*` 枚举：**230** 个（`FM.*` 135 个，`SI.*` 95 个）。
- 命名空间分布（前 12）：`FM.UI` 74、`SI.Match` 33、`SI.UI` 18、`FM.Match` 13、
  `SI.Bindable` 11、`FM.Graphics.StadiumBuilder` 7、
  `FM.Graphics.CharacterBuilder.AppearanceController` 7、`SI.Core` 7、
  `FM.Match.Cutscene` 6、`FM.GamePlugin` 6、`SI.Anim` 6、`FM.Graphics.Lighting` 3。

关键专题枚举抽样（均来自二进制解码）：

| 枚举 | 值 |
|---|---|
| `FM.UI.TacticMentalities` | `None=0, VeryDefensive=1, Defensive=2, Cautious=3, Balanced=4, Positive=5, Attacking=6, VeryAttacking=7` |
| `FM.UI.TacticalStyles` | `Invalid=-1, ControlPossession=0, Gegenpress=1, TikiTaka=2, … ParkTheBus=9, BlankSlate=10, Max=11` |
| `FM.UI.Formation` | `FormationNotSet=0, FormationStart=1, Formation532WB=2, Formation442=3, Formation433DMWide=4, …` |
| `FM.UI.PlayerInstruction` | `PI_NONE=0, PI_PASS_SHORTER=1, …`（连续自增） |
| `FM.UI.InPossessionRole` | `NoRole=0, Goalkeeper=1, CentreBack=2, FullBack=4, WingBack=8, …`（64 位 flag 位） |
| `FM.UI.OutOfPossessionRole` | `OPNoRole=0, OPGoalkeeper=1, … OPDefendDuty=2097152, OPAttackDuty=8388608` |
| `FM.Match.MatchEventType` | `Goal=0, Foul=1, FreeKick=2, CornerKick=3, PenaltyKick=4, …` |
| `SI.MatchTypes.CommentaryEventDefinitions` | 1,237 个成员，`EventWait=8000 … EventDummyCommentaryLine=9236`（u16 LE 递增） |

## 6. 核心桥接结构体与字段

`core_structs_fields.json` 收录 **800** 个结构体，按优先级覆盖：
- `FM.GamePlugin` 23 个（含 `GameInteropSubsystem`、`EventToPlugin`、`ChannelData`、
  `ChannelActionMode`、`GameDate`、`UiRecordID`、`GamePlugin` 等）
- `SI.Marshalling` 10 个
- `FM.Match` 108、`SI.Match` 63、`FM.Match.Cutscene` 55、`FM.Match.Camera` 45、
  `SI.Anim` 29、`FM.Match.Animation` 13、`SI.Core` 109、`FM.Match.Replays` 6、
  `SI.Match.Anim` 5
- 编组前缀类型（`FM_GamePlugin_*` / `SI_Match_*` / `SI_Anim_*` 等）9 个
- `FM.UI` 325 个（补足 800 上限）

每个结构体含 `type_index / namespace / name / full_name / assembly /
field_count / method_count / fields[]`；每个字段含 `index / name / type_tag`。
`type_tag` 为 T11 `Il2CppFieldDefinition.typeIndex(u16@4)` 的原样编码（如 `0x81D3`
对应 int32 的 `value__` 字段）。v39 该索引为编码类型引用，缺少独立
`Il2CppType` 池无法无损映射到 C# 类型名，因此**不臆测**类型名，仅保留原始签名。

## 7. 验证方法与结果

- 构建：`py -V:3.12 -B scripts/t14_verify.py --build`
- 自检：`py -V:3.12 -B scripts/t14_verify.py --selftest` → **RC=0**
- 自检覆盖 8 组：数据源完整性 / 压缩整数原语 / 14 个标准枚举铁证（139/139）/
  2,143 个枚举全量无报错 / 230 个 FM-SI 枚举完整 / 4 个关键枚举抽查 /
  800 个结构体字段完整 / 3 个 JSON 产物可解析。

## 8. 限制

- 本任务只处理 metadata 中的值信息；方法体 RVA 与源码行号属于 T03/T06 的 USYM 范畴。
- `Il2CppType` 编码索引到 C# 类型名的无损还原需要额外的类型池/二进制信息，
  本报告只给出原始 `type_tag`，不猜测。
- `customAttributes` / `events` 的编码索引字段仅给出原始字节与已验证的 nameIndex，
  不虚构字段含义。

## 9. 产物清单

- `lib/il2cpp_enums.py` —— v39 默认值/枚举全量提取器
- `scripts/t14_verify.py` —— `--build` / `--selftest` 验证器
- `out/all_fm_si_enums.json` —— 230 个 FM/SI 枚举完整字典
- `out/tactics_match_enums.json` —— Tactics/Match/Role/Duty/Event/UI-Skin 专题汇总
- `out/core_structs_fields.json` —— 800 个桥接结构体与字段
- `out/REPORT.md`、`out/DONE.md`
