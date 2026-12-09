# T31 深挖补充报告：IP/OOP、OOP 数据表与比赛事件桥接

## 0. 结论与证据等级

这轮比首轮补做了定点反汇编、当前 PID 29412 只读采样、表结构遍历和一个可运行的证据边界模块。**完成了部分静态/实机验证，但并未还原题设要求的完整战术数学、状态机或 3D/IL2CPP 桥接**。缺少原生公式和运行时对照时，重实现中的这些接口会明确报 `UnresolvedNativeFormula`，不会用经验公式伪装“1:1”。验证器的 QA 检查现为 `all_pass=true`；JSON 另有 `domain_complete=false`，不得将 QA 全通过误读为逆向工作完整。

来源模块：Steam build 26797085 `game_plugin.dll`，imagebase `0x180000000`，SizeOfImage `0x1849A000`。静态文件 mmap 只读；实机内存仅经 `t25_live_broker.py --pid 29412`（只读、单通道）。没有调试器、断点、线程挂起、写内存或全进程 dump。

## 1. 当前实机核验及历史角色数差异

PID 29412 本轮读数：

| 项 | 实读 | 解读 |
|---|---:|---|
| game_plugin 模块基址 | `0x7ff9bede0000` | broker 返回，与本进程 ASLR 一致 |
| `TACTICS_MANAGER` 全局 RVA `0x586F940` | 指针 `0x8248a29540` | 非空；对象地址在堆区 |
| IP 周边字节 | `manager+0x118`, 0x20 B 可读 | 只证可读，字段语义尚未逐项确认 |
| OOP 周边字节 | `manager+0x438`, 0x20 B 可读 | 同上 |
| registry begin/end (`0x587ED58/0x587ED60`) | `0x82273f1fa0` / `0x82273f2788` | byte span = `0x7e8` |
| 当前 registry 项数 | `0x7e8 / 0x58 = 23` | `0xF3850F` 的真实 entry stride 是 0x58；首条 0x58B 可读 |

T28 PID 2436 历史报告记载 span 47,432 B，按同一 `0x58` stride 为 539 项。本轮 PID 29412 的表为 23 项。不能把旧进程里的 539 直接声称为当前 PID 的 539 项，也不能据当前空/精简态推断存档运行时必定永远只有 23 项。首轮把当前 span 除以 8 算 253，是误解；本报告与验证脚本已改为按汇编步长 `0x58`。

注意：边界间是连续 `0x58` 字节记录，不是 `end-begin` 个 8B 指针。`begin` 起始 88B 本身呈 11 个 qword 指针值，不能按旧 catalog 所列的简单 `u32 role_id + offsets` 布局直接解读。字段语义和“539 role”与本次内存记录映射关系仍未独立闭合。

## 2. 原生注册表查询的反汇编证据（静态）

### 2.1 函数链

- `0xF38330..0xF3846B`（size `0x13B`）是可确认的 caller，xref-call 给出三个调用点：`0xF3836C`、`0xF38385`、`0xF3839E`。
- 每次先通过传入对象虚表调用 `[vtable+8]`、`[vtable+0x10]`、`[vtable+0x18]`，结果交 `0xF38470` 查询；之后遍历 `this+0x10` 容器及子对象，读子对象 `+0x18`、遍历 pair 元素、比较三路查询结果指针；匹配时写 pair 的第二 qword，`lock inc [ptr+8]`，递减子对象 `+0x18` 计数并写 `matched_object+0x54 = r9b`。函数具有 refcount 及容器语义，具体业务含义未证实。
- `0xF38470..0xF38A11`（size `0x5A1`）负责查询/缺失时扩容插入。这里不等同于阵型切换或适应度算法。

### 2.2 `0xF38470` 中可逐指令验证的逻辑

