# T35-01：FM27 3D 比赛 AI 状态机——已分析证据与边界

## 结论

本交付落盘了本会话已经得到的定点分析结论。**完整逐帧 AI FSM 尚未恢复**。当前资料不足以建立持球人 Pass/Shoot/Dribble/Hold/Clear/Back-pass 效用树、无球跑位权重、防守压迫/盯人交接阈值或反抢/回撤窗口。故 Python 实现只包含可由指令直接支持的几何 helper，并对未恢复动作 fail-closed；不会把估测伪装为 1:1 原生状态机。

按用户要求，此处停止进一步扫描。没有重新遍历二进制、进程内存或数据目录；本报告整理既有静态记录，并对已经复核过的函数归纳。项目既有报告引用过 PID 29412 的只读观测，但**本轮未重新连接/核验该 PID**。

## 1. 已闭合的机器码算术

### 1.1 `MATCH_PLAYER` 二维距离累加，RVA `0x1B6640`

已记录的指令块 `0x1B6691–0x1B66BE`：

```text
0x1B6691 movsd xmm0, [rcx+0x140]
0x1B6699 movsd xmm1, [rdx]
0x1B669D subps xmm0, xmm1
0x1B66A0 mulps xmm0, xmm0
0x1B66A3 movshdup xmm1, xmm0
0x1B66A7 addss xmm1, xmm0
0x1B66AE sqrtss xmm0, xmm1
0x1B66B9 addss xmm0, [rax+0x68]
0x1B66BE movss [rax+0x68], xmm0
```

公式（按 binary32 舍入）：`dx=f32(px-tx)`, `dy=f32(py-ty)`, `d=f32(sqrt(f32(f32(dx*dx)+f32(dy*dy))))`, `acc=f32(prev+d)`。该 scalar reduction 只使用两个 packed float 分量；这是一项位移统计，不是持球动作成功率、射门质量、压迫距离或体能扣减率。

### 1.2 Movement-director 空间 helper，RVA `0x492D060`

此前的定点反汇编及 caller 链记录：`MATCH_MOVEMENT_DIRECTOR` vtable slot 7 `0x4993230..0x4993337` 对输入 key 做 32-bit FNV-1a/hash-bucket 查找；缺失 key 或 node `+0x14` byte 等于 10 时拷贝 fallback 16B；否则调用 `0x492D060..0x492D837`。另外两个记录到的直接 caller 为 `0x48C7810` 与 `0x492CEB0`。

`0x492D131–0x492D194` 的可确认几何片段：

1. packed vector 相减并平方；SIMD lane 归约得到三维 displacement 的平方范数。
2. 在 `0x492D152` 与 RVA `0x4C5ED44` 的 f32 常数 `0.1` 比较。
3. 小于等于阈值（及 unordered 比较）走 fallback；大于阈值时 `sqrt` 后对 displacement 分量除以长度，形成单位方向向量。

**0.1 是对平方范数的比较**，其单位与坐标缩放未证实，不是可直接当作米或抢断/逼抢半径的值。该函数还有 `r9b` 索引的 10 路相对跳表、`0x168` 与 `0x244` 记录步长、0.5f 及多个分支；结构字段/枚举语义未闭合，不能将它归因为反越位启动或反抢 FSM。`reimpl_match_ai_fsm.py` 只移植上述几何片段。

## 2. 函数边界与 RTTI 证据校正

- `.pdata` 给出函数 `0x35D890..0x35FDB8`；旧 catalog 将 `0x35E646` 标成 `MATCH::play`，但它是该函数内部地址，不是独立入口。`0x35D780..0x35D885` 在 `0x35D7DE` 直接调用 `0x35D890`，可见四字符 key 分派；当前证据不足以称这段为逐帧 AI 主循环。
- `MATCH_WEIGHTS_PROVIDER` vtable 首槽 `0x4C2A2F0..0x4C2A31B` 是析构/释放包装；`MATCH_OOP_SCORING_PROVIDER` 首槽 `0x4C2DA40..0x4C2DA6B` 同样是析构/释放包装。不能据 RTTI 名称认定这些已实现权重计算。
- `MATCH_MOVEMENT_DIRECTOR` slot 0 `0x1BC240..0x1BC55B` 是容器/节点清理路径；slot 1 `0x4C2FD10` 将 `0x80` 写到输出 DWORD，语义未知。已抽查的几个短虚函数 stub 仅返回零、传入值或真值，不包含目标策略逻辑。
- `0x34B0E0..0x34D3F8` 与 `0x348B00..0x349815` 是配置/key 查找相关路径；后者的 xG scaling/link function 在既有研究中也仍 unresolved。不能根据 JSB 表或属性名补出原生公式。

更完整结构化记录见 `match_ai_fsm_catalog.json`。

## 3. 请求域的闭合状态

| 请求域 | 状态 | 缺失证据 |
|---|---|---|
| 持球传球/射门/盘带/护球/解围/回传 | 未闭合 | 候选生成、评分项/权重、阈值、平局规则、动作枚举及执行链 |
| 无球前插/三角/拉边/内切/反越位 | 未闭合 | 启动时机、属性系数、跑位状态、越位检测调用链 |
| 压迫/协防/盯人交接/造越位/紧凑度 | 未闭合 | 触发距离、交接状态、队形误差反馈公式 |
| 丢球反抢/回撤 | 未闭合 | 丢球状态时间窗、持续时间、清除条件和分支 |

所以没有可诚实报告的 utility 系数表、FSM enum 跳表全量映射或 native 决策预测误差。`native_game_backtest_samples=0`；10,000 组向量是软件层自检，不是游戏输出样本。

## 4. Python 与验证

- `reimpl_match_ai_fsm.py`：实现 2D f32 距离累加及 3D f32 几何 helper；`decide()` 对所有未恢复的动作域抛 `UnresolvedDecision`。
- `match_ai_fsm_catalog.json`：收录 RVA、静态证据、置信度和 unresolved 列表。
- `verify_match_ai_fsm_live.py`：默认做原始 DLL 指令字节/`.pdata` 入口、常数、helper 软件测试；可选 `--pid PID` 时通过项目只读 broker 核对少量代码字节。未传 PID 时报告 `live_read=skipped`，不会冒称实机验证。
- 执行该脚本生成 `verify_result.json`，字段包含 `all_pass`、`checks`、`summary`。`all_pass: true` 仅表示有限静态锚点和 helper 自检成功，不代表完整 AI FSM 已恢复；`summary.native_fsm_recovered` 明确为 false。

复现：

```bash
python tracks/t35_deep_match_ai_full_fsm/out/verify_match_ai_fsm_live.py
```

## 5. 安全与剩余边界

本交付不执行调试器、断点、挂起、写内存或全进程 dump。全量决策逆向需要找到真正运行态候选函数、跨 3–5 层追踪调用链、恢复跳表/常数/对象字段语义，并采集能和 native action 输出对齐的比赛帧样本；用户本轮要求停止扫描，故此处不再执行这些后续动作。
