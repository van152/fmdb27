# FM27 v27.0.1 全仓库成果总览（早晨速读版）

> **一句话结论：** Waves 7–9 已形成从数据库字节解析、全库球员仓储、Unity/IL2CPP 数据面，到 plugin/editor 静态索引、经验模型和皮肤/本地化工具的可查询交付链；所有 23 个 wave 工作项均有产物，A4 统一 SDK 与回归套件已落盘。刚才执行的集成验收 **20/20 PASS**。这不是“全部游戏语义已破解”：CA/RCA、训练成长、xG 实际运行时路径、转会/青训算法及多个 opaque 格式仍 held；L4 动态验证为 **0**。

## 0. 现在先跑这三个命令

在仓库根目录 `<BYOG_PATH>`

```powershell
# 一键完整回归；会刷新本目录 verification_matrix.json
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/verify_all_waves.py --selftest

# 球探检索：位置 ST、Finishing >= 15、Pace >= 15
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py players --pos ST --min-attr PDfn=15 --min-attr PDpc=15 --limit 20

# 读取已验证的球员 69B 数据并给出 M1 CA 代理（不是游戏官方算法）
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py estimate 29179241 --target CA
```

运行矩阵：`out/verification_matrix.json`。机器可读文件级资产清单：`out/master_inventory.json`。

## 1. Wave 7 — 数据层全量（w1–w6）

| 工作项 | 硬交付与指标 | 边界/下一步 |
|---|---|---|
| **W1 人物/历史/语言** | `people_db.dat` 与 `basic_people_db.dat` 各 701,095 行；people payload 445,113,621 B，EOF/footer 闭合、diff=0；人物 type 1–5 全覆盖。历史档 6 份往返逐字节相同；语言档 800/800 成员闭合。 | BASIC_PERSON 不是全人物变长字段宽表；姓名、历史及所有变长字段没有全部归并成独立关系库。L4=0。 |
| **W2 79 编号表** | 13 个 `.dat` 范围的 79 张编号表；总行数 3,301,147（表间重复计数）；词典 XML named 10,708 / 总字段槽 12,930。summary 32 bodies，报告 SHA-256 重组恒等、diff=0。 | 未命名字段、extra 与 summary opaque 保留 unknown/held；不要将行数和字段槽数等同于语义覆盖。 |
| **W3 FMF/JSB/XML** | 267 个扩展文件、14 个 FMF；语义文档 901、关键词资源 512。JSB 227/228 解析闭合；XML 21 个 well-formed。 | 一项 `qme_distribution_data.jsb` 在 offset 40999 遇到未支持分支；36 个 unsupported DBC 等状态不伪造闭合。 |
| **W4 比赛/战术/物理/动画** | simatch/simatchshared 各 260/75 members；合计 228 JSB、90 TAC、11 STRA；TAC/STRA 全闭合；PKM 重组闭合；BTA 7 表、112,475 行；sianim 71 文件。 | 1 个 JSB held；PKM 事件语义、TAC tail、BTA 单位、CAT 精确索引和 clip/schema 连接未闭合。T08 与本安装 pack.cat 差 1 条，已定位为安装副本差异。 |
| **W5 Unity/Addressables** | 810 UnityFS v8 bundles、822 CAB、457,789 objects；81,133 MonoBehaviour/TextAsset TypeTree 解码，全无 trailing bytes；扫描错误 0。 | Catalog parser 不等于完整 asset/dependency graph；不是所有内建对象/纹理/音频流都已语义解析，更不代表可通用替换资产。 |
| **W6 IL2CPP / native 桥接** | 143 images、20,104 types、143,695 methods、91,932 fields、2,143 enums / 19,340 members；284 plugin exports，108 托管 native 方法（99 Marshal）。 | Metadata 名称完整不等于普通字段签名、偏移、ABI 与运行时行为已知；62 训练 ID/有限属性映射不能外推。 |

## 2. Wave 8 — 深夜深挖（o1–o9）

