# T16 — `game_plugin.dll` 静态结构体检与可解析性评估

- 日期：2026-11-30
- 目标：`<game-root>\Football Manager 27 v27.0.1\fm_Data\Plugins\x86_64\game_plugin.dll`
- 方式：纯离线静态读取（`mmap` 只读，未加载、未执行、未调试、未做任何脱壳/绕过）
- 脚本：`scripts/t16_pe_survey.py`、`scripts/t16b_pe_deep.py`、`scripts/t16c_abi_strings.py`、`scripts/t16d_export_abi.py`
- 产物：`out/pe_survey.json`、`out/game_plugin_exports.json`、`out/exports.txt`、`out/rtti_types.txt`、`out/source_files.txt`、`out/facade_rva1D0000_1F4000.bin`

---

## 1. 一句话结论

**"看见它、摸清它的接口"很简单（半小时级）；"把它整体反编译成 C++"不现实（月级且收益低）。**
它是一个 **380 MB 的原生 x64 C++ DLL，282 个导出名全部可读，且 280 个导出都是"过一道门 → 跳到真实函数体"的两段式结构，真实函数体中有 219 个集中在一段 141 KB 的连续区间里**。也就是说，这个 DLL 的"对外皮层"是被完整暴露的，难的是皮下面 300 MB 的引擎正文。

---

## 2. 硬证据

### 2.1 文件与 PE 头

| 项 | 值 |
|---|---|
| 文件大小 | 398,661,632 B（380.19 MB） |
| `e_lfanew` / Signature | `0x80` / `PE\0\0` |
| Machine | `0x8664`（x86-64） |
| 时间戳 | 1793635748 → **2026-11-02 16:09:08 UTC** |
| Sections | 13 |
| Characteristics | `0x2022`（DLL + 可执行映像 + 大地址感知） |
| SizeOfImage | `0x17CB9000`（399,437,824 B） |

### 2.2 节表（顺序与权限都不是 MSVC 常规布局）

| 节 | VA | 原始大小 | 熵 | 权限（Characteristics） |
|---|---:|---:|---:|---|
| `.data` | 0x1000 | 79,544,320 | 6.6198 | `R+X` + CNT_CODE（**可执行数据节**） |
| `.rodata` | 0x4BDD000 | 12,251,136 | 6.3178 | `R` |
| `.xpdata` | 0x578C000 | 532,992 | 4.7098 | `R` |
| `.debug$P` | 0x5885000 | 1,736,704 | 0.0006 | `R`（**几乎全 0，无 PDB 线索**） |
| `.00cfg` | 0x5A2D000 | 512 | 0.0 | `R` |
| `.sdata` | 0x5A3A000 | 4,096 | 3.65 | `R` |
| `.debug` | 0x5A3B000 | 335,872 | 5.48 | `R` |
| `.ecode` | 0x5A8D000 | **300,898,304** | 6.6742 | `R+X+W` + CNT_CODE（**代码主节，却带写权限**） |
| `.xtls` / `.tls` | 0x17983000 | 64,000 / 1,024 | 1.51 / 3.11 | `R+W` |
| `.xdata` | 0x17994000 | 19,456 | 5.04 | `R` |
| `.xtext` | 0x17999000 | 1,734,656 | 7.23 | `R`（异常目录指向这里，SizeOfExceptionTable=1,734,600） |
| `.reloc` | 0x17B41000 | 1,537,536 | 6.69 | `R` |

判读：
- `.data` 可执行、`.ecode` 可写、`.x*` 系列命名 —— **这不是链接器默认产物，而是被保护层重排/改名过的节布局**（典型 Denuvo 式外壳）。
- 但 `.ecode` **不是整段加密**：见 2.5 的熵与序言密度，全段均匀。

### 2.3 导入表（30 个 DLL，共 700+ 函数）

关键项：
- `ntdll.dll`：`NtProtectVirtualMemory`、`NtReadVirtualMemory`、`NtMapViewOfSection`、`NtQueryInformationThread`、`NtQuerySystemInformation(Ex)`、`NtClose` —— 保护层的手工内存操作。
- `KERNEL32.dll`：`IsDebuggerPresent`、`OutputDebugStringA`、`GetProcAddress`、`LoadLibraryExW`、`CreateToolhelp32Snapshot`、`Thread32First/Next`、`QueryPerformanceCounter/Frequency`（反调试 + 计时反篡改）。
- `dbghelp.dll`：`SymGetTypeInfo`（崩溃栈符号化）。
- `ADVAPI32/CRYPT32/bcrypt`：CryptoAPI 全栈 + 证书链，配合源码名里的 `donna_64.cpp` / `rijndael_simd.cpp` / `sha_simd.cpp` / `crc_simd.cpp`。
- 平台侧：`steam_api64.dll`(11)、`EOSSDK-Win64-Shipping.dll`(109)、`PlayFabMultiplayerWin.dll`(19)、`PartyWin.dll`(20)。
- `WINMM.dll` 仅 2 个函数：`timeBeginPeriod/timeEndPeriod`（游戏根目录那个 14 KB 的 `winmm.dll` 与它无关，注意区分）。

