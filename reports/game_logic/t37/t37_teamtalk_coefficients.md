# T37-09 训话与新闻发布会系数矩阵 — 证据边界报告

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 结论
**未闭环，`all_pass=false`。** 已复用并避免重复 T27/T36 已完成的管理器 vtable、主入口、日期 gate、数值 kind 位图与对象表布局；本轮额外对 `0x1254810` 定点重新反汇编，扫描了调用引用，并分析 `0x213B430` 媒体辅助路径。现有证据不足以给出完整训话收益矩阵、性格阈值或 press tone 关系系数。所有未知值保持 `null`/fail-closed，不把 `.rdata` 原始打包块或加载常量冒充收益表。

## 本轮新增证据

### 1. 单球员反应 dispatch 链
`disasm_player_response_1254810.txt`：函数范围 `0x01254810..0x01254A29`（`0x219` bytes）。

- `0x1254817..0x1254834` 检查对象字节 `[rcx+0x28] == 0x2C`、`[rcx+0x2F] == 0`，并要求 `[rcx+0x30]` 非空。
- `0x125483A..0x12548A5` 沿 `[context+0x30]` 的集合/对象进行虚调用，分别通过 vtable slot `+0x1A8` 谓词与 `+0x698` 返回指针检查。
- 失败路径 `0x1254941..0x1254981` 遍历 interaction records：取 `[record+0x30]`，限制 `<=0x14`，以 `BT 0x1001F0, kind` 筛选；通过者再进同样的虚调用条件链。
- `0x12549F1..0x1254A01` 设置 flag 并直接调用 `0x11C7C40`；成功末端通过动态 vtable slot `+0x658` tail-call。重要的是：真正的处理目标依赖对象运行时 vtable；本轮无法将该虚调用闭合到具名静态函数/收益公式。

数值位图只选中 kind `{4,5,6,7,8,20}`。这些数值没有可靠语义标签，不映射成具体训话姿态/选项。

### 2. 调用引用
`xref_player_response_1254810.json` 显示该函数被大量通用交互调用点使用，不局限于更衣室训话；单看函数自身不能断言每次调用的情境语义。`xref_dispatch_11c7c40.json` 记录该 dispatcher 的广泛引用。完整调用引用已留档供后续按具体 call-site 类型筛选。

### 3. 新闻/媒体辅助路径
`disasm_media_aux_213b430.txt`：`0x213B430..0x213C619`。开头读取传入对象的属性/编号，并检查静态边界/容器长度；后续大量处理的是内部指针容器和对象生命周期/映射。该函数没有形成已证实的 tone-ID → 关系增量数值公式。`0x213B2D0` 当前表现为跳转/残余解码路径，不能据其宣称系数表。

### 4. 日期 gate / selector
复用 T36 的已核对解释：`0x2B58450` 日期 gate（含 Gregorian 天数、`0x5C29` 分支与 mod-10 residue）仅说明调度条件，不等价于选项可用性或影响结果。Python 中仅将该 gate 作为单独 helper；返回值不应作效果预测。

## 矩阵状态
| 请求轴 | 状态 | 缺失的闭环证据 |
|---|---|---|
| 训话选项/姿态与选项 ID | 未闭环 | 记录数值 kind 无标签；数据记录到消费 vfunc 的完整映射缺失 |
| 性格属性/主帅激励阈值 | 未闭环 | 需追到实际应用的 player/context vfunc 与数值属性 dataflow |
| 士气区间、比分差、主客场/赛季阶段 | 未闭环 | 未确认控制这些分支的有效字段与结果写回路径 |
| 士气/信心/压力变化系数 | 未闭环 | `0x2511CF0` 常数加载不是收益表；缺结果写回的完整计算链 |
| 扔水瓶/批评表现的收益或崩盘阈值 | 未闭环 | option 标签和执行函数未配对 |
| 新闻发布会 tone-ID 与关系增量 | 未闭环 | `0x2956500`/`0x2131CC0` 与辅助函数未闭合至增量写入公式 |
| `.rdata` 浮点收益表 | 未确认 | 已知 shout 数据区是混合/打包块，不能将任意 4 字节重解释为 f32 收益 |

## 可执行实现与验证
- `reimpl_teamtalk_coefficients.py`：仅实现 packed date decode、数值 kind bitmap 与 date gate；未闭合反应函数一律抛出 `UnresolvedModel`。
- `verify_teamtalk_coefficients.py`：静态一致性检查与合成域 sweep，不是引擎行为验证。
- `verify_result.json`：`all_pass=false`；live samples = 0，MAE/max error/hit rate = `null`。合成 gate/kind 测试不能替代提示要求的实机 5000 样本回测。

## 实机与安全边界
本轮未取得可以对训话/发布会行为前后采样的实机数据集，也未声称回测。没有调试器、断点、写内存或全进程 dump 操作。后续要达到完成标准，必须先在允许的实机只读输入中拿到至少 5000 个带真实输入/输出标签的效果样本（或全部可用样本），再以静态调用链确定预测公式并报告 MAE、最大误差、命中率；若样本无法经安全只读通道获取，维持未闭环状态。

## 来源
- 前序轨道：`tracks/t27_press_teamtalk_shouts_media/out/REPORT.md`、`tracks/t36_deep_teamtalk_press_interaction_matrix/out/REPORT.md`。
- 本轨新反汇编与引用：本 `out/` 下 `disasm_player_response_1254810.txt`、`disasm_teamtalk_dispatch_2b58450.txt`、`disasm_media_aux_213b430.txt`、`xref_player_response_1254810.json`、`xref_dispatch_11c7c40.json`。
