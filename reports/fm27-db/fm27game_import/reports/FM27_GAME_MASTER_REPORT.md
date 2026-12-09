# Football Manager 27（FM27）底层引擎与文件格式静态逆向技术总典

> **工作区**：`<fm27game>`
> **只读分析目标**：`<steam-lib>\steamapps\common\Football Manager 27`（现场全量扫描 **1,298 文件 / 9,112,873,885 bytes ≈ 9.113 GB**）
> **方法论与红线**：100% 纯离线静态分析（`py -V:3.12 -B`）；全程不写入游戏安装目录、不启动 `fm.exe` / `editor.exe`、不附加调试器、不对 Denuvo 保护的 `game_plugin.dll` 代码段做脱壳或绕过。
> **验证状态**：索引登记 **27 条已有 DONE 记录的轨道/子轨道**；最终一键回归 **26/26 PASS（`RC=0`）**。完整结果详见 [`logs/run_all_final.txt`](../logs/run_all_final.txt)。轨道目录和验收入口索引见 [`tracks/README.md`](../tracks/README.md)。一键回归：`py -V:3.12 -B scripts\run_all_selftests.py`。

---

## 一、FM27 双层引擎全景架构

FM27（Unity `6000.3.18f1-custom`）采用 **「Unity 6.3 展示/渲染外壳 + 原生 C++ 模拟引擎插件」** 双层架构：

1. **原生模拟插件**：`fm_Data\Plugins\x86_64\game_plugin.dll`（406,938,072 B）。当前两份安装路径的 DLL 经 SHA-256 确认为相同文件，有 **284 个命名导出**；T16-PE 存档的 282 个命名导出属于另一版本。当前样本中可静态读取大量游戏逻辑；详见 T21 与 [PE 来源核对](T21_PE_PROVENANCE.md)。全程仍遵守只读和不执行、不调试、不绕过 DRM 的红线。
2. **完全无壳的 Unity 6.3 前端与完整调试符号**：
   - `GameAssembly.dll`（57.13 MB，PE32+，373 导出，`.pdata` 177,439 函数边界）
   - `global-metadata.dat`（15.07 MB，**IL2CPP v39**，31 组三元组，143 程序集 / 20,104 类型 / 143,695 方法 / 91,932 字段 / 2,143 枚举 / 19,340 枚举成员）
   - `il2cpp.usym`（83.99 MB，`sym-` v2，**3,635,421 条** RVA→方法→源码文件→行号四元组）
3. **完全无壳且无 CRC 阻断的数据与资产层（~8.7 GB）**：
   - **14 个 `.fmf` v8 归档**（204.9 MB，全部无损回写 `diff=0`）
   - **813 个 UnityFS v8 `.bundle`**（5.91 GB，LZ4HC，`flags=0x0243`，无 CRC、全零 16B hash）+ `catalog.bin` / `catalog_info.bin` + 7 个引擎核心 `SerializedFile`
   - **8 代数据库 `.dat`**（`2300`→`2700`，83 文件 / 1.82 GB）+ 181 `.lnc` / 39 `.dbc` / 13 `.edt` / 4 `.ddt`
   - **`sianim` 动画引擎二进制**（4 `.amd` + 4 `.cat`，113.98 MB）+ 62 JSON / 44 schema / 10 骨架
   - **测试比赛录像 `.pkm`**（`match.pkm` + `match_female.pkm`）+ 官方本地化模板 `example.zip`（156.7 MB 明文 `.ltf`）

---

## 二、研究轨道验收总表（T01–T21；分轨目录与状态见 `tracks/README.md`）

