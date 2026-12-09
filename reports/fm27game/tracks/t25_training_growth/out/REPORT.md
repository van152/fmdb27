# FM27 T25 训练成长与潜能兑现逆向报告

## 结论与证据边界

目标文件为 FM27 Steam build 26797085，`game_plugin.dll` 文件大小 406,938,072 B，`SizeOfImage=0x1849A000`。本报告把“静态反汇编可复核”“基线实机快照记录”和“待确认的数学推断”分开。**不把训练课程 ID 表、训练课类别权重误称为每课程的属性成长权重；也不把 CA 月变化当成只由训练导致的因果量。**目前可交付的硬证据为单例/对象布局、当前 build 的代码位置和机器码、课程 ID 映射、训练课类别矩阵、500 球员基线统计。完整的属性成长/年龄衰退数值模型仍未完全解出。

安全方面：此目录中的实机结果是既有 `snapshot_t0` 与 `verify_result.json` 的只读采样记录。静态检查通过 mmap 只读 DLL；未附加调试器、写进程或 dump 全内存。当前执行环境无法连接记录中的 Windows PID，因此本轮没有声称重新连接进程。

## 1. `TRAINING_MANAGER` 与实时布局

实机快照记录：全局指针槽 RVA `0x586BEE8`，对象指针 `0xAFD2F6B600`；对象首个 vptr RVA `0x4E8C678`，第二个 vptr RVA `0x4E8C688`。RTTI 名称为 `.?AVTRAINING_MANAGER@@`。当前 DLL 的构造函数 `0x016C2EC0` 可复核地产生两个 vptr：在 `0x016C2F00` 写入 `[this] = 0x4E8C678`，在 `0x016C2F0A` 写入 `[this+8] = 0x4E8C688`。这与基线实机 `singleton_training_manager.bin` 中两个首指针一致。

| 偏移 | 布局/解释 | 实机基线验证 |
|---|---|---|
| `+0x00` | 主 vptr | RVA `0x4E8C678` |
| `+0x08` | 次级 vptr（子对象/接口 vtable） | RVA `0x4E8C688` |
| `+0x18` | 周计数器 `uint32` | 94 |
| `+0x68` | sessions vector（三指针） | 59 项 |
| `+0xA0` | unordered_map 内部 size 槽 | 184 |
| `+0xC0` | unordered_map bucket mask | `0x1FF` |
| `+0xE8` | schedule/template vector（beg/end/cap） | 98 项 |

`snapshot_t0/singleton_training_manager.bin` 是对象起始处 0x2000 字节只读抓取；离线解包只能核实字段形状/值，不能独自证明 C++ 类型语义。vector/map 的解释与指针范围、live 输出交叉验证。两个 RTTI/vptr 地址已确认，但**未能可靠报告全部虚函数槽数量与所有槽目标**：T25 toolkit 对管理器 RTTI 的静态 vtable 扫描返回空表，实机清单也只列出首槽 `0x173D190`。不能把“已核实的首槽”包装成完整虚表。

## 2. 当前 build 核心代码定位（不是旧版 RVA 直接沿用）

当前 DLL 中如下 RVA 经 T25 toolkit 的 PE exception directory 函数边界及反汇编验证（代码 RVA 均相对 DLL image base）：

| RVA | 识别/证据 |
|---|---|
| `0x016C2EC0` | `TRAINING_MANAGER` 构造函数；设置上述两个 vptr |
| `0x016DB2A0` | `TRAINING_MANAGER` 训练状态累计/处理候选；函数边界至 `0x016DF9A3` |
| `0x016ECDE0` | 训练会话记录解析候选 |
| `0x016F25A0` | session name → ID 映射候选；62 项映射由既有静态提取结果记录 |
| `0x0172F5E0` | 序列化/记录字段访问；T21 报告列出 intensity、individual-focus 字段反汇编证据 |
| `0x01450290` | 训练成长主候选；当前 DLL 反汇编函数边界 `0x01450290–0x01459BBD`。相较旧 build 的 `0x01407A80`，本 build 新 RVA 为 `0x01450290`，不能再使用旧地址 |
| `0x0166BF10` | 年龄里程碑候选；函数边界 `0x0166BF10–0x0166C52B` |
| `0x03775D70` | 球员 progression/CA 处理候选；边界 `0x03775D70–0x03786C0D` |
| `0x050321B8` | 9 类属性索引静态表（JSON 中按 9×19 字节读取） |

当前 build 对 `0x01450290` 的首段可在 `verify_training.py` 中复查：`0x01450325` 读取对象 `+0xB9` 的课程/类型 byte，`0x0145032C` 用该 byte 索引对象表 `+0x108`。这与旧版 `0x01407A80` 的显著特征相符，支持同一逻辑家族的 relocation。**这是定位和特征吻合证据，不是完整伪代码语义证明**；若需要函数级语义，应继续标注参数、分支和调用图。

另一个版本无关的交叉校验：`0x03775D70`、`0x0166BF10` 在当前 DLL 可被识别为有效函数，但其符号化职责来自既有分析命名，不应只凭函数大、浮点指令多即认定数学公式。`0x016DB2A0` 更是 manager 工作链候选，不等于全部属性写回逻辑。

