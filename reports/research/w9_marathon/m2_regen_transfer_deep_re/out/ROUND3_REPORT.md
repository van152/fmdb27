# M2 第 3 轮：TRANSFER_MANAGER / value-wage filters

## 样本和证据

只读 `game_plugin.dll`，SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`，ImageBase `0x180000000`。vtable 来自 O8 严格 COL→TypeDescriptor 校验且槽指针精确命中 O4 函数起点；完整汇总、函数指令、O4 direct calls/callers、RIP 引用、scalar FP literal 保存在 `transfer_vtables.json`。

## 三张 TRANSFER_MANAGER 虚表

严格闭合的 RVA 和槽位总数：

| vtable | this 子对象偏移 | slot 顺序入口 RVA |
|---|---:|---|
| `0x4D90898` | 0 | `0xC27E00` |
| `0x4D908A8` | 8 | `0xC27E30`, `0xC04D10` |
| `0x4D908D8` | 24 | `0xC27E70`, `0xBFE620`, `0xBFE660`, `0xBFE6A0`, `0xC012C0`, `0xAED6F0`, `0xC27EB0`, `0xBE58A0`, `0xBE47C0` |

合计 **12 个虚函数**。多项 `0xC27Exx` 为短函数/调整 thunk，调用通用 helper（例如 `0xAEC2A0`、`0x4940D80`、`0xAF5840`）；O4 没有将其虚调用点解析成 direct caller，故“无直接 caller”不代表不可达。

可分辨的功能线索：

- `0xBFE6A0`（slot 3）是大函数（10,347 B），具备对 `PAST_TRANSFER`、`OBJECT_STORAGE_ENTRY<KEY_CLASS>` 等数据的引用，包含 118 个直接 call；更像转会记录/存储路径，尚不能命名为报价打分函数。
- `0xAED6F0`（slot 5）有 3 个 direct callers：`0xA8A160`、`0xAEC2A0`、`0xE2E380`；有 22 个直接 call。其 caller/callee 清单在 JSON。该函数是本轮较明确的上游链路枢纽，但没有字符串证据证明其返回值即 AI 接受报价的效用分。
- `0xBE58A0`（slot 7）引用 `CONTRACT_OFFER`、`LOAN_CONTRACT`；`0xBE47C0`（slot 8）引用 `CONTRACT_OFFER`、`FULL_CONTRACT`。两者含合同对象访问/字段处理，不可直接据此说成报价“评估/接受”公式。
- 12 槽函数的全部 direct-call 清单与 exact O4 函数范围记录在 `transfer_vtables.json`；O4 基于 exception range，少数 unwind 边界可能不是源码函数边界。

## PERSON_VALUE / PERSON_WAGE_FILTER_RULE

O8 strict RTTI 映射：

- `PERSON_VALUE_FILTER_RULE` vtable `0x51A24D8` slot 0 → `0x4260010..0x426003A`。
- `PERSON_WAGE_FILTER_RULE` vtable `0x51A2CF8` slot 0 → `0x4261ED0..0x4261EFA`。

两者在反汇编层面几乎完全相同：保存 `edx`/`rcx`，对对象 `+0x10` 调用 `0xC2B80`，如果 `edx != 0` 再调用无精确 O4 起点的 `0x4940EB0`，最后返回原对象。`0xC2B80` 在 SQLite 中有 2,563 个 direct callers，说明是高度通用 helper；不能据方法名声称其中计算估值或 wage demand。`0x4940EB0` 也有大量 caller，但 O4 没有对应精确范围。

额外追踪到 `0xB0F540..0xB105E6`：该函数引用 `selling_team_repuation`、`player_reputation`、`min_player_value`、`max_player_value`，3 个 direct callers 为 `0xB04EA0`、`0xB0ED30`、`0xB62CF0`。这证明有按声望/最低最高身价的筛选路径，但不能仅凭字段标签断定其正在求市场价。`PERSON_ESTIMATED_WAGE_FILTER_RULE` 亦被 O4 RTTI 字符串识别（vtable 不属于用户本轮指定的两个类，未将其槽误并入）。

## 浮点 literal 复核

`transfer_vtables.json` 对根虚函数和候选过滤/上下文函数中，显式 scalar SSE RIP 内存操作数解码到 **5 个唯一地址**：

| RVA | 原始值 | 反汇编现场 | 结论 |
|---|---|---|---|
| `0x4D8E68C` | float32 `1.05` | `0xB10165 mulss`，`0xB0F540` 的 `+0x264` CA 候选值先转 float 再乘，结果截断；随后与 `+0x266` 值比较 | 可确认 1.05 是这个筛选/评分分支的缩放因子；不能据此命名为货币估值因子 |
| `0x4C01290` | float32 `52.0` | `0xBE4D50 movss`，`0xBE47C0` 中对虚调用返回整数转 float 乘 52，之后进入按除数拆分/比较逻辑 | 数值可确证；结合附近合同分支猜作周/年换算仍属语义假说，待定位操作数类型与上下文 |
| `0x582AFDC` | `.xpdata` float32 `0.0` | `0xBE4D75 mulss` | 位于 writable/global section，不当作只读常量池系数；可能是全局初值/运行时数据 |
| `0x4BFE680` | float32 bit pattern `0xFFFFFFFF`（NaN） | `0xBFEEB4 movss` | sentinel/NaN 候选，不作数值系数解释 |
| `0x4D905C0` | double bits `0xFF676981FFFFFFFF` | `0xBE5911 movsd` | 数值极端且接近 sentinel，不作正常估值系数解释 |

数据流限定在 O4/O8 可得静态证据；没有动态验证或基于寄存器全程的 SSA。原始字节、section 和引用现场均在 JSON。

## 锚点追踪及限制

- `transfer_fee_value` 字符串 RVA `0x4D909D3` 的 xref 落在 `0xB16F80..0xB1EA69`，周围还连续引用 transfer_type、分期款、appearance/league/int'l bonuses、loan-back wage、future fee、buyback 等键。反汇编主体是成组字段/字符串构造、赋值和序列化处理（802 个 direct calls）；所以这是 transfer-offer/fee 条目处理的有力锚点，**不是独立估值公式证据**。
- `SHORTLIST_MANAGER_patch_player_value_revamp` 位于 `0xEF4980`；`Reconsider player value` 引用位于 `0x1599C90`。二者均已输出函数/直接调用清单。前者名字像更新补丁，后者是带日志文本的路径；尚不能等同于身价估值数值实现。
- 这轮还不能完整还原 AI 报价接受概率/效用、球员当前市场价值模型或工资需求模型。值/工资规则 vtable 是过滤规则 accessor，并非已证公式。报价收益和合同字段的读写能定位，但需要把其下游实际消费者与人事价值、工资期望 getter 的数据流逐项闭合。

## 复现

`py -V:3.12 -B scripts/m3_transfer_vtable.py --selftest` 已通过。重新执行生成 `transfer_vtables.json`。无动态调试、未写游戏/编辑器目录。
