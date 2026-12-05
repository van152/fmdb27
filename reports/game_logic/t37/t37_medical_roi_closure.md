# T37-02 医疗/体能科学 ROI 与伤病逻辑闭环

> Public research snapshot: local paths and process identifiers were removed. This report reflects the source workspace record and was not independently rerun for this repository.

## 结论与交付状态

**未闭环，`verify_result.json: all_pass=false`。** 本轨道在 T34/T27 已有证据基础上复核静态机器码，补齐并可执行化了若干有限算术片段；不能从现有证据反推出完整新伤概率、复发概率、设施/员工对恢复天数的完整系数或货币 ROI。按任务要求不把局部公式包装成 1:1 引擎。

目标 DLL：FM27 Steam build 26797085，`game_plugin.dll`，PE image base `0x180000000`，文件大小 406,938,072。静态 DLL 只读 mmap/定点 PE 读取；未使用调试器、断点、内存写、全进程 dump 或存档覆盖。

## 已确认的调用链和证据层级

既有静态证据追踪到以下有向链（RVA）：

1. `0x2F09930` injury manager tick 候选 → `0x2F1F1A0` daily injury update（T34 将其定位为每日更新入口；完整所有调用路径仍未证明）。
2. `0x2F1F1A0` 在 `0x2F1F94A` 和 `0x2F1FAD6` 调用 `0x2F36F40`；同一函数还调用 `0x11D7AC0` 医疗人员选择器（见 `out/disasm/0x2F1F1A0_injury_daily.txt`）。
3. `0x2F36F40`（`.pdata` `[0x2F36F40,0x2F379C8)`）读取传入 staff 的 `+0xDA` CA、`+0x30` physio、`+0x2E` people management，并读 player 的 injury proneness/natural fitness 及伤病上下文。它还更新 TLS RNG 状态；局部 staff 因子不等于总概率。
4. `0x2F1F1A0` 同时调用 `0x305E560` / `0x305EE10` 日期/恢复 helper；另在 `0x2F20E23` 调用 `0x2F379D0`，在 `0x2F21630` 调用 `0x2F37C10`。这些邻近 helper 与日更新链相关，但不足以把其所有输入/返回值命名为复发或概率。
5. 医疗候选选择器 `0x11D7AC0` 遍历 club `+0x60` medical staff triplet；运动科学候选选择器 `0x11D8150` 亦读取 staff sports-science 字段。候选排序路径本身不证明它们产生伤病率/恢复率增益。

这里满足了跨层追踪，但概率/复发/恢复业务值流未闭合；不存在已证明的完整 native `trigger -> RNG -> injury type/severity -> persisted injury -> recovery date` 输入输出公式。

## 可直接复核的指令与已还原片段

### A. 医疗候选/局部职员因子

在 `0x2F36F40` 的 `0x2F37007..0x2F370D2`：

- `movzx edx, word [staff+0xDA]`，随后符号处理及 `sar 1`，得到 signed CA/2。
- physio `staff+0x30` 与 people management `staff+0x2E` 分别执行 `imul 0x6667; add 0xCCCE; sar 17`，符号校正后 clamp `[2,20]`。
- `lea r9d,[r11+r9*4]` 形成 `4*physioStars + peopleManagementStars`；乘 CA/2 后，以 `0x51EB851F` 的 signed fixed-point 除法序列除以 100，并 clamp `[2,70]`。
- `0x2F370C8..D2` 形成 `100 - clampedScore`，作为返回 float 上下文的一部分。

`0x11D8150` 的运动科学 selector 评分路径（T34 既有反汇编）使用 sports-science 星级、乘 5、CA/2 与 100 分母来排序候选。该排序公式不能被解释为概率乘数。

### B. 局部恢复上下文因子（非完整恢复率）

`0x2F37911..0x2F3793C`：`cvtsi2ss`、`divss [0x04C58A78]`、`mulss [0x04C5ED60]`、`addss [0x04DFD068]`，然后对来自 injury/context 结构的 signed word 乘结果并 `cvttss2si`。其中：