**未出现** `VirtualProtect`（被 `NtProtectVirtualMemory` 取代），**未出现** 任何 `DENUVO` 明文字符串（0 次）。

### 2.4 导出表——本次最大收获

- 导出目录：`RVA 0x17989C40`，Name = `game_plugin.dll`，Base = 1，**NumberOfFunctions = NumberOfNames = 282**。
- **282 个名字全部可读**，无混淆、无 hash 化。
- 结构规律（关键）：

```
entry:  E8 <rel32>      ; call WaitForActivation  (RVA 0x132C98E0 = 321,689,824)
        E9 <rel32>      ; jmp  真实函数体
```

- 282 个里 **280 个符合该模式**（1 个是数据导出 `ExportProductMetadata`，1 个是 `WaitForActivation` 本体）。
- `WaitForActivation` 本体是一段极简自旋锁：
  `lea rsp,[rsp-0x28]; cmp dword [rip+0x3EC5F29],0; je +4; pause; jmp -0x0D; lea rsp,[rsp+0x28]; ret`
  —— 即"等一个全局标志置位再放行"。这是**加载门**，不是 VM。
- 解析出的 280 个真实函数体中：**219 个落在 `RVA 0x1D02B0 – 0x1F3730`（141 KB 连续区）**，39 个在低地址区（<16 MB），22 个深入引擎正文（>16 MB）。已把该连续区切出为 `out/facade_rva1D0000_1F4000.bin`（147,456 B，载入基址 RVA=0x1D0000）。

导出分类统计：

| 类别 | 数量 | 说明 |
|---|---:|---|
| `interface_method` | 167 | `模块__命名空间__i_接口_方法` 形式的实例方法 |
| `abi_layout_signature` | 82 | `get_*_signature` / `*_layout_signature`，返回结构体布局签名 |
| `interface_singleton` | 13 | `i_*_get_instance`，单例取址 |
| `callback_setter` | 10 | `*_set_func_ptr`，托管回调注入点 |
| `module_lifecycle` | 7 | `DllMain` / `UnityPluginLoad/Unload` / `SiPluginPrepareForUnload` / `WaitForActivation` / `ExportProductMetadata` / `game_plugin_plugin_build_timestamp` |
| `marshalling_glue` | 3 | `marshalling_init/shutdown_game_plugin`、`free_csharp_object_managed_function_set_func_ptr` |

导出暴露出的子系统（按前缀）：`game_plugin`（核心 tick/事件/通道）、`sianim`（骨骼动画，40+ 方法）、`simatchplayback`（比赛回放/球/裁判旗/球网/越位重放，70+）、`sidebug`（ImGui 调试绘制）、`sicore`（翻译/设备信息/日志/崩溃上报）、`siservices`（审计）、`simatch.dev_ui`。

### 2.5 代码段是否加密？——没有

`.ecode` 按 8 MB 窗口统计（300 MB 全扫）：

| 窗口起点 | 熵 | 函数序言密度(‰) | 0xCC 填充(‰) |
|---|---:|---:|---:|
| +0 | 6.47 | 0.37 | 1.81 |
| +8 MB | 6.66 | 1.88 | 1.11 |
| +128 MB | ~6.66 | 1.90 | 1.09 |
| +268 MB | 6.668 | 1.88 | 1.10 |
| +293 MB | 6.058 | 0.01 | 1.99 |

- 全段熵稳定在 **6.6** 左右（加密段会是 7.99），序言密度均匀，0xCC 对齐填充均匀 —— **正文是明文机器码，可静态反汇编**。
- 全文件典型序言计数：`48 83 EC 28`×33,744、`48 83 EC 20`×22,365、`48 89 5C 24`×8,289，量级与"十万到几十万个函数"相符。

### 2.6 符号与语义锚点（决定可读性的关键资源）

