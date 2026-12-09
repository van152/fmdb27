# FM24 Mod 能力边界：资源、数据与规则路线

## 结论

**FM24 可以做很深的“数据/规则/表现/参数”Mod，但不是开放任意游戏逻辑的脚本沙盒。**

本轮已切换方向，不再推进退役部分。只读检查当前安装及用户已有资源，编写读取器并解包到工作区；没有启动游戏、写进程内存、修改游戏安装目录或现有 Mod。以下“已确认”指静态内容与结构，不等于修改后的运行效果已验证。

- 游戏：Windows x64，`24.4.2+2081827`。
- 工作区：`D:\tmp\fm24`。
- 对象：**本机当前安装**，未与 Steam 官方原始资源逐一校验，不能把所有数值称为原版默认值。

## 一、可以改到什么程度

| 层级 | 可做内容 | 主要入口 | 边界 / 存档要求 |
|---|---|---|---|
| 名单与世界设定：成熟 | 人员、俱乐部、属性、合同、财务、国家及赛事等数据调整；历史或架空数据库 | 官方赛前编辑器、`editor data` 的编辑器数据 | 赛前数据通常须新开档，不会自动重建旧档世界 |
| 赛事规则：成熟但受规则系统约束 | 联赛层级、升降级、多阶段杯赛、赛程、积分、奖金、换人规则、名单限制、转会窗、劳工证等 | 赛前编辑器高级规则 / XML | 只能组合引擎已有规则表达方式；要通过规则验证，并跨赛季测试 |
| 界面与信息展示：成熟 | 球员页、统计面板、比赛记分牌、布局、配色、字体、图片和已有属性的呈现 | `skins`、`panels`、`properties`、`classes` | 皮肤可以调用已有控件/动作/属性，不能凭空创造后台业务逻辑；通常可配合现有存档使用 |
| 美术与声音：成熟到中等 | 头像、队徽、球衣、背景、球、广告、声音和比赛解说资源 | 图片映射、DDS/WAV/IVF、比赛事件与资源包 | 新增复杂 3D 模型/动画还需要专有格式及导入链，不能承诺直接用 Blender 导出就能加载 |
| 训练系统参数：本机已解码，值得优先研究 | 课程训练哪些属性、主次权重、每周限制、训练模板，以及体能/疲劳/伤病等相关效果表 | `game_simulation/training.fmf` | 改参数不等于重写成长算法；效果枚举、特殊值和实际加载时机仍要核对 |
| 比赛与 AI 参数：本机已解码，可实验 | 加速/速度/动作间隔、选人权重、快速模拟统计分布、xG 模型系数等 | `simatch.fmf` 内的多个数据表 | 不是完整比赛源码；不同表服务不同系统，不能把快速模拟表或 xG 系数直接说成完整比赛的进球公式 |
| 媒体与互动内容：部分开放，需加载验证 | 已有问答、叙事、反应数据和条件配置的调整 | `game_simulation/media.fmf` | 有大量 XML/文本，但问题 ID、类型和触发器依赖游戏已实现的系统，不能据此承诺任意新增剧情机制 |
| 任意新玩法 / 核心算法：超出普通资源 Mod | 新后台系统、任意事件回调、彻底重写转会/成长/比赛决策 | 原生程序逆向、Hook 或外部工具 | 本轮未发现可供普通 Mod 使用的通用 Lua/Python/DLL 插件入口；此路线需要另行定位、版本适配和运行验证 |

