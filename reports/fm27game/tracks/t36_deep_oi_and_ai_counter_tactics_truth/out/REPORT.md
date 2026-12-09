# T36-02：OI 消费路径与 AI 战术反制——定点 RTTI/vtable/disasm 结果

## 执行范围及结论

本轮直接使用 `runtime/live_t25/rtti_all.txt` 搜索 `OPPOSITION_INSTRUCTION`、`TACTIC`、`AI_MANAGER`、`MATCH_PLAN`、`COUNTER`、`MENTALITY`、`FORMATION`，用 `scripts/t25_re_toolkit.py` 对命中类执行 `vtable`，并对关联虚函数执行定点 `disasm`。未做全 `.text` 反汇编。

**结论仍未闭合：** 找到了真实 OI advice RTTI、相关虚表及 assistant/event 类，但实际反汇编落到的是 advice 对象复制/分配或战术变化事件序列化，尚未找到比赛引擎消费 OI 的运算函数；没有可报告的 OI 浮点乘数。AI 侧找到 `TACTICS_MANAGER` 和战术事件，但没有找到可证明赛前心态/排阵或按对手阵型反制的函数。AI 反制命题目前既不能证实也不能否定。

## OI RTTI 命中及 vtable

以下均由本次对 `rtti_all.txt` 的类名解析并用 toolkit 的 `resolve_vtable` 得到；RVA 为模块 RVA。vtable 均含通用基类操作和专用建议虚函数。

| RTTI 类 | vtable RVA | 专用建议虚函数 | 本次反汇编观察 |
|---|---:|---:|---|
| `ADD_WEAK_FOOT_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION` | `0x50F4F28` | `0x3C1B290` | 分配 `0x48` 字节并复制对象字段；无浮点乘数 |
| `ADD_MARKING_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION` | `0x50F5028` | `0x3C1B610` | 同上；无浮点乘数 |
| `ADD_PRESSING_TRIGGER_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION` | `0x50F5128` | `0x3C1B990` | 同上；无浮点乘数 |
| `ADD_TACKLING_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION` | `0x50F5228` | `0x3C1BD10` | 同上；无浮点乘数 |

例如 `0x3C1B990` 指令为调用 allocator(`ecx=0x48`)，随后从源对象复制若干 qword/byte，设置目标 vtable 和返回值。这是对象克隆路径，不是比赛中压迫强度运算。各 RTTI 的 vtable 虚函数完整列表写入 `oi_ai_evidence.json`。

模板类 `CLASS_INFO_TEMPLATE<ADD_*_OPPOSITION_INSTRUCTION_ADVICE_SUGGESTION>` 也有各自 vtable；其代表性函数 `0x3C26190`（marking 模板）只显示 `0x18` 字节分配/释放路径。类型名说明 backroom advice 支持针对性设置建议，不说明实际 match engine 算法。

## 战术变化/event 路径反汇编

- `ASSISTANT_OPPOSITION_INSTRUCTIONS_FLAG_AS_TACTIC_CHANGE`：vtable `0x52B5248`，虚函数含 `0x46E4500`、`0x46E4420`。前者是 `0x18` 字节分配/释放包装；后者经流对象虚函数读取/写入字节字段并检查状态，属于序列化/事件路径。
- `TACTICS_CHANGE_OPP_PLAYER_SPECIFIC`：vtable `0x5210388`，虚函数含 `0x42F91E0`、`0x42F9080`。前者也是 `0x18` 字节分配包装；后者执行字段流读写并调用 `0x3253D50`，不能据此解释为比赛 OI 数值消费。
- `TACTICS_MANAGER`：主接口相关 vtable `0x5036A08`，虚函数 `0x4C28620`、`0x2F5BBA0`、`0x7AEF00`、`0x7AEF10`。`0x2F5BBA0–0x2F5D73F`（0x1B9F 字节）确为大型函数，定点反汇编开头是 fourcc/XML-like 分派及资源/状态遍历；当前未证明它是 AI 赛前决策或 OI 运算函数。不能仅因类/函数属于 tactics manager 就赋予该语义。

## AI / MATCH_PLAN / COUNTER 搜索

- `AI_MANAGER` 搜索命中 `FANTASY_DRAFT_AI_MANAGER_UI_HANDLER`，是 UI handler 类型，不是已经识别的比赛 AI 决策类。
- 未找到 `MATCH_PLAN` RTTI 类。
- `COUNTER` 没有命中战术反制选择类（其余 generic C++ reference counter 等偶然词项不作战术证据）。
- 找到 `TACTICS_MANAGER`、`FORMATION_MENTALITY_TRANSLATABLE`、`TEAM_MENTALITY_ADVICE_SUGGESTION`、以及 `PRE_MATCH_TACTICAL_ADVICE_NEWS` 等类型，但这些是数据格式化/建议/新闻类名，不能作为 AI 实际选阵公式证据。
- RTTI 未命中不代表非 RTTI/inlined 逻辑不存在，因此结论是“尚未定位”，不是“AI 一定不反制”。

先前 `MATCH::play 0x35E646` 和 `MATCH_MANAGER::load_tactics 0x34FA25` 仅作为候选入口背景；本轮没有证明它们或其 callee 消费 OI，也没有证明比赛决策考虑声望、近期战绩或赔率中的哪项。

## 公式/结论状态

| 目标 | 状态 |
|---|---|
| Trigger Press、Tackling、Marking、Weak Foot 的比赛引擎实际消费函数 | 未定位；本轮 OI 专用命中是 advice 克隆函数 |
| 精确浮点乘数、枚举、`.rdata` 表、分支与 PI/TI 叠加 | 未发现/未还原；没有报告猜测数值 |
| 犯规/牌与拉扯防线空当代价 | 未还原 |
| AI 赛前选阵/心态函数 | 未定位 |
| 声望/赔率逻辑 vs 玩家阵型专门反制 | 无证据判定；须继续跟踪并控制变量验证 |
| 实机比赛中的 OI 对照验证 | 未执行 |

所以 `reimpl_oi_and_ai_tactical_counter.py` 仍采用显式 `FormulaNotRecovered` 防止将未知行为伪装成模拟器；这不是 1:1 引擎还原。离线验证的完整性检查通过，要求的逆向/实机验证 `all_pass` 仍为 false。