- `0x04C58A78 = 100.0f`
- `0x04C5ED60 = 0.15f`
- `0x04DFD068 = 0.9f`
- 局部系数：`((100 - CA_scaled)/100)*0.15 + 0.9`（CA_scaled 在该代码块由 staff CA/2 派生）。

公式和浮点指令可复核，但其乘入的是上下文结构不同成员（`0x2F37903`、`0x2F37907` 的选择分支受 `r15d & 0x1000` 影响），加上输出后续 clamp 到 `[-? / 0x2710]` 路径，不能声称这是“恢复速度”完整公式。

### C. injury daily 中的恢复日数分支

- `0x2F1FDE9` 用 `divss` 除 RVA `0x04DDA254 = 4.5f`，只属于 duration `>=14` 的候选分支。
- `0x2F1FE41..0x2F1FE84` 对日期 helper 值求和达到阈值后，以 `0x4925` fixed-point 序列生成 ratio，并写 injury `+0x28/+0x2A` 及 `+0x33`。此路径需结合 `0x305E560`、`0x305EE10` 的 packed-date 语义才能完整解释。
- 另一已知 shortest-day 分支按 injury/context `+0x70` 的 signed byte 与 longest 相乘并按 100 缩放。该局部算术不代表全日 ETA 模型。

文件 `reimpl_medical_roi.py` 仅实现上述可隔离算术；对全概率、全 daily tick、复发显式抛 `NotImplementedError`。它不声称完整引擎。

## 伤病发生概率 / 复发 / ROI：未闭环项

- **新伤概率：未闭环。** 尚未隔离完整负荷、比赛/训练上下文、proneness、伤病类型、TLS RNG 到最终新记录产生的值流；T27 报告的 `0.4 / 20.0 / 0.8` 不能直接归因成独立概率/严重度/恢复通用系数。
- **复发：未闭环。** 既往记录/伤病类型关联字段被读取并不等于已定位独立 recurrence increment 或其触发条件。
- **运动科学/队医伤病率增益：未闭环。** 候选列表的筛选与效率分数已定位；没有证明哪个最终候选以何系数进入概率/恢复。
- **注射止痛针风险：未闭环。** RTTI/消息类型不能替代 native risk calculation。
- **设施曲线：未闭环。** T27 condition 更新有设施/恢复相关候选，但没有已证实完整 facilities -> injury record duration 数据流。
- **货币 ROI：未闭环。** 没有证实的“聘员成本 -> 节省伤病日/积分/资金”引擎公式。

因此不得提供统计上伪精确的误差指标或公式示意值冒充原生实现。

## 实机回测状态

尝试使用只读 broker 通道，但当前执行环境无法定位 `game_plugin.dll`（源验证结果记录了对应错误），故实机可用球员记录数为 **0**。既有 T34 结果只有 24 名球员的稀疏伤病指针检查（0 个非空样本），以及数组/字段布局检查；没有可导出的 5,000 条球员观测，也没有模型输出与原生目标值的配对数据。因此：

- 实机 backtest samples = 0（不是宣称全样本可用）；
- MAE / 最大误差 / 命中率 = `null` / 不可计算；
- 不以 synthetic helper sweep 代替游戏回测。

本轨道验证对可证实 helper 做了 20,202 个有限域/边界测试（10,201 个 selector 输入组合、10,001 个 duration 值）及 DLL 常量核验；这些是辅助函数域测试，不是 native 输出精度测试。

## 输出索引

- `reimpl_medical_roi.py` — 部分闭合算术，未知路径 fail-closed。
- `verify_medical_roi.py` — 静态常量/算术验证 + 只读 broker 可用性尝试。
- `verify_result.json` — `all_pass=false`，含检查项和可回测指标字段。
- `DONE.md` — 状态摘要。

所有本轨道产物仅写入 `tracks/t37_medical_roi_closure/out/`。
