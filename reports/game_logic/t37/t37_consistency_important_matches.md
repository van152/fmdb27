# T37-08：Consistency / Important Matches / Pressure 对比赛有效属性缩放链

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 结论（fail-closed）

本轨道补做了定点原生反汇编、调用交叉引用及调用者检查。确认 `game_plugin.dll` RVA `0x2550CE0` 的调用者为 `0x2520E40` 和 `0x2561CB0`；其中可见调用点 `0x2561E8E` 位于一个遍历对象并把对象放入输出数组的流程中，函数还调用相邻评分函数 `0x2552500`。现有静态证据无法把这个对象筛选/评分路径证明为比赛初始化，也没有找到“球员对象 → match context → 有效属性”的调用链。因此 Consistency、Important Matches 与 Pressure 的比赛缩放、每场随机分布均**未闭环**。

没有实机比赛输出/比赛状态样本，不能满足 5,000 样本或全部可用样本回测；不报告 MAE、最大误差或命中率（均为 null）。`verify_result.json` 保持 `all_pass=false`。本轨道只验证一个被反汇编直接支持的 Consistency 局部整数分支，对 raw 0–100 和两种分支组合共 202 个输入穷举；它不是比赛公式、Monte Carlo 或实机回测。

## 证据与调用链

目标文件据项目既有记录为 `game_plugin.dll`，build 26797085。使用项目 `scripts/t25_re_toolkit.py` 的 PE `.pdata`、定点反汇编及 call-xref（工具对 DLL mmap 读取）。

| RVA | 证据 | 可支持结论 / 限制 |
|---|---|---|
| `0x2550CE0..0x25512C4` | `.pdata` 长度 `0x5E4`；指令 `0x2550E0F movzx eax, byte ptr [rbx+0x18B]` | 直接读取一个 `+0x18B` 字节；其对象身份和业务语义未由此函数本身证明。 |
| `0x2550E27..0x2550E50` | `cmp al,0x61`；符号分支路径对低值计算 `((raw+2)*0x67)>>9`，最小值钳为 1；小于 16 时 `esi += 0x32`；raw>97 或另一对象标志路径 raw==20 时 `esi += 0x4B` | 可还原局部 `esi` 增量（见下）；不是属性倍率证据。 |
| `0x2550E58` | 调用 `0x016B23C0`；返回值乘 3 后从 `esi` 扣除，之后 `+0x258` | 局部评分继续依赖未知派生量；意义/消费者未闭合。 |
| `0x2520E40`、`0x2561CB0` | `xref-call 0x2550CE0` 返回的两个 caller | 至少一层直接调用者已确认；并非已确认的比赛初始化调用者。 |
| `0x2561E8E` | `0x2561CB0` 调用目标；其上游读取对象/数据并在后续插入对象到动态数组 | 选择/筛选式调用流的静态形态；只能说上下文不像已证实的比赛初始化，不能据此断言完整业务归属。 |
| `0x344E820..0x344F9E3` | 另一函数读取 `+0x18B` 与 `+0x18E`，按离散档位调用 `0x01AB06B0`；并有类型/索引路径 | 识别到属性分档候选，无法证明是比赛缩放消费者。 |
| `0x2561CB0` | 访问两个字段编号 `0x4F`、`0x56`，并调用 `0x2552500` 与 `0x2550CE0` | 函数结构与本轨目标相邻，但编号含义和目标对象仍未知。 |

调用深度方面，已建立 `0x2561CB0 → 0x2550CE0 → 0x016B23C0` 的静态边；这是目标的下游两级，不是比赛初始化方向的 3–5 层闭环。`0x016B23C0` 的实参语义、返回值来源和更上层入口尚未可靠识别。禁止把形式上的调用层数误报为目标比赛链。

### 局部整数表达式（严格限于汇编分支）

令 `raw` 为 `movzx` 读出的字节（本次还原仅限先前报告的 0–100 属性范围），令 `neg` 表示前置 `cmp byte ptr [rbx+0x278],0` 后 `js` 条件成立。该 `+0x278` 标志与球员/比赛语义未确认。分支的局部 `esi` 增量为：

- `neg == false`：raw 为 20 时 `+75`，否则 `+0`。
- `neg == true` 且 raw > 97：`+75`。
- `neg == true` 且 raw ≤ 97：`q = max(1, floor((raw+2)*103/512))`；若 `q < 16` 则 `+50`，否则 `+0`。

这是从 `0x2550E27..0x2550E50` 的整数指令转写，并仅针对 raw 0–100；区间外不做泛化。局部增量不是“Consistency 影响有效属性”的 1:1 模型，且不表示随机抽样、属性集合或赛场状态。`reimpl_consistency_branch.py` 明确限定该范围。

## 与既有研究的关系

- `tracks/t36_deep_consistency_important_matches_pressure/out/REPORT.md` 已报告 `+0x18B`、`+0x18E`、`+0x2FB` 字段候选及相同函数；本轨不把字段偏移直接当比赛逻辑证据。
- `tracks/t27_player_traits_personality_consistency/out/REPORT.md` 记载 Consistency `+0x18B`、Important Matches `+0x18E`，Pressure 为 personality block `+0x2FB`。这些布局是先前轨道的报告，不是本轨独立实机重验。
- 上述材料均没有闭合大赛情境门控或比赛属性倍率；本轨没有声称补齐。

## 未闭合缺口

1. 比赛初始化入口及至少 3–5 层、经证据支持的调用链；目标函数是否被该链调用。
2. Important Matches/Pressure 在实际 match player 或 attribute vector 消费点的字段读取，以及被缩放的属性集合。
3. PRNG/RNG 调用、随机数到状态的映射、截断/舍入及 Consistency 对状态分布的影响。
4. 决赛、德比/宿敌、淘汰赛、保级等情境谓词、Pressure 与 Important Matches 的合成规则及优先级。
5. 可重复的只读实机比赛结果/球员属性观测；不少于 5,000 样本（或全部可用样本）回测及误差指标。

没有为弥补缺口而执行调试器、断点、内存写入或全进程 dump；没有覆盖存档。

## 验证

运行 `python verify_consistency_branch.py`。验证仅穷举 raw 0–100 的两种分支 202 组，并拒绝 4 个无效输入。结果写入 `verify_result.json`，其中 `all_pass=false` 是整个目标未闭环的正确状态，局部检查通过不等价于轨道通过。
