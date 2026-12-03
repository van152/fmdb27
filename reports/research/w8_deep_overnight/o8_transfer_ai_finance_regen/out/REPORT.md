# O8 — 转会 / 身价 / 青训 / 财政静态逆向报告（更新）

## 状态摘要

对只读目标 `game_plugin.dll` 完成了全量 x64 异常函数表解析、Capstone RIP-relative xref 扫描、目标函数反汇编与严格条件下的 MSVC RTTI CompleteObjectLocator/vftable 扫描。

- SHA-256：`f79b0a3413dd0e3f461b0afbc3ff397003f4a26d7525a30717428de6a8b91196`
- ImageBase：`0x180000000`；`SizeOfImage=0x17CB9000`
- PE Exception Directory：RVA `0x17999000`，大小 `0x1A77C8`；144,550 条 12-byte RUNTIME_FUNCTION 项全部通过范围校验。
- 全量扫描：144,550 个函数边界、18,853,593 条反汇编指令、0 个 decode failures；匹配到 15 个对目标文字/RTTI 名称的 RIP-relative 引用。
- RTTI/vtable：13 个严格匹配结果；导出 28 个引用函数/vtable 函数的完整 Capstone 指令、指令立即数、内存位移、RIP 引用与直接分支目标。
- 证据：函数边界与指令属于 **L3 静态反汇编证据**（精确 RVA/VA 列于 `disasm_closure.json`）。但算法语义、浮点系数和完整调用图仍未闭合；`L4=0`。

## 产物

- `disasm_closure.json`：全量异常目录统计、目标引用、13 个 vtable、28 个选定函数完整指令清单及 immediate/memory displacement/direct-call 数据。
- `rva_index.json`：之前生成的 2,652 项候选字符串/RTTI RVA 全索引。
- `analysis.json`：精选名字/RTTI 线索与待解决问题。
- `REPORT.md` / `DONE.md`：本报告与状态。
- 工具：`scripts/o8_transfer_disasm_closure.py`（`--help`、`--selftest`）。

## 函数 xref 闭合

| 目标字符串 | 引用它的函数边界（RVA） | 函数入口 VA | xref 指令 RVA | 解读限制 |
|---|---|---|---|---|
| `REGENERATION_MANAGER::create_newgens_for_club(...)::operator()` | `0x30B5920..0x30B6CFA` | `0x1830B5920` | 12 处 LEA，见 JSON | 引用该符号文字的真实函数边界已定位；字符串本身不是函数入口名称证明。函数 1,137 条指令，反汇编已输出。 |
| `REGENERATION_MANAGER_fill_newgen_spec_new_data_fm26` | `0x30CF9E0..0x30CFB5E` | `0x1830CF9E0` | `0x30CFA7B` | 文字引用函数仅 61 条指令；名字可能是诊断/符号标记，不能直接等同核心填充算法。 |
| `REGENERATION_MANAGER_fix_future_regen_wrong_attributes_fm27` | `0x30CF9E0..0x30CFB5E` | `0x1830CF9E0` | `0x30CFAED` | 同上；未据名称猜测修正字段。 |
| `youth_recruitment` | `0x10CACD0..0x10D069D` | `0x1810CACD0` | `0x10CAE3E` | 找到消费该键名的函数范围；未证明其为 youth recruitment 公式实现。 |
| `youth_rating` | `0x13AB7D0..0x13AF0BC` | `0x1813AB7D0` | `0x13ABE98` | 找到消费该键名的函数范围；未恢复 rating→PA/newgen 分布映射。 |

例：`create_newgens_for_club` 标记 xref 指令 `0x1830B5BCB`，机器码 `4c 8d 0d 6c d6 f2 01`，Capstone 解码 `lea r9, [rip + 0x1f2d66c]`，指向 RVA `0x4FE323E`。完整 15 条引用以 JSON 为准。

## RTTI / 虚表闭合

采用 x64 MSVC COL 结构（signature=1、`pSelf` 与 COL RVA 一致、`pTypeDescriptor` 精确匹配目标 RTTI 名称），并要求 vtable 后续指针命中 exception table 的函数入口；结果如下。表 RVA 为 vftable 起始地址（首项函数指针），完整槽位和 end RVA 在 JSON。