| Track | 领域 | 核心突破与实测指标 | 报告 / 验证脚本 |
| :--- | :--- | :--- | :--- |
| **T01** | `.jsb` 二进制 JSON | 破解 SI TLV 二进制 JSON；**295/295** 全语义解码无 opaque、`diff=0` 无损回写；解出 18 张核心比赛/训练/评分/动量/OOP 权重表 | [REPORT](file:///<fm27game>/tracks/t01_jsb_core/out/REPORT.md) · [t01_jsb_verify.py](file:///<fm27game>/scripts/t01_jsb_verify.py) |
| **T02 / T02B** | `simatch.fmf` / xG / `.tac` 容器 | 17 版本 × 11 射门类型 = **198 个 xG 模型**（8 特征）；90 `.tac` + 11 `.stra` 无损回写 `diff=0` | [T02](file:///<fm27game>/tracks/t02_physics_tactics_xg/out/REPORT.md) · [T02B](file:///<fm27game>/tracks/t02_physics_tactics_xg/tac_deep/REPORT.md) |
| **T03** | IL2CPP v39 初探 | 破解 Unity 6.3 `global-metadata.dat` **v39（31 组三元组 + 76B `TypeDef`）**；确认 143 程序集 / 20,104 类型 / 143,695 方法 | [REPORT](file:///<fm27game>/tracks/t03_il2cpp_unity_bridge/out/REPORT.md) · [t03_verify.py](file:///<fm27game>/scripts/t03_verify.py) |
| **T04** | 813 UnityFS `.bundle` & `sianim` JSON | 纯 Python LZ4 扫穿 6.2 GB / **813 `.bundle`（1,318 CAB）**，实证 0 CRC & 全零 hash；62 `sianim` JSON / 44 schema / 10 骨架 | [REPORT](file:///<fm27game>/tracks/t04_assets_sianim/out/REPORT.md) · [t04_verify.py](file:///<fm27game>/scripts/t04_verify.py) |
| **T05** | `media.fmf` / 隐藏设置 / `languages.fmf` | `media.fmf` 651 文件 / 5,494 规则；`filters.fmf` 28 隐藏项；52 成就；7 平台配置差分；21 语言 417 万条 `.ltc` | [REPORT](file:///<fm27game>/tracks/t05_media_languages/out/REPORT.md) · [t05_verify.py](file:///<fm27game>/scripts/t05_verify.py) |
| **T06** | `GameAssembly` + `il2cpp.usym` v2 | 破解 88 MB `usym`（**3,635,421 条** 24B 记录），建立 `原生 RVA → 方法名 → 源文件 → 行号` 四元组；108 原生桥接方法 / 109 编组类型 | [REPORT](file:///<fm27game>/tracks/t06_gameassembly_il2cpp/out/REPORT.md) · [t06_verify.py](file:///<fm27game>/scripts/t06_verify.py) |
| **T07** | `.tac` / `.pkm` / `ball_physics.bta` | 破解 `.tac` 11 对 IP/OOP 槽位与 12 阵型掩码并实测 7 字节 OOP 改写；解出 2 份 `.pkm` 首发/伤病/33 内嵌战术；破译 3.27 MB `.bta` 为 **7 张稀疏 3D 表（112,475 行，`diff=0`）** | [REPORT](file:///<fm27game>/tracks/t07_tac_pkm_bta/out/REPORT.md) · [t07_verify.py](file:///<fm27game>/scripts/t07_verify.py) |
| **T08** | `sianim` `.amd` / `.cat` (113.98 MB) | 破译 3 份 `.amd`（`3B 头 + N×11B 定长表 + echoed count + f32`）；4 份 `.cat`（`CAT\0` v38）；`pack.cat` 提取 **5,820 条动作路径** | [REPORT](file:///<fm27game>/tracks/t08_sianim_binary/out/REPORT.md) · [t08_verify.py](file:///<fm27game>/scripts/t08_verify.py) |
| **T09** | 剩余 `.fmf` / `catalog.bin` / `.lnc` | 剩余 5 `.fmf` 无损回写；`catalog.bin` + `catalog_info.bin` 破译；181 `.lnc` / 13 `.edt` / 4 `.ddt` / 39 `.dbc` 全量建档 | [REPORT](file:///<fm27game>/tracks/t09_remaining_formats/out/REPORT.md) · [t09_verify.py](file:///<fm27game>/scripts/t09_verify.py) |
| **T10** | UnityFS v8 无损重打包闭环 | 纯 Python 解析 8 `ui-styles`（153 对象）、45 背景、205 音频、字体；**实测修改对象 + LZ4HC 重打包 `.bundle` + 回读闭合** | [REPORT](file:///<fm27game>/tracks/t10_unityfs_repack/out/REPORT.md) · [t10_verify.py](file:///<fm27game>/scripts/t10_verify.py) |
| **T11** | Unity 6.3 `SerializedFile` 深度破译 | v22 `SerializedFile` + TypeTree + Object/Script/External 表；**17,293 项断言全过** | [REPORT](file:///<fm27game>/tracks/t11_unity_serialized/out/REPORT.md) · [t11_verify.py](file:///<fm27game>/scripts/t11_verify.py) |
| **T12** | FM23–FM27 八代 DB `.dat` 演化 | 8 版本 / 65 `.dat` / 3,682 FMF 成员全普查；归类 5 大容器家族（`FMF`/`ZSTD1`/`TADC`/`TAD`/`SUMMARY`）及相邻代差分 | [REPORT](file:///<fm27game>/tracks/t12_db_evolution/out/REPORT.md) · [t12_verify.py](file:///<fm27game>/scripts/t12_verify.py) |
| **T13** | `.ltf` ↔ `.ltc` 双向 & Token DSL | `example#2.ltf`（197,994 key）↔ `.ltc` **99.958% 对齐**；5 语言逐字节回写；揭示内联性别变体与 **XXH64 skippable frame 尾索引**；21 语言 DSL 语法全集 | [REPORT](file:///<fm27game>/tracks/t13_ltf_ltc_engine/out/REPORT.md) · [t13_verify.py](file:///<fm27game>/scripts/t13_verify.py) |
| **T14** | IL2CPP v39 全量官方枚举值 | 破解 `T7 u32@6` + `T8 zigzag`；14 标准枚举 139/139 铁证；**2,143 枚举 / 19,340 成员 100% 实证解码**（含 230 个 `FM.*`/`SI.*` 枚举 + 800 桥接结构体） | [REPORT](file:///<fm27game>/tracks/t14_il2cpp_enums_types/out/REPORT.md) · [t14_verify.py](file:///<fm27game>/scripts/t14_verify.py) |
| **T15** | `.tac` / `.bta` / `.pkm` 二轮深语义 | `.tac` 24B 子记录 = 3×BE u32 且 **5,865/5,865** 命中 JSB `RolePosition`；15B 后缀后 8B = `u64` 指令位图；63/90 尾段结构化；`.bta` 确认精确 `26/20/10/14/20` bit 拆分边界 | [REPORT](file:///<fm27game>/tracks/t15_deep_semantics/out/REPORT.md) · [t15_verify.py](file:///<fm27game>/scripts/t15_verify.py) |
| **T16** | `GameAssembly` 双工 ABI & 皮肤钩子 | 对齐 `game_plugin.dll` **284 PE 导出名**与 `.rdata` **182 ABI 串 / 180 精确匹配**；34 个 UI/Skin 钩子；97 个 `SI.Match`/`SI.Anim` 结构体 | [REPORT](file:///<fm27game>/tracks/t16_gameassembly_deep_re/out/REPORT.md) · [t16_verify.py](file:///<fm27game>/scripts/t16_verify.py) |
| **T17** | `2700_fm` `.dat` 记录级解码 | 解析全部 13 个 `2700_fm` `.dat`（508 FMF 成员 + TADC），跨文件关联出俱乐部/赛事/球场/国家/人员/履历真实样本 | [REPORT](file:///<fm27game>/tracks/t17_db2700_records/out/REPORT.md) · [t17_verify.py](file:///<fm27game>/scripts/t17_verify.py) |
| **T18** | Unity 6.3 通用 TypeTree 反序列化 | 9 个核心 UI `MonoBehaviour` bundle 共 **6,869 对象 / 6.87 MB 载荷，`0` 字节残留**；7 大资产类型（Texture2D/Sprite/Font/AudioClip/Mesh/Shader/TextAsset）全解码 | [REPORT](file:///<fm27game>/tracks/t18_unity_typetree_all/out/REPORT.md) · [t18_verify.py](file:///<fm27game>/scripts/t18_verify.py) |
| **T19** | `GameAssembly.dll` 静态 x64 反汇编 | 基于 `.pdata` 177,439 函数边界切片 **351 函数 / 2,674 call / 1,451 RIP 引用**；还原官方 Lattice **`skin.json`**（`SkinManifest`: `Name`, `Sheets`）+ `FileSkinAssetLoader` + 热重载链 | [REPORT](file:///<fm27game>/tracks/t19_gameassembly_disasm/out/REPORT.md) · [t19_verify.py](file:///<fm27game>/scripts/t19_verify.py) |
| **T20** | 启动链 / 音频 / `editor.fmf` / 全覆盖审计 | `editor.fmf` **106/106 XML**（31,605 元素）；7 核心引擎 `SerializedFile` 依赖图；205 AudioClip 全实证为 `FSB5` ADPCM；**1,298 文件 / 9.113 GB** 全清点 0 扩展名盲区 | [REPORT](file:///<fm27game>/tracks/t20_engine_tail_sweep/out/REPORT.md) · [t20_verify.py](file:///<fm27game>/scripts/t20_verify.py) |
| **T21** | `game_plugin.dll` 原生代码静态剖析 | 144,876 个异常目录区间、1,086,003 个可打印串候选、913,376 条 RIP 引用；属性 ID、训练课程 ID、模块地图与 195 条构建路径 | [REPORT](../tracks/t21_plugin_blackbox/out/REPORT.md) · [t21_plugin_internals.py](../scripts/t21_plugin_internals.py) |

---

## T21 章节：原生插件内部静态证据与 ID 空间

当前 DLL 的 `.xcode` 起始处是 PE 异常目录，含 **144,876 个 `RUNTIME_FUNCTION` 代码区间**，主要在 `.xtext`。线性解码建立 **913,376 条 RIP 相对引用**，其中 **78,611 条**命中 4 字节以上的可打印串起点，覆盖 **15,197 个区间**。这些不是源级函数或符号计数，也不说明整个 DLL 未加密；熵不能独立判断保护状态。

T21 从 `0x035E12C0` 提取属性段的 **51/54** 项名称映射；从 `0x016F25A0` 复核 **62 条训练课程 ID**；训练窗口覆盖 `0x016D0000–0x017A0000`，含 78 个可打印串命中的代码区间，构建路径索引收录 **195 条**。见 [T21 报告](../tracks/t21_plugin_blackbox/out/REPORT.md)，内含 `TRAINING_MANAGER` 两个候选虚表的 RVA 与验证方法。

| 收尾轨道 | 已验证 | 未验证 |
|---|---|---|
| [属性 ID 与人格字段](../tracks/t21b_attr_space/out/REPORT.md) | 51 项主属性；8 项人格字段的 4CC 与输出偏移；掩码配置读写锚点 | `0x27 / 0x28 / 0x42` 名称、球探/UI 可见条件 |
| [训练成长](../tracks/t21c_training_growth/out/REPORT.md) | DLL 与 JSB 名称匹配 **58/62**；确认日程模板保存 16 位课程 ID | 训练成长权重与写回公式 |
| [CA/PA](../tracks/t21d_ca_pa/out/REPORT.md) | 编辑器 XML 字段和位置权重定义；`0x04C2C810` 是登记初始化，不是已证实的评分函数 | 人员记录字段偏移、实际权重、评分公式和星级换算 |
| [仓库整理](../tracks/t21e_repo_final/out/REPORT.md) | 固定回归清单、目录导航与缓存重建说明 | 自检通过只表示已报告的证据通过复核 |

## 三、沉淀的 21 个纯离线 Python 可复用核心库（`lib/`）

| 模块 | 功能 |
| :--- | :--- |
| [afe_codec.py](file:///<fm27game>/lib/afe_codec.py) / [w2_02_containers.py](file:///<fm27game>/lib/w2_02_containers.py) | FMF v8 归档读写与无损回写、zstd/TADC 容器底层原语 |
| [jsb_codec.py](file:///<fm27game>/lib/jsb_codec.py) | `.jsb` 二进制 JSON 完整语义编解码与节点修改（295/295 `diff=0`） |
| [tac_codec.py](file:///<fm27game>/lib/tac_codec.py) / [tac_semantic.py](file:///<fm27game>/lib/tac_semantic.py) | `.tac` / `.stra` 战术 11 对 IP/OOP 槽位解码、阵型改写与无损回写 |
| [pkm_codec.py](file:///<fm27game>/lib/pkm_codec.py) | `.pkm` 比赛录像区块解析、人员/伤病/内嵌战术提取与双样本对比 |
| [bta_codec.py](file:///<fm27game>/lib/bta_codec.py) / [bta_bitfields.py](file:///<fm27game>/lib/bta_bitfields.py) | `ball_physics.bta` 7 张稀疏 3D 表读写（112,475 行 `diff=0`）与精确位域拆分 |
| [sianim_codec.py](file:///<fm27game>/lib/sianim_codec.py) | `sianim` `.amd` 定长表与 `.cat` v38 / `pack.cat` 路径表解析 |
| [ltc_codec.py](file:///<fm27game>/lib/ltc_codec.py) | `.ltc` / `.ltf` 双向编解码（含内联性别变体与 XXH64 skippable frame 索引） |
| [db_evolution.py](file:///<fm27game>/lib/db_evolution.py) / [db2700_reader.py](file:///<fm27game>/lib/db2700_reader.py) | FM23–FM27 八代 `.dat` 容器分类演化扫描与 `2700_fm` 记录级跨表读取 |
| [il2cpp_v39.py](file:///<fm27game>/lib/il2cpp_v39.py) / [il2cpp_enums.py](file:///<fm27game>/lib/il2cpp_enums.py) | Unity 6.3 IL2CPP v39 元数据 + 2,143 枚举 19,340 成员全量实证解码 |
| [usym_parser.py](file:///<fm27game>/lib/usym_parser.py) / [x64_static_probe.py](file:///<fm27game>/lib/x64_static_probe.py) | `il2cpp.usym` v2 363 万条 RVA 索引 + PE `.pdata` / x64 RIP-relative 静态分析 |
| [unityfs_codec.py](file:///<fm27game>/lib/unityfs_codec.py) / [unity_serialized.py](file:///<fm27game>/lib/unity_serialized.py) / [unity_typetree.py](file:///<fm27game>/lib/unity_typetree.py) | Unity 6.3 UnityFS v8 读写 + LZ4HC 无损重打包 + v22 `SerializedFile` + 递归 TypeTree 反序列化 |
| [addressables_catalog.py](file:///<fm27game>/lib/addressables_catalog.py) | Unity Addressables v2 `catalog.bin` & `catalog_info.bin` 全量索引解析 |

---

## 四、已知边界（仅两类超出当前只读安装目录的缺口）

1. **原生代码语义尚未穷尽**：T21 对当前 `game_plugin.dll` 的部分代码建立静态区间与引用索引；已确认与未确认的事项分别见上表。不将索引规模视为语义恢复程度。
2. **安装目录未附带的运行时样本**：
   - `.fm` 玩家存档格式（需外部提供存档样本）；
   - 完整 90 分钟比赛 `.pkm` 时间轴帧流 & 单变量修改的 `.tac` 心态/指令对照样本（安装目录内 2 份 `test match` `.pkm` 缺完整时间轴，90 份官方 `.tac` 心态均为 `0x04 Balanced`）。

---

## 五、一键全量回归命令

```powershell
cd <fm27game>
py -V:3.12 -B scripts\run_all_selftests.py
```
