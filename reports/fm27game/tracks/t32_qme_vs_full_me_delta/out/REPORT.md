# T32-07 Deep Dive：QME 分布采样实现与 Full 3D ME 证据边界

> Build 26797085 / `game_plugin.dll`。本报告记录此次新增定点反汇编成果。**没有完成完整 Quick Match 对局主循环逆向**：不将分布对象的采样器误称为整场比赛模拟器。

## 1. 结论与范围

本轮将分布实现下探到了原生采样子程序与 RNG 叶子：Poisson 小参数分支、Poisson 大参数拒绝采样路径、normal 的 MT19937 初始化及 normal helper、binned 和 zero 类型的虚函数实现都已定位。精确函数范围/指令锚点列于下文，验证脚本自动核对 `.pdata` 边界。

**仍未闭环：**

1. QME 对局开赛、时间片/回合、双方球队输入到参数表选行的主路径；QME 主流程调度入口、关键跳转表和完整 caller graph。
2. 上述 distribution 对象怎样连接到进球、射门、xG、控球、牌、换人、伤病及赛后评分/统计写入。两份 QME 表里没有完整的这些类别和接线证据。
3. 初始化到具体随机源的全链路、构造参数、每次比赛 seed 语义。若函数通过静态初始化函数指针表间接调用，仅靠静态 PE 文件内容不能可靠还原该指针当前运行时的 target。
4. 与 Full 3D ME 同 seed 同阵容对照的误差、权重差或结果胜率。

因此新增 `reimpl_qme_simulator.py` 是**窗口化分布表采样器**，不是 1:1 QME match engine；不可用于声称胜平负、进球总数或真实赛后评分可复现。不得把其 1,000 次抽样误报成 PID 29412 的 1,000 场原生比赛。

## 2. 静态表资产

### 2.1 两张 QME JSB

- `qme_distribution_data.jsb`：625,403 B，SHA256 `f9296e513a525f7b0c31e41531ae231f50ceed91449c660fad52385dbb94fbf6`。上游实际 JSB 解码编目为 3,410 条结构记录；distribution types 为 poisson 2,011 / normal 705 / binned 626 / zero 68；CA 窗口 `[0,99]`、`[100,129]`、`[130,200]`。
- `qme_stat_relevant_attribute_data.jsb`：1,608 B，SHA256 `38c6bc5d449097ffaa98901dc759eb460d7416b04696ad37111a8bd34584cfb1`，上游解码 99 条。举例：`passes_attempted → passing, work_rate`；`dribbles → dribbling, flair, pace, acceleration`；`distance_run → work_rate, stamina, pace`。
- `qme_engine_catalog.json` 中分布统计类型为 22 项。只有数据表结构证明，不代表每个记录在对局中都按所猜想方式被消费。Normal variance 按原生采样器读取并开平方（详见下文）。Binned 的 vector 里 `-7` 是缺桶 sentinel，不能把它当概率；输出桶槽位须保留原始索引。

### 2.2 数据选择器与参考实现

`reimpl_qme_simulator.py` 实现：

- `CA` 在上述三个窗口中查找；输入属性值落在 attribute window、position 与 stat_type 同时匹配时，要求恰好一个记录，否则明确失败。
- `zero → 0`；`poisson →` 根据表 mean 采样（lambda<30 用 Knuth 乘积法）；`normal → N(mean, sqrt(variance))` 后随机 ±0.5 抖动、截断并取绝对值（近似）；`binned →` 忽略 `-7` sentinel 后按非负权重采桶，保留原始槽号。
- 固定 seed 的 Python RNG 只为可重复的表实验；native RNG 不同，因此该模块不宣称 1:1。

示例：`python .../reimpl_qme_simulator.py --ca 110 --attribute 12 --position midfielder_centre --n 1000`。固定 Python seed=1 对 `passes_attempted / pass_completion / key_passes` 的样本均值分别为 `54.487 / 8.259 / 1.088`（各 1,000 draws）；这是单条分布记录抽样，不是比赛模拟，也不是对 native 输出的误差指标。

## 3. 原生分布 sampler 反汇编

下述 RVA 来自 `t25_re_toolkit.py vtable / pdata / disasm` 对磁盘 DLL 的定点分析；这些是文件 RVA，不使用反汇编器附加 PID。

### 3.1 类 vtable 和函数范围