1. `mov rbx,[rdx]` 后与 `[0x587E498]` 比较（`0xF38496–0xF384A0`）；相同则将该值写到输出并走返回路径。
2. `lea esi,[r8-1]` / `cmp esi,9` / `ja`（`0xF384A6–0xF384AD`）：整型 selector 只接受 `r8` 为 1..10；越界转向 `0xF3852E` 的 error/string/hash 分支。此处没有能证明业务语义的完整 enum 名称映射，故只记录数值边界，不命名十个 case。
3. begin/end 分别从 `[0x587ED58]` / `[0x587ED60]` 取出（`0xF384C3–0xF384CA`）；`end-begin` 为非正数时走空表路径。
4. `shr rcx,3` 后乘 `0x2e8ba2e8ba2e8ba3`，随后二分搜索。比较点 `cmp qword ptr [rbx+r9],rcx` 位于 `0xF38513`，`r9 = mid*0x58`（`0xF3850F`），用 0x58B entry stride。由此 count = `(end-begin)/0x58`。注意乘法是无符号 magic-number division，编译器还原等价表达，不是“指针项数除 8”。
5. 找到 key 后直接返回或生成结果；未命中路径在 `0xF385A0` 以后收集九个 accessor 的结果（多次 `call 0x1358D0`，读取返回对象 `+0x10`），并将它们和若干其他值写入 0x58 记录的 qword 槽（`0xF38703..0xF38726` / `0xF387C3..0xF3880A`）。容量不足时按 `0x58*capacity` 分配、复制/挪动、释放旧缓冲区，更新 begin/end/capacity globals（`0xF38789..0xF3892D`）。这是缓存条目构造和 vector growth 的证据，不足以命名这 11 个 qword 为球员属性权重。
6. `0xF38330` 调用的 `0x1358D0`（size `0xDE`）先读/初始化 `[0x586BA60]` 单例，分配 `0x40` 字节、清零 4 个 16B 槽并安装两处静态指针；可确认是惰性静态对象初始化辅助函数，但未能由此证明战术公式。
7. error/hash 相关 `0x9EC8F0` 仅为小型栈参数 wrapper，调用 `0x9EC950`；字符串属性辅助调用 `0x9E9AF0` 执行 refcount、长度检查及动态字符串合并。它们属于错误/字符串管理，不是已定位的阵型几何计算叶函数。

**没有在此链中找到**球权布尔条件、坐标 lerp/SIMD 插值、阵型槽位映射、OOP attributes 与 proximity 联合评分的核心数学叶函数。因此不把调用深度或函数名混淆成目标公式证据。

## 3. 战术加载路径边界

静态 `0x34ED80..0x34FBA9`（含先前 anchor `0x34FA25`）可见：多个 `four-character key` / hashed identifier 的有序 vector 查找，例如立即数 `0x416c6820`、`0x57715550`、`0x36363363`、`0x544f6f74` 等，并有元素搬移、默认键插入和字符串解析调用（`0x1FB9A0`）。这些字节是配置键/容器路径的证据，不是阵型坐标插值公式。`0x34F770` 位于同一大函数范围内，不能仅凭旧标签断言其独立 C++ 边界或全部语义；工具返回的实际 `.pdata` 边界需优先。

旧 T28 报告把 IP/OOP 配置块 offset 标为 `+0x118` / `+0x438`。本轮仅在 PID 29412 对两处作只读取样且可读，未通过字段级解码确认字段指针、相位枚举或转换 trigger。两段邻域字节不能反推出坐标插值或相位切换。

## 4. OOP 参数表：可证内容与不可证公式

本地 decoded JSON 的 `_meta` 记录：

| 文件 | 长度 / SHA256 | 记录数 / 节点数 | 结构观测 |
|---|---|---|---|
| `oop_attributes_scoring.jsb` | 2,115 B / `101dce02aef5908e697cf32976f9044a6b447b295322631ba54782a8a885fee9` | 238 / 323 | `SCORING -> SCORES -> ATTRIBUTES` 树中可见 39 个 `RolePosition` 字段节点；其 mask 含不同大幂次和值，不能未经 schema 确认当作 position enum |
| `oop_pitch_proximity_scores.jsb` | 93,500 B / `721a3ac8f45d03c999bfe40b0434be1cfb95974d003d7c58d40d4d5a445f5697` | 11,688 / 23,377 | literal `COUPLES` 行 2,832 条，含 `Min`,`Max`,`Position`,`Side`；上层记录带 `Role`（全树最多 118 个 `COUPLES` groups） |

