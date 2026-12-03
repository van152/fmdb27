# M2 第 2 轮：youth_rating / youth_recruitment

## 样本、范围与扩展

目标 `game_plugin.dll` SHA-256 `f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`，ImageBase `0x180000000`。全程离线只读。O8 范围的 3473 / 5436 条指令已在 `regen_disassembly.json`，本轮 SQLite O4 调用和引用扩展在 `youth_chain.json`：

| 根 RVA | 直接 call site 数 | O4 精确目标数 | 展开精确子函数 | 直接调用者 |
|---|---:|---:|---:|---|
| `0x13AB7D0` youth_rating | 116 | 55 | 53 | 3 个调用点，来自 `0x11B9C70`、`0x11B9CC0`、`0xB2C6B40`（其中后者调用 3 次）|
| `0x10CACD0` youth_recruitment | 221 | 69 | 62 | O4 无 direct-call 命中；很可能经间接/虚调用或函数指针调用，但本轮未闭合 |

展开了一层直接子函数调用/RIP 引用，并保存所有目标的节名与字节窗口。未递归到完整调用树；间接调用无法由 O4 `calls` 表解析。

## 查表/分派路径

两根函数均呈现以 4 字节整数字段码为键的稀疏 switch 分派，不是普通随机/概率分布表：调用参数中的 code 经区间判断后按 4 字节 signed relative-offset 表跳到字段专属分支。精确表项/目标 RVA 在 `youth_switch_tables.json`：

- youth_rating：3 个 18 项表，base `0x4DF064C`、`0x4DF06DC`、`0x4DF0694`，索引为 `0..17`；多数项落入默认/无效分支 `0x13AC0B9`，少数跳到专用字段处理路径。
- youth_recruitment：16 项表 `0x4DDFAB4`（index `0..15`）与 24 项表 `0x4DDFAF4`（index `0..23`），稀疏目标主要返回/跳默认路径 `0x10CFC0E` 或 `0x10CADA4`。

另有多个对 4 字节 code 范围的比较/小型 bitset 测试；其全量控制流见原始反汇编。表项目标通过 `target = table_rva + sign_extend(entry_i32)` 复算。确证到的是分派结构，未将字段码映射为数据库 schema 名称，因为尚未完成和 Schema field ID 的核对。

## 语义证据及约束

### youth_rating

入口 `0x13AB7D0` 很快按 `edx` 中的 4-byte 字段码分派；成功分支通过传入接口对象的虚调用取值，再写入传入对象的多个 byte/word/dword 槽位。可见 `+0x883`、`+0x886`、`+0x868` 等目标偏移；若干分支通过虚表 `+0x40`、`+0x08`、`+0xB0` 取数据。RIP 字符串证据包括 `youth_rating`（`0x4DF03D8`）和 `reputation`（`0x4C4A21E`）。调用者位置已列入 JSON。

这与“国家青训评分公式”的解释不相符：反汇编直接显示的是**按字段码读/写对象的 dispatch/accessor 路径**。字符串 `youth_rating` 并不能证明此处计算了国家评分，更不能说明其如何调新人 PA。

### youth_recruitment

入口 `0x10CACD0` 按 `r8d` 中字段码进行多级 switch。RIP 引用命中 `youth_recruitment` (`0x4DDE267`)、`youth_coaching` (`0x4DDE247`)、`youth_facilities` (`0x4DDE256`)、`club_morale` (`0x4DDE279`) 和 `training` (`0x4DDE285`)；这些字符串与多个邻近字段访问/反序列化分支对应。入口有访问对象的虚调用、数据转换和对对象槽位的写入，但没有能独立证明设施/教练指标如何参与 regen PA/属性概率分布的显式公式。

字段名字符串是访问器/字段元数据证据，不等价于属性分布影响因果链。下一步须从 `create_newgens_for_club` 的 lambda/调用者出发追生成函数，并在具体读取这些字段后找到对新人属性/PA 写入的同一数据流；当前 O4 direct-call 图未给出 recruitment 的直接调用者。

## 浮点常量和数据池

本轮确定的直接 RIP 字符串/全局引用及字节数据列在 `youth_chain.json`。两个 O8 根函数中没有 `movss/mulss/addss/divss` 等以 RIP-relative 地址读取的浮点 literal；可见的 `movss` 在 `youth_rating` 根内主要是向临时向量槽存写值。故不能诚实报告一组“青训评分/PA概率浮点常量池”。helper 子函数中可能有浮点运算或表，须继续递归并检查指令数据流。引用窗口里大量数据是代码标签/字符串、全局、函数表或相对跳转表；其 `f32` 解释只是原始字节重解释，不算浮点常量证据。

第一轮 `create_newgens_for_club` 中 RVA `0x4D8E68C` 的 `1.05f` 有显式 `movss` RIP load + 后续 `mulss`，属于已证实常数；不能移植解释为国家评分或 PA 分布权重。

## 本轮结论（诚实边界）

本轮恢复了两函数的主要 switch-dispatch 机制、5 个具名字段字符串、根函数 direct-call 清单、可用的上游 direct callers，以及查表 entry 的确切 RVA。它们本身表现为字段访问/写入工具，不足以还原题目要求的完整“国家评分 → 俱乐部设施/青训主管 → 新人 PA/属性分布”因果链。尚缺：

1. 递归深入直接子函数中实际执行 getter/setter 的目标与全部间接调用目标；
2. Schema field code 到对象偏移/语义的交叉映射；
3. 从 regen 新人对象字段的写入点向上追踪设施、青训主管、国家 youth rating 的数据流；
4. 相关浮点/整数概率表的实际读取指令、索引范围、边界/归一化方式。

上述均 held/unknown；没有把名字相似或日志字符串当成因果证据。

## 工件

- `regen_disassembly.json`：入口完整反汇编与第一轮 regen 函数分析数据。
- `youth_chain.json`：O4 上下游 direct-call/RIP 引用、数据窗口和样本 hash。
- `youth_switch_tables.json`：五个已复算的相对跳转表。
- 核心脚本：`scripts/m2_youth_chain.py`，`--selftest` 已通过。