| 工作项 | 硬交付与指标 | 关键边界 |
|---|---|---|
| **O1 SQLite 球员数仓** | `fm27_warehouse.sqlite` 约 1.63 GB；701,095 basic_people、521,500 player_attributes，`v_players_full` 521,500 行。15 位置 + 54 PD 属性；UID/ordinal 唯一。 | 69B block 已修正为 `body[30:99]`，与 editor.exe Unicorn reader caller VA `0x140D50E25` 一致；5 球员 native bytes 全匹配。只读球探查询。 |
| **O2 held/opaque 闭合** | 汇总 700 条继承字段证据；六个 server/client 表 held 总数报告为 562。summary 32 bodies，opaque byte 统计在来源报告间出现 5,204,977 与 5,235,575 两个值。 | 数字口径差异尚未调和；不得选一个冒称权威。reader/未知字段仍 held；本轮未完成新增 getter/setter 语义逆向。 |
| **O3 比赛资源取证** | 对失败样本、CAT、TAC tail、DLL 字符串/xref 做独立复核；确认不同安装副本 pack.cat 分别 5,819 与 5,820 路径。 | 不支持的 JSB 并未被修复；CAT 记录格式、TAC opaque tail 和 PKM 事件语义仍 unknown。 |
| **O4 plugin 静态图谱** | DLL SHA-256 `f79b0a34…a8b91196`，ImageBase `0x180000000`；144,550 function ranges，18,667,180 decoded instructions，907,362 RIP refs，1,032,759 direct calls，5,202,663 字符串候选；SQLite 约 286 MB。 | 线性解码/字符串命中是静态线索；0 个严格 COL→vftable，不得声称 plugin 虚表恢复完整。索引只适用于该 hash。 |
| **O5 训练成长静态探针** | 当前 DLL 限定反汇编、3 个 64-slot 跳表共 192 个 case；共享数值 helper callers 与 O4 三跳审计已留证。 | 尚无课程/schedule→玩家属性写回闭环；成长公式、训练收益/疲劳/伤病等保持 held。 |
| **O6 CA/PA/RCA 统计** | 517,459 type-2 球员；349,033 行进入 NNLS。位置 slot holdout R²约 0.219–0.383；数组/权重可复验。 | 这是横截面统计代理，不是原生公式；没有独立 RCA 标签。位置 byte→native 名称和双足影响未证。 |
| **O7 xG/评分/动量静态分析** | 当前 game_plugin.dll 的函数边界、RIP 字符串 xref 和候选 logistic 形态路径有精确 RVA/L3 指令证据。 | 候选 logistic 路径未证明消费 198 个 xG 模型；评分与 momentum 的配置注册不等于运行时 consumer/更新方程。 |
| **O8 转会/财政/regen** | 144,550 runtime function ranges；目标扫描保留 15 个文字/RTTI refs、13 个严格 vtable 结果、28 个重点函数完整反汇编。 | 身价/工资、AI 转会、regen、球探、FFP 公式及完整因果链未闭合。 |
| **O9 皮肤/汉化工具** | `o9_modding.py` 支持 LTC patch、FMF member patch/repack、skin-template、UnityFS probe；真实 languages.fmf 26 members，改 1 项，未改 25 帧逐字节相同且目标 readback exact。静态报告含 47 类型、299 method hits、191 native slices。 | 不提供通用 Unity asset 替换；皮肤 root/优先级、serializer 细节和动态视觉验收 held；未启动游戏。 |

## 3. Wave 9 — Marathon（m1–m8）

| 工作项 | 硬交付与指标 | 关键边界 |
|---|---|---|
| **M1 CA/RCA 代理** | `fm27_rca_engine.py`：14 modeled positions × 54 attributes，15 位置输入；批处理全库验证 317,899 行，shape `(317899,14)`、数值有限。 | M1 统计 NNLS 代理，不是 verified CA/RCA；SW 不建模，PA target 不是 RCA。 |
| **M2 Regen/转会/球探/FFP** | 530 个唯一函数 RVA、435 函数的完整指令序列、136,189 指令记录、10,242 条 direct calls；5 张 youth switch table。 | 间接边、业务字段语义和公式未闭合；总典不是全 DLL CFG。 |
| **M3 比赛模型/核心** | 198 JSB = 187 个版本模型（17×11）+ 11 config；30 组 × 52 rating coeff；48 momentum rows；模型 member hash/selftest。 | 系数/表值可复核，但归一化/概率转换、评分应用次序、动量累加衰减和 runtime consumer 有未证分支。 |
| **M4 训练代码数据流** | sessions 59、categories 6、standard schedule 99、FMC 56、generated constants 13；关键配置字段、RVA 证据已汇总。 | 训练课程如何影响属性/CA、condition/fatigue/injury 的结算公式未被证明。 |
| **M5 plugin RTTI/vftable** | 6,411 TypeDescriptor、5,987 COL/hierarchy、4,138 vftables、7,432 slots；严格槽目标命中异常目录函数入口。 | 保守 ABI atlas，不保证找到所有表/Thunk；需要按目标类查而非推成源码级类定义。 |
| **M6 Analytics Webapp** | Scout Toolbox 本地 UI/API；E2E 6 tests、unit 7 tests、selftest、JS syntax 均通过；5 球星 UID/CA/PA/位置被断言。 | 是本地只读分析工具，不是联网或游戏内插件；启动命令见后文。 |
| **M7 模拟器核心类** | 以 M5/O4/O1 交叉；关键词总体 880 RTTI 类、574 vtables、1,015 slots、1,140 ctor candidates。 | 伤病、体能、士气、合同/财政与 game_plugin 对象布局公式仍未闭合；字符串不是执行路径证明。 |
| **M8 Editor 静态 atlas** | editor.exe 52,636,672 B，ImageBase `0x140000000`；69,401 functions、6,826,038 instructions、306,434 refs、401,749 calls、2,733 vftables、5,339 slots；SQLite 约 331 MB。 | CA/RCA 公式、summary/extra 专属 reader 仍 held；未做动态加载验证。 |

