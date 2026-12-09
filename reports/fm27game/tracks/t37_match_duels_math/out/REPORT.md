# T37-03 比赛对抗数学闭环审计

## 状态摘要（fail-closed）

**duel/tackle/aerial/pass 的属性→真实成功率/球速公式：未闭环。** 本轮复核了 T32 已知锚点并重新定点反汇编候选函数，没有找到能把球员属性、动作上下文、随机数/输出结果连续闭合的 native 判定式；因此不提供伪造概率系数、分布或命中率。`all_pass=false`。实机 broker 对指定旧 PID 29412 的只读请求失败（该进程当前未提供 `game_plugin.dll`），所以没有实机比赛样本，不能做用户规定的 >=5000 样本或“全部可用样本”回测；指标记为 unavailable，而不是零误差。

本次有一段额外可复核的空间几何函数 `0x492D060..0x492D837`，调用链至少三条：`0x48C7810 -> 0x492D060`、`0x492CEB0 -> 0x492D060`、`0x4993230 -> 0x492D060`。它经 `r9b` 0..9 跳转表分派，并可算向量差、长度和归一化；但当前证据不证明这是 tackle/duel 判定，更不含属性对比或胜负输出，故仅作为几何叶子实现，不能当作对抗公式。

## 范围、证据与可重复性

- 目标静态映像：`<game-root>/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll`，build 26797085；用项目 `scripts/t25_re_toolkit.py` 的 mmap 定点 `pdata/disasm/xref-call` 操作，没有全 DLL 逐字节 Python 扫描。
- 前序依据：`tracks/t32_pass_shoot_dribble_tackle_math/out/REPORT.md`、T32-04、T28 QME 表审计、T35-01 FSM 报告。前序已经确认的 `MATCH_PLAYER` 位置距离统计 RVA `0x1B6640` 不重复声称为传球/争顶公式。
- `pdata`: `0x492D060..0x492D837`（函数边界）；`0x348B00..0x349815`（xG/config keyed consumer）；历史 `0x35E646` 是 `0x35D890..0x35FDB8` 函数内部偏移，不是独立入口。
- `xref-call 0x492D060` 返回三个 callsite/父函数：`0x48C8959` / `0x48C7810`，`0x492CFF1` / `0x492CEB0`，`0x4993316` / `0x4993230`。从现有反汇编只能把它们认作 helper 调用关系，不能根据调用类名赋予业务语义。

## 可直接确认的汇编数学片段

### A. `0x492D060` 的公共空间计算前缀

定点反汇编 RVA `0x492D060..`：

1. `0x492D09B cmp r9b,9`，大于 9 转边界/默认路径；`0x492D0A9..0x492D0BB` 以 `r9b` 索引 RVA `0x520E248` 的 10 项相对跳表。
2. 分支 `0x492D0BD..0x492D104` 以 `bl` 为索引、记录步长 `0x168`，读四个 float（偏移 `+0x48,+0x4c,+0x50,+0x54`）并按 `0.5f` 做中点计算：`cx=(v48+v50)*0.5f`、`cy=(v4c+v54)*0.5f`。汇编按标量 SSE 操作顺序执行。
3. `0x492D131..0x492D152`：16 字节向量相减、平方；`movshdup/addss` 先合并 lane0+lane1 平方。`0x492D152 ucomiss` 比较此 XY 平方和与 `.rdata` RVA `0x4C5ED44` 的 `0x3DCCCCCD`（IEEE-754 f32 = 0.1）。
4. 若比较 `<=`（`jbe 0x492D799`，unordered 的控制需按 flags 理解）则走 fallback。大于门槛时 `0x492D15F..0x492D166` 把 Z lane 平方加到 XY 平方，`sqrtss` 后以 `divss` 分别除以长度形成归一化向量；`0x492D197..0x492D1B0` 将三个分量暂存。
5. `0x492D1D9` 另加载 f32 `0.01`（RVA `0x4C5ED0C`），随后有比较/掩码选择；`0x492D1F7..0x492D213` 计算位移/比例并夹到 `[1, sqrt(xy_sq)]` 一类的范围（精确业务含义未明）；`0x492D213` 使用 shuffle mask RVA `0x4F93820`（低字节 `00 01 02 03`）后乘归一化分量并加原向量。后续按 `r9b` 分支读取多个 `0x244` 步长记录，语义待定。

常量表中此处实际确认的浮点值为 `0.5f @ 0x4C609A4`、`0.1f @ 0x4C5ED44`、`0.01f @ 0x4C5ED0C`、`1.0f @ 0x4C58A74`。它们是这个几何函数的操作数，**不是 duel/tackle 参数表**。

### B. xG 数据消费路径不能充当传射判定公式

`0x348B00..0x349815` 的入口先读对象 `+0x44` 的 4 字节键，调用键/配置查找 helper（例如 `0x77EE20`、`0x225E30`、`0x14C6680`），再按键分支访问配置/数组及后继 helper。既有 T32/T35 审计确认该处的完整 feature 缩放、最终 link function 仍未证实。不能用 `.jsb` 里的系数猜 logistic，也不能把 xG 等同于传球/射门准确度或动作成功率。

## 公式闭环矩阵

| 目标 | 状态 | 缺少的闭环证据 |
|---|---|---|
| Pass 完成率/落点误差/球速 | 未闭环 | 动作输入与 native 输出、权重/误差分布常数、速度积分/碰撞链、真实比赛可配对样本 |
| Tackle / interception 成功率、犯规转换 | 未闭环 | 攻防双方属性读取、时机/距离判定、随机分支及胜负/犯规后处理调用链 |
| Aerial duel 起跳和胜负 | 未闭环 | Jumping/Heading/Strength 等字段消费位置、球落点与空中状态、成功/落点结果分支 |
| Dribble / general duel | 未闭环 | 进攻/防守属性竞争公式、阈值/随机数路径、动作结果数据 |
| 二维距离累加 | 已闭环（非目标概率式） | `0x1B6640` / `0x1B6691..0x1B66BE` 的 f32 运算已由 T32 反汇编与历史只读代码核验；它只累计两个坐标分量的距离 |
| 空间差向量/归一化几何叶子 | 指令层局部闭环，业务语义未闭环 | 本报告上述 `0x492D060` 片段；缺少输入结构含义、10-way 分支语义与目标动作的动态绑定 |

## 实机回测与指标

本轮执行 `python scripts/t25_live_broker.py --pid 29412 read-rva 0x1b6640 7`，broker 返回 `game_plugin.dll not found in PID 29412`。该结果仅说明当前可访问进程没有目标模块；**没有继续猜测 PID，没有附加调试器或改用写内存/全进程 dump**。因此实机状态样本数 `0`，native 对照数 `0`，MAE、最大绝对误差、命中率均 `null/unavailable`。不能满足“5000 样本或全部可用样本”要求，明确列为阻断，不声称通过。

`reimpl_t37_match_duels.py` 的可执行内容限于 `0x492D060` 几何前缀的 isolated f32 算术，并提供会显式抛出 `UnresolvedFormula` 的 pass/tackle/aerial/duel 占位入口；软件生成测试只校验实现确定性，不作为native回测。`verify_t37.py` 核查静态锚点、函数边界、常数浮点位型、调用点及实现自测；因对抗公式未闭环，`verify_result.json.all_pass=false`。

## 安全与交付路径

所有新增产物仅写入 `<fm27game>/tracks/t37_match_duels_math/out/`。本轮未调试、未断点、未写内存、未挂起进程、未全进程 dump，未触碰用户存档。详情与检查项见 `verify_result.json`、`DONE.md`。
