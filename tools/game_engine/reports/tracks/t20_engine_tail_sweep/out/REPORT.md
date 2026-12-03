# T20 引擎启动、Editor 规则与安装格式扫尾

## 方法与范围

由 `py -V:3.12 -B scripts/t20_verify.py --selftest` 纯离线生成。安装目录只读；未启动 `fm.exe`，未接入进程，未解密/拆解 `game_plugin.dll`。完整逐文件清单和证据状态见 `install_coverage_audit.json`；编辑器成员/完整 XML 结构见 `editor_fmf_deep_spec.json`；Unity、Addressables、音频、PE 证据见 `boot_and_audio_spec.json`。

本机扫描得到 **1,301 个文件、9,112,888,906 bytes (9.113 GB / 8.487 GiB)**。提示中的 1,297 个文件/~8.7 GB 与本次现场清点不同，以脚本现场 `Path.rglob` 结果为准。

## 1. `shared/data/editor.fmf` 全成员结构

文件 206,656 bytes，SHA-256 `4008c82b17ef3c270d7f0959affb431073dc94aa89043a8e90c75beb45f80baf`；FMF 解码后 **106 / {'xml': 106}**，原始字节无损回写。全部成员 XML 的节点树、属性、偏移和 SHA-256 均列入 JSON。

| 组件 | 文件数 |
|---|---:|
| 数据库实体定义 | 33 |
| 数据库 UI 定义 | 25 |
| 列配置 | 22 |
| 筛选器配置 | 22 |

发现 `31,605` 个 XML 元素。实体名、记录 ID 与嵌套结构都完整保留；`db enums.xml`、`format.xml`、所有 entity/UI/filter/column 文档没有遗漏。XML 出现的 `integer`、`real`、`boolean`、`flags`、`list`、`translation` 等标记及各自全部属性计数写在 JSON。

**可证结论边界：** archive 中是声明式数据库/界面格式描述；文件没有包含一个可执行 validator 实现或运行时校验调用图。故这里恢复的是可观察的实体/字段/UI/filter/column/enum schema，而不是对 Pre-Game Editor 每项校验算法或所有字段可编辑性的臆测。该归档 106 个成员全为 XML，未见 JSB、二进制模板或独立 validator。

## 2. fm_Data 启动静态证据链

相关 SerializedFile 摘要（Unity 版本和对象/class ID 均来自实际头/对象表）：

| 路径 | 格式 | 版本 | 对象数 | bytes |
|---|---|---:|---:|---:|
| `fm_Data/globalgamemanagers` | Unity SerializedFile | 22 | 19 | 390,196 |
| `fm_Data/globalgamemanagers.assets` | Unity SerializedFile | 22 | 6007 | 1,878,296 |
| `fm_Data/resources.assets` | Unity SerializedFile | 22 | 2019 | 1,249,176 |
| `fm_Data/sharedassets0.assets` | Unity SerializedFile | 22 | 20 | 362,700 |
| `fm_Data/level0` | Unity SerializedFile | 22 | 328 | 40,524 |
| `fm_Data/Resources/unity default resources` | Unity SerializedFile | 22 | 99 | 5,923,140 |
| `fm_Data/Resources/unity_builtin_extra` | Unity SerializedFile | 22 | 49 | 503,700 |

`globalgamemanagers` 外部表显式列有 `globalgamemanagers.assets`、`Library/unity default resources`、`Resources/unity_builtin_extra`、`resources.assets`、`sharedassets0.assets`；`level0` 又引用上述全局资源与 `sharedassets0.assets`。每条边保留原 GUID/type/path。三个 `.assets.resS` sidecar 与对应 `.assets` 同 stem 关联，但报告明确标注这是文件命名关联，而非假装 SerializedFile 外部表里有该边。

启动相关实际文件名是 `fm_Data/RuntimeInitializeOnLoads.json`（复数）；用户给出的 `RuntimeInitializeOnLoadManager.json` 不存在。`ScriptingAssemblies.json` 中 names/types 成对 209 项；初始化登记行按文件原序保留，包含 `FM.*`、`SI.*` 和 Addressables `AssetBundleProvider.Init` 等注册。`StreamingAssets/aa/settings.json` 直接登记 `AddressablesMainContentCatalog`、`RuntimePath/catalog.bin`、`ContentCatalogProvider`、Addressables 2.7.0 和更新开关。

静态证据可支持“Unity/SerializedFile 设置与对象 → managed runtime-init 登记/程序集清单 → Addressables catalog provider”这条**文件证据链**；它不等价于运行时顺序跟踪。Native `fm_Data/Plugins/x86_64/game_plugin.dll` 存在且为 406,938,072 bytes，但本任务没有打开它；托管程序集 `FM.GamePlugin.dll` 的登记不能证明 native Denuvo 插件的装载时间/路径。因此“从启动直到 native plugin 的完整初始化链”仍无安全静态证据闭合。