## 4. A4 新增统一资产与接口

- `master_inventory.json`：1,084 文件、6,545,669,062 bytes；递归覆盖 w7/w8/w9 与 `game_engine`，含路径、文件大小、状态、JSON 指标、SQLite schema/行数及 runnable candidates。
- `fm27_master_sdk.py`：只读 SQLite API/CLI，整合 O1、M1、M3、O4、M5、M8 和 O9。数据库以 `mode=ro` + `query_only` 打开。
- `verify_all_waves.py`：只读回归；O1 selftest 的唯一 fixture-cache 写入被拦截，未触碰其 worker 输出。
- `verification_matrix.json`：本次实际 **20 checks, 20 PASS, 0 FAIL**。含 4 DB `PRAGMA integrity_check`、8 CLI selftests、5 球星 L3 69B 一致性和 3 静态索引可用性检查。

### SDK Python API

```python
from fm27_master_sdk import FM27MasterSDK
sdk = FM27MasterSDK()
players = sdk.search_players(name="Haaland", position="ST", min_attributes={"PDfn": 15})
proxy = sdk.estimate_player(29179241, target="CA")
model_index = sdk.match_summary()
# 再按源模型约定调用 sdk.predict_xg(...), sdk.rating_delta(...), sdk.momentum_increment(...)
plugin_hits = sdk.plugin_search("training", limit=20)
rtti_hits = sdk.rtti_search("TRANSFER_MANAGER", limit=10)
editor_hits = sdk.editor_search("ACTUAL_PLAYER", limit=10)
```

CLI 子命令：`players`, `estimate`, `match-summary`, `xg`, `rating`, `momentum`, `plugin`, `rtti`, `editor`, `o9`, `selftest`。详细帮助：

```powershell
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py --help
```

其他常用查询：

```powershell
# 精确 UID / 名称 / 多属性筛选
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py players --uid 85139014
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py players --name Yamal --pos AMC --limit 5

# xG raw coefficient dot product；必须提供该 shot model 所需 normalized features
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py xg regular --version 27_0_1_42 --feature fraction_of_goal_visible=0.5

# 表值算术/查表，不等于运行时比赛结果
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py rating 0 --event Goals=1 --event Assists=1
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py momentum CBE_END_SHOT_GONE_IN FINAL_SIXTH CENTRAL_THIRD

# plugin 字符串候选、RTTI/虚表查询
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py plugin training --limit 20
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py rtti TRANSFER_MANAGER --limit 10
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py editor DATABASE_SUMMARY --limit 10

# O9 自测；模板/patch 命令均需明确提供 output 路径
py -V:3.12 -B scratch/w10_overnight_autonomy/a4_unified_fm27_sdk_and_docs/out/fm27_master_sdk.py o9 -- --selftest
```

xG feature 示例只演示 CLI 参数格式；模型需要的完整 predictor 名称必须由所选模型自行提供，接口会对缺失输入报错，不会默认补零。

### M6 Scout Toolbox

```powershell
py -V:3.12 -B scratch/w9_marathon/m6_fm27_analytics_webapp/out/fm27_scout_server.py --open
# 浏览器 http://127.0.0.1:8765/；Ctrl+C 停止
```

本地服务基于只读仓库；需要无窗口/E2E 时分别按 `out/REPORT.md` 中 unittest 与 `test_fm27_scout_e2e.py` 命令执行。

## 5. 已证、未证：读数时的防误用表

### 可作为硬结果使用

1. **数据壳和已实现解析路径**：当报告给出 L1 闭合时，具体字节范围、记录数、hash/diff/EOF 可复验。
2. **O1 球探字段**：521,500 行属性表，15 个位置值 + 54 PD 字节；5 张球星卡的 SQLite block 与 source/L3 native block 完全一致。属性值按 FM 原始 0–20 byte，不是 1–100。
3. **M3 配置矩阵**：198 份 JSB 来源成员 hash 可校验；rating/momentum/xG 原始表、系数点积与输入可重算。
4. **静态索引本身**：按二进制 hash 使用 O4/M5/M8 的已索引字符串、RVA、函数、COL/vtable/slot/指令数据。索引行存在属于可验证事实。
5. **O9 对明确支持的 LTC/FMF 操作**：自测/真实样本有目标 plain readback 与未改压缩 frame 保持 byte-exact 的证据；仍不得扩成 generic UnityFS replacement。