| 类 | vtable RVA | vfunc RVA（依序） | 备注 |
|---|---:|---|---|
| `POISSON_DISTRIBUTION@simatchshared` | `0x52A4078` | `0x45761E0`, `0x4575B40` | 第二个函数为非平凡 sampler |
| `NORMAL_DISTRIBUTION@simatchshared` | `0x52A40B8` | `0x4576240`, `0x45760C0` | 第二个函数为 normal sampler |
| `BINNED_DISTRIBUTION@simatchshared` | `0x52A4098` | `0x4576210`, `0x4575FA0` | 第二个函数为 binned sampler |
| `ZERO_DISTRIBUTION@simatchshared` | `0x50E1318` | `0x3ADF5F0`, `0x4575B30` | `0x4575B30: xor eax,eax; ret` |

`QME_STAT_MANAGER` vtable `0x50E0FC0` 只由 toolkit 解析到其首项 `0x3ADF540`；它是短构造/清理代码，不能充当 QME 全场 main loop。`PLAY_FIXTURE_MANAGER` vtable `0x4E0C5B0` 首函数 `0xE0EE00` 亦是短 wrapper，并非已证实的全场模拟算法。

### 3.2 Poisson：RVA `0x4575B40..0x4575F9B`（0x45B bytes）

- 入参观察：读取 `double [rcx+8]` 至 `xmm6`（`0x4575BDA`）；`edx` 参与内部 seed 初值变换（`0x4575BAF..0x4575BD8`）。
- 分支阈值：`[0x4C9EF10]` 为 double `12.0`，在 `0x4575BDF..0x4575BEB` 比较。小于 12 进入乘积法；大于等于 12 进入大参数拒绝采样分支。
- 小 λ 分支：`0x4575BF9` 调 exp thunk `0x4C354B0`，输入为 `-λ`；随后 product 起始为 1，循环取得 uniform 值并累乘（`0x4575C30..0x4575CD6`），与 `exp(-λ)` 比较，满足终止条件返回迭代计数。对应数学骨架：令 `p=1,k=0`，重复 `p←p·U; k←k+1`，直至 `p≤exp(-λ)`，返回 `k-1`。这是对汇编控制流的解释；uniform 的实际 dispatch target 依赖初始化函数指针，当前未固化。
- 大 λ 分支：`0x4575CE5..0x4575F41` 以 `sqrt(2λ)`、`log(λ)`、`log(1+λ)`/相关函数指针和 trig thunk 构造候选并做拒绝判断；它确属拒绝采样型的非平凡分支，但未将全部 C++ RNG/distribution dispatch 和比较浮点边界翻译成已验证等价代码。其核心常量包括 `0xBC8F`、`0x80000001`、`0x80402010080403`，PI `0x05096628 = 3.141592653589793`，double `0x05096620 = 1e-8`，`0x4DFF020 = 0.9`，以及 λ 分支界 12。
- 审计解释：标准 Poisson PMF `exp(-λ)λ^k/k!` 可确认其理论分布；只看 PMF 或小 λ 乘积路径不足以证明大 λ native 输出逐 seed 相同。

### 3.3 Normal：RVA `0x45760C0..0x45761D3`、helper `0x4566110..0x45662EA`

- `0x4576149..0x457615D` 读取 `[rcx+8]` 均值与 `[rcx+0xC]` 方差；对方差执行 `sqrtss`。传给 helper 的输入由 mean、sqrt(variance) 组成。
- 该 sampler 将 seed `edx` 扩为 624 个 32-bit 状态字。`0x6C078965`（1812433253）是扩展乘子，循环把前一状态 word xor 其右移 30 位后乘该常数并加 word index。状态计数初始化为 `0x270`（624）。
- helper `0x4566110` 有 cached sample flag `[rcx+8]` 和缓存 float `[rcx+0xC]`，可复用第二个正态变换值。PRNG 调用点 `0x4566190/0x456619D` 落入 `0x37CEAA0`。
- `0x37CEAA0..0x37CEDDD` 实现 MT19937 生成/temper：N=624（index 比较 `0x270`）、M=397（观察到的向前偏移关系）、matrix `0x9908B0DF`、高/低 mask `0x80000000/0x7FFFFFFF`；temper shifts 11/7/15/18，masks `0x9D2C5680/0xEFC60000`。这些立即数由指令 `0x37CEAAB..0x37CEDC7` 直接可见。
- helper 将随机 word 右移 8 位，乘 `2^-24`（float `0x33800000`），再缩放为约 `[-1,1)`，通过 polar rejection 约束半径平方（观察阈值 `0.0001` 与 1）；触发 log/sqrt 函数并缓存另一个 normal 值。算法整体是 polar-normal 采样路径，但其中随机状态/浮点 dispatch 及一项 `1.38629` 分支修正尚未完全等价建模。
- 最终 wrapper 在 `0x4576185..0x45761A9` 从采样值加 `-0.5/+0.5` 抖动、float-to-int truncate，再取绝对值。`0x4C5D8A0` 的两个 f32 常数为 -0.5、+0.5。选择该抖动值的函数指针 target 尚未确证。