## 3. 课程数据、session 权重与属性表

`training_formulas.json` 包含完整 `training_session_name_to_id_62`（62 个名称/ID），以及实机解析出的 `live_training_sessions_59`（59 个活动 session 结构）。每个活动 session 保留其 `unit_category_weights` 和 `unit_target_attributes`：四个 unit（goalkeeping/defending/midfield/attacking）到九类训练重点及属性目标。这是**训练课程/训练单元类别权重**，不是发现了 62 项“每项课程直接乘入球员属性成长的浮点系数”。T21 的既有报告同样明确指出，session ID 解析路径中没有证明该属性成长权重表。

九类属性分类表取自 RVA `0x050321B8`，JSON 记录每类属性索引/名称。静态结构为 9 行、每行 19 字节；`cat1_goalkeeping` 标为 GK 专用。该表说明课程强调类别如何对应属性集合，不说明每周获得多少 CA 或每项属性的最终增量。

训练状态/字段可由球员样本与 T21 的 `0x0172F5E0` 证据交叉检查：club intensity `+0x1F3`（s8）、national intensity `+0x1FD`（s8）、individual focus 指针 `+0x198` 后记录 `+0x6`（s8）；样本脚本另外读取九类字段 `+0x1F4..+0x1FC`、last processed week `+0x1C8`、pressure/professionalism XP `+0x1E6/+0x1E8`。这些是布局/序列化证据，不足以单独推导 XP 与成长的换算率。

## 4. 球员布局与基线统计

实机样本通过 `players_sample` 阵列抽样 500 人；`verify_result.json` 记录 `CA<=PA: 500/500`、`peak_CA>=CA: 500/500`、有月变化历史 `499/500`、九类训练值非零 `500/500`、个训指针有效 `367/500`、额外训练指针有效 `277/500`、`player+0x100` 有效指针 `210/500`。`player+0x100` 是样本中检查的指针区域；没有进一步的 RTTI/目标对象解码证据时不强行指定其业务类型。

月 CA 环形记录脚本读取 `+0x220` count、`+0x221..+0x22C` 12 个 signed-byte delta、`+0x22D` ring index。按该脚本的历史值统计：15–20 岁平均 12 个月 CA delta `+6.42`，21–25 `+1.05`，26–29 `-0.61`，30–33 `-4.01`，34+ `-9.12`。这些仅是某一存档/日期的相关性统计，不是年龄因果曲线，也混有比赛、伤病、退役/回归、成长批次等因素。

个体报告中的 milestones model（JSON 中 `age_milestones_formula_0x0166BF10`）保存了既有反汇编解读，包括 GK/outfield 基准年龄、injury proneness / determination 等条件和 longevity 调整。**具体分支语义、阈值和公式尚未达到独立逐分支反汇编审计标准**，故这里不作为已确认的完整引擎公式。相同限制适用于 JSON 记载的 PA caps、CA attenuation、教练/设施阈值、强度乘数及 personality XP level-up 阈值：保留为待审计提取假说，不对外声称已证明。

## 5. 当前能与不能回答的训练模型问题

- **已验证**：当前 build 管理器地址/vptr、管理器关键容器计数；62 项课程 ID 名称表、59 项活动 session 及类别权重；九类属性索引表；训练状态历史字段；候选处理函数当前 RVA。
- **未完整还原**：每课程对属性成长的独立权重、训练与比赛经验的最终占比、教练星级和设施如何按公式入算、CA 趋近 PA 时完整衰减/属性写回数学过程、年龄衰退完整曲线及人格系数。JSON 中没有足够证据形成这些量的完整、可复现原始公式。
- **不应解读为“全部 62 项课程权重已提取”**：62 项是 name→ID；59 项 live records 的类别向量是类别/属性目标权重。两者概念不同。

## 6. 验证与可复现性

`verify_training.py` 在 Windows FM27 环境中使用 `t25_live_broker` 的只读进程访问和互斥锁，按目标 PID/模块 profile 读取单例、training sessions 与球员块，并将结果写入本目录。安全约束：仅 `PROCESS_VM_READ | PROCESS_QUERY_INFORMATION`；不写入目标；不附加调试器。`verify_result.json` 是一次成功基线（PID 2436、module base `0x7FF9BBE50000`、500 样本，`all_checks_passed=true`），结果时间 `2026-12-04 01:43:25`。脚本默认硬编码 Windows 工具路径及 PID，因此需要在相同 Windows/FM 运行环境重跑；Linux 环境不能直接复现实机访问。

静态复核命令（在项目配置好的 Python 环境）：

```text
python scripts/t25_re_toolkit.py vtable-name 0x4e8c678
python scripts/t25_re_toolkit.py disasm 0x16c2ec0 --max 18
python scripts/t25_re_toolkit.py disasm 0x1450290 --max 40
python scripts/t25_re_toolkit.py disasm 0x3775d70 --max 25
```

结果 JSON 中 `rva_map`、完整 62 项映射、活动 session 权重以及采样详情为可机器读取的提取档案；本报告明确标注了需要后续审计的数学项，避免超出证据地宣称“完整原始公式”。