### 严禁升级成官方公式/完整语义

- **M1/O6 不等于 CA/RCA 游戏公式**：M1 是统计回归，O6 holdout R²有限；“PA proxy”不是 RCA。
- **M3 xG sigmoid 不等于游戏预测**：原始模型系数可还原，feature preprocessing、尺度/输出概率和 DLL 消费链仍不完全闭合。
- **M3 评分 / momentum 表不等于比赛运行时**：role→set 映射、调用时序、缩放舍入、衰减/clamp 未证。
- **训练/regreneration/transfer/finance**：字符串、RTTI、相对跳表和少数 xref 只能定位候选；算法和实际业务数据流仍 held。
- **W5 Addressables/UI**：资产解析可用，不代表运行时 binding、依赖图、覆盖顺序或普通资源重打包已验证。
- **Editor 反汇编**：通用 reader/writer 或 RTTI 类存在，不证明其专门读取 summary.dat/server_extra/client_extra。
- 所有 L3 结论依赖精确的构建 hash/RVA；升级 DLL 后必须重新校验身份，不能按旧 RVA 直接套用。

证据标记：**L1** 字节级闭合；**L2** 独立参照/交叉对照；**L3** 指明二进制与精确 VA/RVA 的静态反汇编/仿真；**L4** 真机/运行时加载。当前总体 **L4=0**。某报告中的局部 L3 不自动给同主题的公式升级证据等级。

## 6. 明早建议推进次序

1. **保全基线**：保存 `verification_matrix.json`、`master_inventory.json`、文件 hash；任何 rebuild 或新 DLL 都写专属 scratch，先做源 hash 对照。
2. **先解决低成本数据差异**：对 O2 两份 summary opaque count 对齐其 body 范围/计数定义；记录差异来源后再更新字典。不要只覆盖数字。
3. **选一个动态探针问题，不要泛扫**：推荐第一目标选“Editor 真实只读加载/显示 O1 五张已知球员卡”或“单个 skin manifest 的 loader 接受/拒绝路径”，以可重复的一个输入/一个可观测输出定义假设。
4. **权限闸门**：任何 L4 进程启动/attach 前，必须取得用户明确批准并由coordinator明确授权；普通 worker 不得启动 FM/Editor 或 attach。无批准只做静态/离线探针，不将路线图当作授权。
5. **进程边界与数据保护**：严格遵守 AGENTS 外部目录只读；对获批的单点任务也不得向 `<BYOG_PATH> 或真实用户文档写入任何字节。若要加载修改样本，用 `CreateFileW` 只读重定向至任务专属 scratch；只在确认无真实路径写请求后继续。`
6. **每次实验先留基线再变一个变量**：固定二进制 hash、输入 hash、命令/版本、预期结果；只变一个字段/manifest 项；收集 loader 日志、错误码、输出差异/reader buffer；至少两次重复与一个负对照。
7. **故障和清理**：新进程只能由获批专属任务创建，并必须 `try...finally` 终止自身进程、释放 hook/句柄、清除临时文件；保存最小化 trace 与清理证明。未达证据标准的结果记 `held/unknown`。
8. **验证并合入**：将新 trace 和脚本留在独立 `scratch/<task>/out/`，写 JSON + REPORT + DONE；coordinator审阅后才更新正式报告，最后重跑本目录 `verify_all_waves.py --selftest`。

### 建议优先探针：O1/O1-Editor 卡片显示链

已知 UID：Haaland `29179241`、Mbappé `85139014`、Yamal `2000256231`、Rodri `67217524`、Courtois `18026122`。基线存于 O1 `player_attribute_validation.json` 与 SQLite。先静态定位属性 getter/记录加载路径（M8/O4）；若获批，再使用只读源库/隔离副本、只读重定向与一张已知 UID 验证编辑器读取位置/属性，随后再测负对照 UID/属性。明确区分“editor 显示值正确”与“native 公式/字段语义闭合”。**这是一条待批准计划，不是本轮已执行的动态测试。**

## 7. 来源导航

- 全量资产：`out/master_inventory.json`
- 自动回归及逐项日志：`out/verification_matrix.json`
- W7：`scratch/w7_datalayer_full/w{1..6}_*/out/REPORT.md`
- W8：`scratch/w8_deep_overnight/o{1..9}_*/out/REPORT.md`
- W9：`scratch/w9_marathon/m{1..8}_*/out/REPORT.md`（另有分轮报告）
- SDK：`out/fm27_master_sdk.py`
- 验收脚本：`out/verify_all_waves.py`

---

**早晨阅读结论：**现在已经有可信的数据层、查询工具和静态程序图谱；该把它们当作“高质量观测/复现基座”，而不是宣称所有 FM27 算法已逆向。动态路线必须先获授权、逐假设隔离验证，并保留 unknown。