### 3.4 Binned 与 Zero

- Binned sampler `0x4575FA0..0x45760B8`：seed mix 常数 `0x5851F42D4C957F2D` 与 `0xA4E7735A4C957F2D`（`0x4575FBA..0x4575FD7`）；读向量元素、按 `10000.0f`（`0x4E21688`）缩放并比较阈值；索引/阈值循环位于 `0x457600E..0x4576064`。最终返回桶索引相关值（`0x4576066..0x457609D`）。由数据表可确认 `-7` sentinel 存在；native 实际如何处理每个 sentinel 组合仍需把静态函数指针/数据布局与构造调用链闭合。
- Zero sampler `0x4575B30..0x4575B33`：`xor eax,eax; ret`，直接返回 0。

## 4. 已做 call/xref 深挖及未闭合 caller

- `xref-call 0x4575B40` 显示静态直接调用站点集中在 `0x4575CFA`（同函数内部 helper/库调用）以及历史调用点；distribution 实际可能由虚调用触达，普通 direct-call 扫描不会找到全部虚调用来源。
- `xref-data 0x52A4078` 找到构造/初始化区域 `0x124F70` 对 vtable 的引用；只定位到对象注册/建表路径，不足以证明 match fixture 管线如何发起采样。
- `0x4C354xx` 数学 thunk 通过 `.rdata` 函数指针表二次间接跳转。静态 PE 中所见 initializer/relocation 值并不能安全等同运行时目标；未在本工作中对 PID 做代码执行或修改来追踪调用。
- 跳转表/枚举：QME 主模拟 jump table 未被识别，因此没有声称枚举 case 已全部穷举。现有 sampler 内部条件分支已按上述范围记录，不是完整赛事分支全集。

## 5. 与 Full 3D ME 的精确差异表（证据能力）

| 比较维度 | QME 证据 | Full 3D 对照证据 | 可报告结果 |
|---|---|---|---|
| 状态粒度 | 分布记录按 CA/属性窗/位置/统计类型选择 | 可玩比赛有逐事件与场上过程路径 | 结构抽象层次不同；无可比系数 |
| Goal/shot/xG 链 | 当前参数表 22 stat types 不构成完整比分公式 | 上游其他轨道有 full-ME/xG 资产，但未做同场配对 | 精确差值 N/A |
| 球员属性权重 | 属性相关表记录部分统计驱动属性 | 无同输入下权重反演比较 | 权重差 N/A |
| 主客场/战术/condition/morale/staff | 当前未恢复影响映射 | 无配对实验 | 不能断言简化比例 |
| RNG | sampler 有 seed 相关代码；若干动态 dispatch 未解析 | 未控制同 seed 对局 | 分布输出误差 N/A |
| rating / injury / card / substitution | 现有 QME 统计表并不足以闭合对应链路 | 无同阵容赛事结果 | 精确公式/差值 N/A |

N/A 是证据缺失，不是两引擎数值差为零。

## 6. 运行/验证和迭代记录

- `reimpl_qme_simulator.py` 独立读取既有 decoded catalog，支持四类分布行和 CA/属性窗检索；poisson/normal/binned 采样由 Python RNG，不是 native exact clone。已运行示例：三项统计、每项 1,000 draws；这是参数表 smoke test，并非游戏里的 1,000 场。
- 至少两轮纠偏记录：第一轮 binned 实测遇到多个 `-7` 占位；根据真实行 `[-7,-7,-7,-7,-7,0.00065,...]` 修正为过滤负 sentinel 并返回原桶索引；第二轮补了 `.pdata` 边界检查与位置/CA/属性行选择 smoke test。由于不能与原生赛事输出配对，MAE/RMSE/R²/胜率准确率不适用，不伪造精度。
- `verify_qme_formulas_live.py` 使用只读 `t25_live_broker.py` 快照核 PID 29412、模块基址/大小、日期、活跃对象数，并检查五个 `.pdata` function ranges、sampler smoke tests、JSB 文件 SHA256。
- 最近一次验证：见 `verify_result.json`，18/18 PASS；PID 日期 `2027-d305`、player count 32,881、非零活跃池 216。没有调试器、断点、写内存、挂起线程或全进程 dump。

## 7. 状态

已完成 **分布采样层** 的实质深挖与窗口化 sampler；尚未达到用户提出的完整比赛管线反汇编、1:1 对局模拟和 Full 3D 配对验证标准。要完成该标准，仍需找到并逐层确认 QME 实际调用入口、输入/输出结构与运行时 RNG dispatch，再以真实 native 输出建立可重复的合法 oracle；当前只读 PID 快照本身不提供这些比赛样本。