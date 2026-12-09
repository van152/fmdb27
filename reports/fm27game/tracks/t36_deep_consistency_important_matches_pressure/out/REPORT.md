# T36-09：Consistency / Important Matches / Pressure — 证据审计与阻塞报告

## 结论

已亲自对指定 `game_plugin.dll` 做 mmap 偏移机器码候选扫描，并用 `t25_re_toolkit.py pdata` / `disasm` 对候选函数定点反汇编。找到许多对相同对象字段的访问，但多数命中是序列化/复制、栈槽偏移或其它对象结构；仅凭位移值不能把字段认作球员属性，也不能认定函数属于比赛初始化。

反汇编确认至少一个函数会直接读取 `player-like + 0x18B` 并据其值改变局部评分量（`0x2550CE0`，详情见下）。但在本次证据内尚不能证明该函数处于比赛初始化调用链；对 `Important Matches` 的候选函数也未找到可确认的比赛情境门控/有效属性缩放链。因此**仍不能声称完成比赛表现公式、1:1 引擎或 10,000 场分布验证**。决赛/德比/淘汰赛/保级/客场判定与 Pressure 公式仍未解析。

`reimpl_match_form_scaling.py` 保持 fail-closed，不会把未证实的候选函数强行当比赛逻辑。`verify_result.json` 的 `all_pass` 为 false；10,000 样本是 API 契约测试，不是模拟比赛分布验证。

## 已确认事实（来自项目内已有 T27 报告）

| 项目 | 已有证据 | 来源 |
|---|---|---|
| Consistency | `player + 0x18B`，原始范围 0–100 | `tracks/t27_player_traits_personality_consistency/out/REPORT.md` §1、§5 |
| Important Matches | `player + 0x18E`，原始范围 0–100 | 同上 |
| Personality block | `player + 0x2F8`，8 个 u8，顺序为 adaptability、ambition、loyalty、pressure、professionalism、sportsmanship、temperament、controversy | 同上 §1.1；Pressure 因而位于 `player + 0x2FB` |
| 属性名/ID 解析器 | `0x35E12C0`，报告记录 Consistency ID `0x3B`、Important Matches ID `0x3E` | 同上 §2.1 |
| 公式状态 | 具体调制系数尚未定位 | 同上 §5.3，原文明确标注“待进一步挖掘” |

上述偏移和值域来自已有报告，**不是本轨道新做的二进制/实机独立复核**。

## 本次原始二进制扫描与定点反汇编

扫描器 `scan_player_offsets.py` 对 DLL 的 `.xtext` 可执行节（RVA `0x1000`，raw size `79,908,864`）作 mmap 搜索，搜索 disp32 `0x18B`、`0x18E`、`0x2F8..0x2FF`，再用 Capstone 反汇编候选窗口。结果写入 `offset_access_hits.json`。候选计数依次为 `62, 125, 1896, 71, 55, 54, 148, 55, 25, 24`；这是位移候选数，不等于真实球员读取数，候选中混有重叠解码及非球员对象访问，必须结合函数语义判断。

用 toolkit 获取 pdata 并定点反汇编了包含 Consistency/Important Matches 同现候选的函数：`0x21AB900`、`0x21AC460`、`0x2D827A0`、`0x2D830D0`、`0x2E9FDF0`、`0x344E820`、`0x22B9AE0`，以及若干 Consistency/Pressure 候选。对应文本转储保存在 `disasm_*.txt`。

### 可确认的 Consistency 读取点（但比赛语义未证实）

`0x2550CE0..0x25512C4`（pdata）在 `0x2550E0F` 执行 `movzx eax, byte ptr [rbx+0x18B]`。反汇编上下文：

- 该函数先读 `6.5`，并通过 `0x030BA490` 取编号 `0x4F`、`0x56` 的两个数值，与 `5.0`、传入参数 `+0.2/+0.1` 比较，形成初始 `eax`（0、250 或 500）。
- 在 `0x2550E0F..0x2550E52`：若对象标志 `[rbx+0x278]` 为负，原始 Consistency `> 0x61` 时将 `esi += 0x4B`；否则通过整数运算 `((raw+2)*0x67)` 的高位/舍入步骤得到离散值，设置 `eax=max(1, scaled)`，若 `<16` 则 `esi += 0x32`。非负分支中 `raw==20` 直接 `esi += 0x4B`。
- 随后调用 `0x016B23C0`，其返回值经 `*3` 从 `esi` 扣除，再 `+0x258`。此函数为原始二进制中的真实 Consistency 派生分支；但函数参数对象身份、`0x4F/0x56` 字段语义、调用方及该值是否被比赛初始化使用，都尚未闭环，故不能把 `+0x32/+0x4B` 解释为场上属性倍率或表现公式。

`0x0344E820..0x0344F9E3` 同时读取 `[rcx+0x18B]`、`[rdi+0x18E]`，并在有符号标志路径中将 raw 转为约 1–20 标度后分档（Consistency 阈值 `0x12/0x0F/0x0C`；Important Matches 分支先要求另一条件 `al>=0x16`，再用类似阈值）。控制流调用 `0x01AB06B0` 且有类型/索引分支；当前证据更像对象评级/分类规则，未证明这些分档是比赛场景生效属性缩放。

`0x21AB900` / `0x21AC460` 的 `lea [rdi+0x18B/0x18E]` 后接虚函数 `+0x28`，呈字段遍历/序列化式接口，不是直接属性乘数证据。`0x038121F0` 有 `+0x2FB` 读取，但处理对象以 `+0x2E0` 为基址且函数内按数组步长处理，不能据此称该字节是 Personality.Pressure。以上是关键误报过滤：命中 offset 不自动等于目标属性。

## 必要但缺失的逆向证据

1. 比赛初始化调用链入口及至少 3 层 callee 的地址/RVA、反汇编和调用关系。
2. 从球员对象到 Consistency、Important Matches、Pressure 的实际读取点；字段布局并不能证明比赛逻辑使用这些字段。
3. 每场随机系数的 RNG 调用、映射/截断规则、不同 Consistency 值对应的分布，以及精确生效属性集合。
4. 决赛、德比、宿敌、欧战淘汰赛、保级战、客场等情境的原生判定、组合优先级和有效属性公式。
5. 常数表、浮点常数、阈值、控制流分支与所有相关 RVA；游戏原生观测/二进制表对照样本。

## 验证范围

运行 `python verify_match_form_scaling.py` 将生成 `verify_result.json`。测试 10,000 组有效范围输入，确保 API 不会对未证实公式返回臆造值，并检查越界值拒绝。由于引擎没有游戏公式，不能将此称为蒙特卡洛分布验证；`all_pass=false` 是预期且诚实的状态。

## 安全与边界

未使用调试器、断点、写内存或全进程 dump；未执行实机验证。没有将“长任务”要求作为降低证据门槛、编造原生逻辑的理由。