PE 文件头清单及适用的版本资源解析结果位于 JSON；大型/受保护 PE 仅记录必要范围或按规则跳过。资源缺失、未能解析与未读取均有状态字段，不以猜测补齐。

## 3. 音频与 StreamingAssets

文件名/扩展名筛选发现 1 个音频/FMOD bundle。解析出的 `AudioClip` 为 **205** 个，所有资源引用范围均落入 sidecar，且 205 个资源起始均为 `FSB5`；FSB5 原始头部 version/sample count/header bytes/data bytes/mode 逐条保存在 JSON。压缩格式字段原始 Unity enum code 计数 `{"2": 205}`；单声道计数 `{"1": 205}`，采样率 `{"48000": 203, "96000": 1, "44100": 1}`，16-bit 计数 `{"16": 205}`。常见枚举映射将 Unity code 2 / FSB mode 7 指向 ADPCM / IMA-ADPCM；脚本保留 raw 值为主证据，**未运行音频解码器**。

事件 MonoBehaviour 名称、音频 clip pathID 交叉引用、volumeScale 与 channel code 在 JSON 列全；类别仅按 clip 命名（crowd/referee/ball/UI）统计。无独立 `.bank`、`.strings.bank`、`.fsb`、`.ogg`、`.wav`、`.mp3` 文件名/扩展名候选；FSB5 数据确实存在于 bundle 的 AudioClip 资源里。全量 bundle 文件的物理 UnityFS 目录已在 T04 的 813 条 bundle 清单中覆盖，但其余 bundle 的全部对象/隐藏压缩载荷不是本任务逐 CAB 解码范围。

## 4. 安装目录全文件覆盖审计

全量逐文件清单按扩展名精确汇总（完整扩展名明细见 JSON）：

| 扩展名 | 文件数 | bytes |
|---|---:|---:|
| `.bundle` | 813 | 6,201,379,470 |
| `.lnc` | 181 | 3,640,227 |
| `.dat` | 83 | 1,905,058,347 |
| `.json` | 66 | 729,959 |
| `.dbc` | 39 | 2,008,251 |
| `.dll` | 27 | 544,181,064 |
| `.xml` | 23 | 271,533 |
| `.fmf` | 14 | 214,882,304 |
| `.edt` | 13 | 20,272 |
| `<no extension>` | 7 | 6,872,581 |
| `.amd` | 4 | 15,983,729 |
| `.cat` | 4 | 97,991,503 |
| `.ddt` | 4 | 5,610 |
| `.assets` | 3 | 3,490,172 |
| `.ress` | 3 | 5,769,552 |
| `.bin` | 2 | 8,946,024 |
| `.exe` | 2 | 2,304,392 |
| `.hash` | 2 | 64 |
| `.pkm` | 2 | 158,813 |
| `.sys` | 2 | 42,128 |
| `.bak` | 1 | 20,445 |
| `.config` | 1 | 216 |
| `.inf` | 1 | 1,940 |
| `.info` | 1 | 38 |
| `.txt` | 1 | 10 |
| `.usym` | 1 | 88,070,009 |
| `.zip` | 1 | 11,060,253 |

**Coverage 的严格口径：** 所有 1,301 个文件均已 inventory，file-count inventory coverage = 100%；只有命中先前 track 精确路径证据或本次 T20 明确解析文件，才计入 format/payload evidence。由此当前精确文件证据为 1,213/1,301 个文件、6,712,807,457/9,112,888,906 bytes（73.663%）；inventory-only 为 87 个、1,993,143,377 bytes。这个指标是“文件级证据”而非已解码全部 payload 的字节覆盖率，不能宣传成无壳内容的 100% 深度解析。

因此**无目录/扩展名遗漏**，但仍有未作深层语义/载荷解码的文件；`unmatched_or_thin_formats` 罗列至少有一个文件仍为 inventory-only/受保护的扩展名及其字节数。Denuvo `game_plugin.dll` 406,938,072 bytes 在上述 evidence numerator 外，且 T20 未读取。对于压缩 bundle，UnityFS 外层可列举并解包不等于每一个 Unity 对象和纹理/音视频码流均被语义审计；`.dat`、opaque DBC 和驱动/运行时二进制 likewise 仅按 artifact evidence 计数。

## 5. 复核

`py -V:3.12 -B scripts/t20_verify.py --selftest` 会重新分析并生成三个 JSON，检查 editor FMF 字节回写、106 个成员及分区计数、AudioClip→FSB5 引用、事件引用闭合、覆盖清单计数/字节总和，并再次对实时安装目录执行只读计数核验。成功退出码为 0。