`Min/Max/Position/Side/Role` 的确切单位、路径维度和运算语义未由消费函数反汇编确认。只知道数据记录存在，不足以推出 `sum(attribute_score, proximity_score)`、归一化、阈值、插值、角色适应度的权重或 rounding。因此：

```
OOP_score(player, tactical_slot) = NOT ESTABLISHED
position_adjustment = NOT ESTABLISHED
switch_condition = NOT ESTABLISHED
```

`generated_tactical_effectiveness_constants.jsb` 中 `Role Suitability.GOOD=95` 是等级阈值；不能把 95 当评分权重或 OOP proximity 常数。

## 5. 可执行重实现及回测边界

`reimpl_ip_oop_tactics.py` 提供：

- 严格验证 `(end-begin) % 0x58 == 0` 与 registry count；
- 对已解码 0x58 定长行实现按前置 u64 key 的 lower-bound（二分）操作；
- 读取 OOP JSON 的 `RolePosition` 字段、递归提取 proximity literal rows，并保留源表的整数原值；
- 明确拒绝构造未经证明的 fitness 与 IP/OOP transition 公式。

已运行 self-test：39 个 `RolePosition` 节点、2,832 条 proximity literal 行、0x58 stride 和 lower-bound 样例均通过。该测试是解析/容器回归，不是 native score 对比。没有用于捏造 MAE/RMSE/R² 的 OOP 运行时 ground truth，也没有对 539 角色在 PID 29412 做“全量验证”：当前该注册表只报告 23 行跨度；旧 PID 2436 的 539 是另一采样。

## 6. 比赛事件/Unity 事件状态机盘点

从 RTTI 查询 `EVENT_T@` 可见的 simatch payload 类型：

- `MATCH_STARTED_DATA`
- `BALL_KICK_SAMPLE_DATA`
- `PLAYER_PHYSIQUE_DATA`
- `PLAYER_TICK_DATA`
- `SET_PIECE_ATTEMPT_DATA`
- `SET_PIECE_OUTCOME_DATA`

同时还有通用 `EVENT_T<C/H/I>` 等类型。T27 报告定位 `MATCH::play @ 0x35E646`、赛场 `MATCH_PLAYER` / decision provider，以及 T28 报告记载 `momentum_weightings_data.jsb` 的 CBE_* 记录。这只说明存在事件/采样 payload 和相关消费路径。

以下尚未提取完整枚举表/映射：传球、射门、扑救、犯规、越位、角球、换人、天气变化各 event ID、触发函数、负载完整字段、球员状态机转移 case、3D playback producer-consumer RVA、GameAssembly metadata type/method/RVA。不能把数据表的 CBE event labels 冒充完整比赛事件枚举，也不能把 native simatch RTTI 直接认作 Unity 消费端。

## 7. 验证及产物状态

`verify_ip_oop_bridge_live.py` 已实际读取 PID 29412、检查插件 PE、TACTICS_MANAGER 指针及两个 offset 邻域、registry span/stride/全当前 23 条（2,024B），并执行 table/helper self-test。最新 `verify_result.json` 为 12/12 QA 检查通过且 `all_pass=true`。原失败项的原因是验证器错误地要求“研究问题全部闭合”作为单项检查通过条件；已改成验证 unresolved 状态是否在报告与 catalog 中如实披露。报告本身仍明确说明 event enum/consumer 链未闭合，JSON 另标 `domain_complete=false`，不宣称逻辑研究完成。

尚未完成的硬要求：完整调用深度 >=3–5 的数学/状态机叶函数；完整枚举表及 Unity/IL2CPP bridge；全 539 项当前 PID 验证；Python 1:1 原生评分/切换实现；以引擎 ground truth 计算 MAE/RMSE/R² 并迭代纠偏。要完成这些，需要继续定位并反汇编实际 OOP scoring/proximity provider 的所有 callers/callees、取得当前运行时完整注册表与匹配实例，并在 GameAssembly.dll/global-metadata.dat 中闭合 managed consumer 链。