| 资源 | 实测 | 价值 |
|---|---:|---|
| RTTI 类型描述符（`.?AV/.?AU`） | **1,325 条唯一** | 命名空间分布：`db` 150、`sicore` 77、`sidistribution` 45、`CryptoPP` 38、`simatchshared` 37、`simatch` 28、`siapplication` 18、`game_plugin` 13、`sianim` 4 —— 只覆盖引擎的一小部分（大量模板/无虚函数类没有 RTTI） |
| 源文件名（`*.cpp`） | **181 个唯一** | 直接告诉你 DLL 内含哪些模块：`match.cpp`、`match_player.cpp`、`player.cpp`、`team.cpp`、`comp.cpp`、`pathing.cpp`、`fixture_manager.cpp`、`transfer_rules.cpp`、`regeneration_manager.cpp`、`save_system.cpp`、`league_fixture_plan.cpp`…（全表见 `out/source_files.txt`） |
| 源码路径（`X:\...\.cpp`） | 185 处 `.cpp` 命中，但**无完整绝对路径** | 只能拿到文件名，拿不到目录结构 |
| PDB / 调试信息 | 无（`.debug$P` 熵 0.0006） | 没有类型级符号 |
| `.ecode` 内长字符串 | 44,181 段（10–60 字符），多为 Steam/EOS 相关 | 语义锚点偏少，引擎内部字符串大量被裁掉 |

### 2.7 与已完成的 T03 结论的关系（重要修正）

T03 当时判定"`game_plugin.dll` 本体不可见，仅有 84 个托管桥接方法"。现在本体可见，实测：
- 桥接方法在原生侧对应的是 **`game_plugin__fm__gameplugin__*` 系列导出**（命名规则一致），托管侧名字是 `FM.GamePlugin.Bindings.MarshallingWrappers`；
- 托管元数据里能查到 `MatchEntitySetup`(7 次)、`MatchBallData`(7)、`StadiumColouringData`(12)、`BallContact`(22)、`ChannelAction`(12)、`ICharacter`(44) 等类型名 —— **说明 82 个 `*_signature` 导出所描述的结构体，在 C# 侧有同名定义**。

---

## 3. 难度分级（按"你想拿到什么"）

| 目标 | 难度 | 工作量 | 可行性 |
|---|---|---|---|
| A. 摸清 PE 结构 / 导出 / 导入 / 模块清单 | ★☆☆☆☆ | 30 分钟（本次已完成） | 100% |
| B. 拿到完整 C ABI（谁调谁、参数形状、结构体布局） | ★★☆☆☆ | 1–2 天 | 90%：82 个签名导出 + 141 KB 门面区 + 托管 `StructLayout` 三方交叉 |
| C. 单个子系统行为（例如比赛事件、球员能力生成） | ★★★☆☆ | 每子系统 3–10 天 | 60–70%：靠 `__FILE__` 字符串 + RTTI vtable + 已知 `.jsb` 常量做锚点，逐函数定点突破 |
| D. 引擎核心算法（CA/PA、xG、路径规划、赛程生成全貌） | ★★★★☆ | 数周至数月 | 30–40%：300 MB 代码、无符号、模板内联严重、`match.cpp`/`player.cpp` 这类文件对应的函数体分散且巨大 |
| E. 整体反编译成可编译 C++ / 完整还原源码 | ★★★★★ | 不现实 | ≈0：工程量与收益完全不成比例 |
| F. 触碰保护层（Denuvo 式外壳、反调试、完整性校验） | —— | —— | **不做**（离线静态分析范围之外，且与本仓库硬规则冲突） |

---

## 4. 推荐技术路线（如果继续往下做）

1. **别把 398 MB 直接喂 IDA 全量自动分析**（会跑很久且把内存吃满）。先做"区域切分"：用 2.5 的窗口统计 + 序言/0xCC 密度划出「代码密集区」与「数据区」，只对代码密集区建库。
2. **先啃 141 KB 门面区**（`RVA 0x1D02B0–0x1F3730`，已切出 `facade_rva1D0000_1F4000.bin`）。219 个接口函数的转发逻辑在这里，`dumpbin`/IDA 几分钟就能出可读 C，等于免费拿到整个插件的接口语义 + 参数个数 + 调用目标 RVA。
3. **结构体布局不要从汇编里猜**，走双路验证：
   - 路 A：从 `global-metadata.dat` 里取 C# 侧同名类型的字段序列（`lib/il2cpp_v39.py` 已有全部 91,932 字段）；
   - 路 B：82 个 `get_*_signature` 导出的返回值（函数体在 1.92 M 附近，会用 `sub rsp,0x128` 构造字符串，可静态跟到 `.rodata` 里的模板）。
   两路一致即定案，不需要动态调用。
4. **引擎正文按"文件锚点"定点突破**：`181` 个 `.cpp` 名字都是 `__FILE__` 进 `assert`/日志留下的，xref 到它们就能把函数归到 `match`/`player`/`comp`/`pathing` 等模块，再往上顺调用链，比从头扫快一个数量级。
5. **明确取舍**：FM27 的**规则与数值**基本都在 `.jsb`/`.tac`/`.fmf`（T01–T05 已 100% 拿下），DLL 里主要剩"算法怎么算"和"运行时状态机"。若目标是改游戏（modding），大概率**不需要**动 DLL；若目标是复刻模拟器，才需要走 C/D 路线。