官方 FM24 手册确认赛前编辑器能修改数据库、创建/编辑赛事，修改数据在新建游戏时选择；赛内编辑器则是另一条修改现有存档的受限数据入口。[官方手册](https://community.sports-interactive.com/sigames-manual/football-manager-2024/enhancing-your-experience-further-r4967/)

## 二、本机已经拿到的证据

### 1. 不需要先给 fm.exe 完整脱壳，就能研究这条路线

安装目录 `special folders.xml` 明确列出 `game`、`game_simulation`、`sitoolkit`、`database/resources`、`simatch`、`simatchviewer` 等资源根，并注释说明：前面的资源根覆盖后面的同名资源。这确认了资源系统具备覆盖语义；**不代表把任意文件放进任意目录都能生效**，还须匹配挂载位置、相对路径与消费者。

现有皮肤的 `skin_config.xml` 包含 `parent=fm` 和 `required_version=24.0.0`，提供真实的继承/版本限定样例。FM24 Base Skin 作者也说明自定义皮肤可缺省回落到默认资源。[作者发布帖](https://community.sports-interactive.com/forums/topic/578692-fm24skin-football-manager-2024-base-skins/)

### 2. 已建立资源目录索引，不是只看文件名猜测

- 共发现 36 个资源 `.fmf`。
- 自写只读读取器成功解析其中 **34 个包、70,139 个成员条目**。
- 将其中小包的 **9,501 个成员** 按实际包内路径解出到 `resources_modding`；逐项核对解压长度和目标文件大小。
- 大型贴图/模型包只读目录，未全部解压。
- `game/ads.fmf`、`Stadium improvements.fmf` 的文件头不是本读取器支持的变体，未强行解包。这不等于它们不可修改。
- **资源包 `.fmf` 与编辑器数据、战术等同扩展名文件不能当成同一种格式。** 本工具不声称能解编辑器数据或存档。

主索引：`modding_resource_index.json`。最初的 `resources_probe` 仅保存独立压缩帧；压缩帧不一定等于完整文件，正式文件归属以 `resources_modding` 和主索引为准。

### 3. 训练：比一般“导入训练计划”更深一层

已完整结构解码下列二进制数据文件，所有输入字节均被解析消费：

| 包内文件 | 本机内容 | 可研究的具体方向 |
|---|---|---|
| `training/training_sessions.jsb` | 44 条课程记录 | `primary/secondary/tertiary` 属性集合、对应权重、`max_sessions_per_week`、战术熟悉度类别 |
| `training/session_item_effects.jsb` | 62 条效果记录 | `condition`、`fatigue`、`happiness`、`injuries`、`sharpness`、`blend` 等字段 |
| `training/training_schedule_templates.jsb` | 164 条模板 | 按比赛数量、赛季阶段、职业状态选择的七天训练安排 |
| `training/training_schedule_templates_fmc.jsb` | 136 条模板 | 另一个版本/模式的数据，不应默认视为当前 PC 模式正在采用 |

例如 `Team Overall` 明确列出训练属性集合，主权重为 100。效果表里的 `-1/0/2` 等值已经能读出，但负号不等于“减少相应量”：它可能是等级或特殊值，未追消费者前不能保证“伤病值改成 0 就永久无伤”。

### 4. 比赛：物理、选人、快速模拟、xG 必须分开看

`simatch.fmf` 有 109 个成员，包括 61 个 `.jsb`、战术模板、比赛事件配置和球物理数据。

- `physics/physical_constraints.jsb`：完整解码为两组版本数据，每组 79 个字段（含版本元数据）。可读出 `acceleration_scaler`、`speed_scaler`、`sprint_speed`、`hard_kick_speed`、各类动作延迟等。**哪组被当前比赛选中、单位及缩放仍需核对。**
- `weights.jsb`：三组版本数据，存在正常一线队、不同程度轮换/预备队等四类选人权重。FM24 版本组的正常一线队配置中，例如 CA 权重 120、PA 90、体能 80、位置能力 150。这些是表内原始权重，不是完整选人公式，也不表示“PA 永远比体能重要”。
- `qme_stat_relevant_attribute_data.jsb`：22 条统计与属性关联，例如 `pass_completion` 关联 `passing/decisions`；关联不代表等权或完整传球公式。
- `qme_distribution_data.jsb`：3,454 条分布记录，含 `normal/binned/poisson/zero`。这是快速模拟路线的研究入口，不能直接外推到完整 3D 比赛。
- `expected_goals/models/*`：多版本 xG 系数。修改统计评估模型不等于保证真实进球率变化。
- `events/match_events.xml` 与 `match_sounds.cfg`：存在比赛文字事件/声音配置，可与 WAV 等资源结合研究解说 Mod。

社区作者已经做过物理参数编辑工具，可作为“现有参数能够被修改”的旁证，不是整套引擎开放的证据。[原作者项目](https://github.com/wonss737/FM24-matchengine-maker)

**二进制编码注意：** `.jsb` 在这些样本里是结构化二进制数据，不应仅凭扩展名叫作 JavaScript 脚本。小整数可内联在类型字节中：在本轮验证的编码中 `0x82` 表示整数 0，不是十进制 130。不能照着 Hex 编辑器逐字节猜数值。结构解码参考了公开的 FM24 读取研究，再对本机样本做完整消费校验。[格式研究代码](https://github.com/appleface2050/FM24-Engine-Research/blob/main/inspect_simatch.py)

### 5. 美术/界面与媒体并非空壳

- `panels.fmf`：3,276 个 XML 面板。
- `skins.fmf`：1,839 个资源成员。
- `media.fmf`：668 个成员，含 534 个 XML、132 个 TXT、2 个 SIT 数据文件。配置有资源枚举和媒体管理器持有缓存的说明，但新增文件是否被接受仍受触发器/ID/加载逻辑约束。
- `simatchviewer-pc.fmf`：目录含 3,869 个 DDS 和 113 个 WAV 等；适合贴图与声音路线。
- `sigraphics.fmf`：可见材质、着色器源码片段及设置；同时存在平台预编译资源。发现源码不等于已具备运行时重编译链。

### 6. 赛事大改有本机实证

本机已安装 `Football Manager 2024 Editor/editor.exe`。只读查看用户已有赛事 XML，确认存在 `fixture_rules`、`squad_selection_rules`、`transfer_windows`、`work_permit_rules`、`subs_rules`、`prize_money`、多阶段赛制和升降级字段。因此“架空联赛/跨国联赛/特殊名单规则”等通常优先走编辑器，不应先逆向 EXE。没有改动这些已有文件，也没有替它们执行规则验证。

## 三、建议优先路线

1. **赛事/世界观大改**：官方编辑器路线最合适，能做内容量最大的 Mod；缺的是规则设计与多赛季验证，不是解壳。
2. **训练平衡 Mod**：已有完整可读数据，适合研究训练属性分配、强度代价与训练模板。可先对单一课程做对照实验。
3. **AI 选人 / 比赛物理调参**：已有具体文件和字段。先确认当前版本选择及消费者，再逐项 A/B 测试，避免把不同子系统混改。
4. **界面信息增强或解说**：覆盖机制成熟，适合不改核心业务的功能与表现增强。

本轮只回答可行性并准备研究材料，不制作或启用具体 Mod。退役功能留给用户安排的另一边处理。

## 四、工具与可复现材料

- 本轮新增下载仅 `zstandard 0.25.0`，安装在 `D:\tmp\fm24\tools\python`，下载缓存也在 `tools` 内，没有全局安装。
- 官方 Resource Archiver 在 Steam 工具中单独提供；本轮未在已检查的同一 Steam 库找到它，也没有安装它。自写读取器已足够做当前只读研究；回包/发布仍需官方工具或另行实现并验证写入器。[SI 社区工具说明](https://community.sports-interactive.com/forums/topic/53880-faqs-useful-resources-read-this-first/)
- `scripts/modding_inventory.py`：安装和用户资源清单。
- `scripts/modding_read_fmf.py`：有目录/边界/解压长度/输出路径检查的资源读取器。
- `scripts/modding_decode_jsb.py`：有限类型的只读数据解码器；71 个样本中 67 个完整解码，4 个遇到未支持类型明确失败，不伪造数值。
- `reports/modding_inventory.json`：原始资源清单。
- `reports/modding_resource_index.json`：34 个资源包的完整成员目录。
- `reports/modding_jsb_decode_index.json`：解码状态、输出位置和未支持类型。
- `reports/modding_findings.json`：关键计数和检查摘要。
- `reports/modding_decoded/`：可直接阅读的数据 JSON。
- `resources_modding/`：按包内路径恢复的完整成员文件。

重跑命令（仅写工作区输出，不写游戏目录）：

```powershell
python D:\tmp\fm24\scripts\modding_inventory.py
python D:\tmp\fm24\scripts\modding_read_fmf.py --extract-small
python D:\tmp\fm24\scripts\modding_decode_jsb.py
```