| RTTI 类 | vftable RVA | 已识别的虚函数入口 RVA（槽序） |
|---|---:|---|
| `TRANSFER_MANAGER` | `0x4D90898` | `0xC27E00` |
| `TRANSFER_MANAGER` | `0x4D908A8` | `0xC27E30`, `0xC04D10` |
| `TRANSFER_MANAGER` | `0x4D908D8` | `0xC27E70`, `0xBFE620`, `0xBFE660`, `0xBFE6A0`, `0xC012C0`, `0xAED6F0`, `0xC27EB0`, `0xBE58A0`, `0xBE47C0` |
| `SCOUT_MANAGER` | `0x4F2E168` | `0x2749040` |
| `SCOUT_MANAGER` | `0x4F2E178` | `0x2749070`, `0x2740A20` |
| `SCOUT_MANAGER` | `0x4F2E1A8` | `0x27490B0` |
| `REGENERATION_MANAGER` | `0x4FE3058` | `0x30C9820` |
| `REGENERATION_MANAGER` | `0x4FE3068` | `0x30C9850`, `0x309C8C0` |
| `REGENERATION_MANAGER` | `0x4FE3098` | `0x30C9890` |
| `FINANCIAL_FAIR_PLAY_MANAGER` | `0x502AF40` | `0x360D580` |
| `CLUB_FFP_SANCTION_INFO` | `0x4DA6CC8` | `0xC654F0` |
| `PERSON_VALUE_FILTER_RULE` | `0x51A24D8` | `0x4260010` |
| `PERSON_WAGE_FILTER_RULE` | `0x51A2CF8` | `0x4261ED0` |

上表这些入口函数的函数结束 RVA、槽位索引和 Capstone 指令都在 `disasm_closure.json`。这些 RTTI 类型中的 manager vtable 项属于确实由该类型 COL 指向的函数，但仅凭 RTTI 不能给它们命名为“报价算法”“估值函数”或“FFP 核心计算”。

## 常量、结构位移、调用关系

`disasm_closure.json:selected_function_disassembly` 为选定函数完整指令。每条记录包含字节、操作码、立即数、基址/索引/位移/宽度、RIP 目标和直接 call/jmp 目标；函数级提供 `immediate_constants`、`memory_displacements` 和 `direct_call_targets`。注意：这些立即数混合了分支地址、错误码、枚举、长度、偏移和可能的数值常量，尚未完成数据流归因，**不能直接视为业务系数或结构体字段名**。浮点字面量与 RIP 数据区的 float/double 解码本轮未做。

直接调用目标已按函数保存，可作为初始 call graph 邻接表；没有对这些目标递归做业务语义标注或完整伪代码还原。不能从若干 `disp` 值直接声明字段偏移。

## 当前可以确认 / 尚不能确认

可以确认：

1. 上述字符串/键名确有指令级 RIP-relative xref，xref 所在函数范围由 PE exception directory 严格限定。
2. manager 和相关 filter/sanction RTTI 类型具备由严格 COL 关系定位的 vtable；多个槽函数已被准确映射到 RUNTIME_FUNCTION 范围。
3. `youth_rating` 与 `youth_recruitment` 配置键分别由 `0x1813AB7D0` 与 `0x1810CACD0` 范围内的函数引用。

仍需 held：

- **估值/工资**：value/wage filter-rule 虚函数的业务职责、身价与 wage demand 公式、CA/PA/年龄/合同/声望/联赛系数。
- **AI 转会**：Transfer manager 三组 vtable 方法中哪一个执行 AI 引援、谈判策略或分期/附加条款估分；尚未追踪到决定函数的调用者/被调者语义。
- **Regen**：`create_newgens_for_club` 函数体虽然已提取，但 PA/位置/性格随机数路径、国家 youth rating 与俱乐部设置效果尚未完成数据流闭合；fill/fix 字符串 xref 不能替代实现证明。
- **球探**：SCOUT_MANAGER 虚函数和 report 知识更新尚未标注；星级偏差机制 held。
- **FFP**：经理 vtable 入口 `0x360D580..0x360D6B5` 的函数已反汇编，但会计期、阈值、罚款/禁赛/工资帽影响与规则配置仍未闭合。

因此没有编造伪代码、浮点系数、或把原始立即数标成业务常量。函数级原始证据已经落盘；语义级公式尚未达到全套闭环目标。

## 方法与复现

`py -V:3.12 -B scripts/o8_transfer_disasm_closure.py --selftest` 验证 PE exception directory（通过）。脚本使用 `fm27_config` 确定只读 DLL 路径，从 PE data directory index 3 读取 12-byte AMD64 `RUNTIME_FUNCTION` 项，按范围校验并用 Capstone 5 逐函数扫描所有代码边界。随后定位精确 RIP-relative 引用，识别 MSVC COL/vtable，并导出引用者及虚函数的逐条指令。不修改外部安装文件，不启动/附加游戏或编辑器进程。