---

## 5. 风险与边界

- 保护层带 `NtProtectVirtualMemory` / `NtQueryInformationThread` / `IsDebuggerPresent` / 计时校验，任何动态调试都可能触发完整性失败 —— 本轨道坚持纯静态。
- 反汇编 300 MB 明文代码在法律/授权层面属于常规逆向，但**绕过 DRM 不在范围内**，本报告不提供、也不建议任何脱壳或绕过路径。
- `.ecode` 可写 + `.data` 可执行，说明运行期存在自修改/解压行为；静态读到的字节与运行期内存可能不完全一致，做定点分析时要留意这一层差异。

---

## 6. 外围解析成果对 DLL 逆向的复用率（量化）

方法：用 T03 已建好的 `lib/il2cpp_v39.py` 读 `global-metadata.dat`（20,024 类型 / 142,810 方法 / 91,254 字段），
把 282 个原生导出按命名规则反推 PascalCase 候选，逐个到托管侧匹配同名类型 + 同名方法。
脚本 `scripts/t16e_export_to_managed.py`，结果 `out/export_to_managed_map.json`。

| 命中级别 | 数量 | 占比 |
|---|---:|---:|
| 类型 + 方法都命中（同一类） | 123 | 43.6% |
| 类型命中，方法在别的类 | 15 | 5.3% |
| 仅类型命中（多为布局签名） | 103 | 36.5% |
| 仅方法名命中 | 3 | 1.1% |
| 完全未命中 | 38 | 13.5% |

按类别：

| 导出类别 | 总数 | 类型+方法命中 | 说明 |
|---|---:|---:|---|
| `interface_method` | 167 | **138（83%）** | 一一对上 `FM.GamePlugin.IGamePlugin`、`SI.Anim.ICharacters`、`SI.Match.*` |
| `abi_layout_signature` | 82 | 0（但 **70 个类型命中**） | 结构体名可在 C# 侧定位，共 **483 个字段** |
| `interface_singleton` | 13 | 0 | 单例在托管侧是静态属性，命名规则不同 |
| `callback_setter` | 10 | 0（8 个类型命中） | 回调注入点，落点是 `delegate` 字段 |
| `module_lifecycle` | 7 | 0 | 生命周期，托管侧只有 `DllImport` 声明 |

关键可复用资产：

- **483 个字段的 ABI 由外围解析直接白送**。例：`MatchEntitySetup` 22 字段（`kind/skinTone/isMale/isCaptain/heightMetres/weightKilograms/shirtName/billboardName/...`）、`AppearanceData` **168 字段**、`StadiumColouringData` 22、`MatchEvent` 14、`HeldObjects` 4（`leftHandObjectID/leftHandObjectTransform/rightHandObjectID/...`）。
- **usym 给出代码生成器线索**：`com.fm.gameplugin/Runtime/FM.GamePlugin.AutogenBindings.cs` 存在 → 这 282 个导出是**自动生成**的 ABI，命名规则（`模块__命名空间__i_接口_方法`、`get_{snake}_layout_signature`）可由生成器语义反推；同目录还有 `GamePlugin.cs`、`EventToPlugin.cs`、`GameInteropSubsystem.cs` 等 14 条路径。
- **sianim 62 个 JSON（T04）↔ 40+ 个 `sianim__si__anim__i_characters_*` 导出**：骨骼/表情/持物 schema 正好解释 `HeldObjects`、`Sample` 两个布局结构，这一块接近 100% 覆盖。
- **`match_events.xml` 1,237 个事件 ID（T02）↔ `simatchplayback` 70+ 导出**：给 `MatchEvent`(14 字段) 的语义定标，回放/时间片接口的参数含义可查。
- **`.tac`/`.stra` 90+11 套（T02B）↔ `viewable_match_tactic`、`tactic_changes_array`、`select_squad`**。

帮助有限或不帮助的部分：

- **`.jsb` 295 张表**：是运行时**数据**不是代码，只能当"某函数在算什么"的语义校验器，不能替代反汇编。
- **`.fmf` / UnityFS 6.2 GB 资产**：属于 IO 与渲染层，DLL 只经 `baselib.dll`/Unity 接口间接触达，对 DLL 分析几乎零帮助。
- **300 MB 引擎正文（`match.cpp`/`player.cpp`/`pathing.cpp`/`comp.cpp` 等 181 个模块）**：外围解析覆盖 **<5%**。这里是纯代码逻辑，没有对应资产可对表。

结论：**外围解析把"DLL 的对外接口层"基本白送了（167 个接口方法 83% 有名有姓、70 个结构体 483 个字段可直接落表），但对 300 MB 引擎正文只能提供锚点，不能提供答案。** 接口层与引擎层的工作量比例大约是 1 : 20。
