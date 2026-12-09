# editor.exe vtable 谓词盘点（b52）

**证据等级：L3 静态；L4=0。** 本文是构建期静态参考，不表示编辑器运行时校验通过，也不是验证器能力进度。

## 1. 结论与计数边界

b42 的 `sub_140981550` 在重复 stage index 分支调用对象 vtable `+0x280`（byte offset **640**，slot **80**）；只有返回 0 才发出 duplicate-index 错误。b52 从 PE `.debug` 中的 MSVC x64 Complete Object Locator（COL）和引用指针重建了 RTTI vftable address points：

| 量 | 数量 | 口径 |
|---|---:|---|
| 有效 COL | 3,711 | signature/self-RVA/type-descriptor 结构一致 |
| RTTI vftable address points | 3,711 | COL 指针后连续的 executable-address 表项 |
| 含 slot 80 的表 | 122 | 每项都在 `vtable_predicates.json` 逐条记录 |
| slot 80 不同目标 VA | 14 | 全部 RTTI class 的原始 slot 80 目标，不等于 14 个校验谓词 |
| stage-family 且含 slot 80 | 12 | RTTI 名以 `@sicomps@@` 结尾的 `*_STAGE` 类 |
| stage slot 80 恒真 / 恒假 | 3 / 9 | 仅对下面枚举的 stage family 下结论 |
| resolver 的 8 个虚方法偏移 | 78 条 stage-family 指针记录 | +312/+616/+624/+632/+656/+784/+808/+1064 |
| 未类型化 executable-address 长区 | 4 段 / 4,113 qword | `.debug` 96+762；`.reloc` 1,605+1,650；逐项标成候选负结果 |

**任务书提到的“640 个 predicate”仍没有被证据确认。** 不能把 byte offset 640 与 640 个函数混为一谈。机读文件保留 3,711 个 COL-backed vtable 状态、全部 122 个 slot-80 项、1,307 个全 RTTI resolver-slot 项，以及 4,113 个无类型身份的 executable-address 项。`.reloc` 的两段大数组是新发现的候选源，但没有 COL/type、表起点 XREF 或到 59+9 断言的映射；不冒充 640 项谓词表。

## 2. `STAGE-DUP-INDEX` 的 slot 80 映射

stub 字节是 editor.exe 可执行体内的 L3 证据：

- `0x1400015B0`: `31 C0 C3` → `xor eax,eax; ret`，恒返回 false。
- `0x1400015E0`: `B0 01 C3` → `mov al,1; ret`，恒返回 true。

| RTTI 类 | vtable VA | slot 80 target | 形状 |
|---|---:|---:|---|
| `FUTURE_STAGE` | `0x1418642a8` | `0x1400015b0` | false |
| `VIRTUAL_CUP_STAGE` | `0x1418645a8` | `0x1400015e0` | true |
| `VIRTUAL_LEAGUE_STAGE` | `0x141864978` | `0x1400015e0` | true |
| `VIRTUAL_GROUP_STAGE` | `0x141864e18` | `0x1400015e0` | true |
| `CUP_STAGE` | `0x141868cc8` | `0x1400015b0` | false |
| `BASE_GROUP_STAGE` | `0x14186b768` | `0x1400015b0` | false |
| `GROUP_STAGE` | `0x14186ba98` | `0x1400015b0` | false |
| `LEAGUE_STAGE` | `0x14186c8d8` | `0x1400015b0` | false |
| `STAGE` | `0x141871488` | `0x1400015b0` | false |
| `EMPTY_STAGE` | `0x141871828` | `0x1400015b0` | false |
| `AVERAGE_POINTS_STAGE` | `0x14189f3f8` | `0x1400015b0` | false |
| `SUB_LEAGUE_STAGE` | `0x1418a1738` | `0x1400015b0` | false |

与 `reports/editor_gen/b42_evidence/engine_decomp_140981550.c:339-371` 合读：现有 stage 对象 slot 80 返回 false 才触发重复 index 错误；所列 `VIRTUAL_*_STAGE` 返回 true 时该错误分支不触发。因此 #14 是**受虚拟阶段类型谓词门控的条件性检查**，不是无条件唯一性。12 个 vtable 名来自对应 COL 的 RTTI type descriptor，方法返回形状来自目标 stub 的静态字节；没有宣称完整类层级或 L4 行为。

其余 110 个有 slot 80 的 vtable 属其他 RTTI 类；只因数值 slot 相同，不能把它们误标成 stage predicate。其余 3,589 个 vtable 没有可恢复的 slot 80 项。每条分别记录在 JSON 的 `slot80_verdict` / `slot80_rationale`。

## 3. Ranking stage resolver 虚方法与 XREF

`sub_14093B0C0` 遍历 stage array `[a1+448,a1+456)`，调用 byte offsets +312/+616/+624/+632/+656/+784/+808/+1064 过滤/选择 stage，并将选中对象的 +312 方法用于结果。扫描到的 12 个 stage-family vtable 对这些 selector 共给出 **78 个逐项 method pointer**；同一偏移在其他 RTTI 类上的候选也全部保存在 JSON（合计 1,307 项，保守标为同数值 slot 的 type-unlinked 观察）。其中不少无 RUNTIME_FUNCTION 边界的短入口已在 `b52_evidence/virtual_method_thunks.txt` 逐条转储；Hex-Rays 批次尝试结果在 `b52_evidence/vtable_slot80_ida.json`。

获得的直接断言 XREF：

| 断言 | vtable/函数 | 错误字符串 VA → 文本 | 证据 |
|---|---|---|---|
| `STAGE-NAME-MISS` #49 | `CUP_STAGE` vtable +312 → `sub_140AB5390` | `0x14190cb7e` → `stage name should be set here` | 字符串代码引用 `0x140ab5a06`；`sub_140809040` 调用 `0x140ab5a18` |
| `STAGE-ACH-NO-STAGE` #48 | `sub_14093D3E0` | `0x1418e14ba` → `stage achievement type ranking level with no stage set` | 字符串引用 `0x14093e3ad`；helper call `0x14093e3be` |
| 新的 seed 外候选 | `sub_14093D3E0` | `0x1418f86af` → `Competition is using wrong stage for ranking level info` | 字符串引用 `0x14093e132`；helper call `0x14093e143`；不冒充 59 行中的既有项 |

`sub_14093AE60` 是 thunk 到 `sub_143881DE0`。后者从 stage slot +312 取得 ranking-level 信息，在结果结构 `+19` 与输入 level 不同时发出 inline 文本 `ranking level is wrong`。相关 Hex-Rays 伪代码见 `b52_evidence/engine_decomp_143881de0.c`；`sub_14093D3E0` 伪代码见 `b52_evidence/engine_decomp_14093d3e0.c`。

## 4. “640”候选源与未类型化指针台账

PE 中一共发现 4 段达到长指针阈值的 executable-address run；`vtable_predicates.json` 对全部 **4,113 qword** 逐项记录 index、entry VA、target VA、区段和负理由。run B 后续已确认为 CRT `_initterm` 初始化回调表并排除 validator；run A/C/D 仍无可建立的 COL/type-to-rule 绑定，不冒充 vtable 或 validator array。

| run | VA 范围（end-exclusive） | 项数 / target 去重 | 区段 | 当前结论 |
|---|---|---:|---|---|
| A | `0x1417d6dd0..0x1417d70d0` | 96 / 74 | `.debug` | 非执行只读数据区；74 个 `.rdata` 代码目标，未见 validator/XREF 关联 |
| B | `0x141943e40..0x141945610` | 762 / 589 | `.debug` | CRT `_initterm` 的 762-entry dynamic initializer array；非 validator |
| C | `0x1421a8900..0x1421abb28` | 1,605 / 1,605 | `.reloc` | 未类型化大指针区；无 PE RUNTIME_FUNCTION owner |
| D | `0x1429550f0..0x142958480` | 1,650 / 1,650 | `.reloc` | 未类型化大指针区；无 PE RUNTIME_FUNCTION owner |

run A 专项 L3 记录在 `b52_evidence/debug96_table_triage.json`，生成器为 `scripts/b52_debug_pointer_table.py`：96 项指向 74 个不同的 `.rdata` 代码入口；72 个入口是 tail-jump wrapper（69 跳向 `.reloc`、3 跳向 `.rdata`），得到 70 个不同 jump destination。目的地中 31 项有 IDA function item 并成功 Hex-Rays；21 项调用数值转换 thunk `sub_1404BC020 → sub_142C455B0`。Hex-Rays 报告 `float(double a1)` 签名，但伪代码实际读取参数低 32-bit float lane，故 ABI/input 类型不单独定论；非负值走 toward-zero 截断，负非整数在恢复符号前加 1.0，在有限、signed-32-bit 转换范围内呈 floor-like 行为（常量 `0x1417597f0=1.0`、符号掩码 `0x141770840=0x8000000080000000`）。21/31 个目的函数的转换形状可识别，0 项命中 `sub_140809040` 或错误字符串。另有两个非尾跳入口直接以 `cvttss2si` 将 `[rdx]` 的 float32 转成 signed integer，再分别向 `[rcx]` 写入低 8 位（table indices 4/6）或低 16 位（indices 12/14）；这只识别局部转换适配器，不证明表级用途。run A 的 index 80（候选 +640 / VA `0x1417d7050`）指向 `0x140497570`：`mov r8d,0x10; jmp 0x140495470`；目的函数经 `sub_1417589F0` 调用 `VCRUNTIME140.dll!memcpy`，故这是 16-byte copy adapter，不是 Boolean predicate。相同 dispatch 区还有 4/8-byte memcpy adapters，各出现 6 次。run A 未证明是 vftable，不能将其 index 80 称作目标 vtable slot。表级用途与 validator 关系仍未恢复，因此不计入 640 谓词。`.debug` section characteristics=`0x40000040`（只读、非执行），该段未加载进当前 IDB；IDB 样本 cell xref、全可执行段 RIP-relative 扫描、run A 全部 96 个 cell VA qword literal 扫描及表边界 qword 搜索均无命中。有限静态负结果不能排除通过间接/索引或运行时构造地址使用。

`.reloc` 两段内的历史 interior candidate `0x1421a8960`（run C 的 index 12）和 `0x142955140`（run D 的 index 10）不是已证实的 array start。IDA 扫描显示 run C/D 分别有 420/376 个 pointer 落在已建 IDA function item 中，其中 385/348 个精确命中 function start；仍无 PE `.pdata` unwind owner。全量 `sub_140809040` XREF 属主集合与这两段函数属主交集为 0。直接 xref 样本没有命中 start、slot 0 或 slot 80 cell。全可执行段扫描对两个 end-exclusive VA 各找到一条 RIP-relative 引用：run C 的 `0x141f54cda` 是 `lea rdi, [rip+...]`；已有 IDA caller 伪代码（`reloc_pointer_array_context.json` 对应 `sub_141F54C53`）将边界 qword 用作混淆算术输入，而非可见的数组循环界限。run D 的 `0x143bf09a3` 是 `add r11, qword ptr [rip-...]`，无 PE unwind owner；边界 qword 值 `0x2192f374` 也不是 executable VA。这两处孤立引用都不建立数组消费或身份。重放与机器结果：`scripts/b52_reloc_boundary_refs.py --selftest --json`、`b52_evidence/reloc_end_boundary_refs.json`。

slot 80 的两个 `.reloc` 候选仅显示混淆代码形状：run C 的 `0x1423ef1c0` 可 Hex-Rays，但返回 `__int16` 的字段/常量计算；run D 的 `0x142767270` 没有 IDA function item，raw 起始指令触及对象字段。没有证据证明它们是 Boolean validator predicate。`b52_evidence/reloc_array_batch_0000.json` 至 `reloc_array_batch_0014.json` 按函数地址对两段 `.reloc` run 中全部 733 个 exact IDA function starts 分批尝试 Hex-Rays：166 项成功、567 项返回 none；15 个 batch（最后一批 33 项）均 0 项直接调用 `sub_140809040`。所有可反编译项仍是混淆对象字段更新、间接控制分派或标量/字段派生形状，没有证明这些数组属于谓词集合。成功项主要是混淆对象状态更新/间接控制转移/标量结果；batch 2 命中 run C slot80 target `0x1423ef1c0`，反编译为 `__int16` 字段/常量派生结果，并不支持 Boolean predicate 解释。尚未映射到 59+9 规则。boundary XREF caller 伪代码在 `reloc_pointer_array_context.json`；代表 slot80 target 伪代码/负结果在 `reloc_array_slot_samples.json`。

run B 的用途现已由 L3 静态链钉住：`sub_141758BC0` 的 IAT 槽 `0x1419488d0` 对应 `api-ms-win-crt-runtime-l1-1-0.dll!_initterm`；`sub_141758BD0` 的槽 `0x1419488d8` 对应 `_initterm_e`。`sub_1447E7910` 在一次性 guard 下分别将 `[0x141945638,0x141945658)` 交给 `_initterm_e`、将 `[0x141943e38,0x141945610)` 交给 `_initterm`。后者从首边界 qword 后的 `0x141943e40` 开始，恰有 762 个 pointer；589 个不同 `.rdata` target，497 个 tail-jump wrapper。全 PE 可执行段线性扫描仅找到这两个 direct CRT thunk callsite，且都属于该 startup function；因此没有其他 direct `_initterm`/`_initterm_e` 入口指向 `.reloc` 候选数组（间接/运行时构造调用仍不在此负结果范围）。故它是 CRT 初始化回调表，不是 validator predicate。证据/重放：`b52_evidence/debug762_crt_initializer.json`、`scripts/b52_debug_crt_initializer.py`。

**补充候选交叉检查（不等同 640 source）**：将 3,711 个 COL-backed vtable 的 62,087 个方法 entry 与 IDA 中 `sub_140809040` 的 991 个直接 XREF owner 相交，得到 627 个 vtable-entry occurrences、125 个唯一函数 owner。首批 50 个唯一函数已 Hex-Rays；其中 3 个 error-string VA 精确命中种子 #32、#45、#46。627 与任务书的 640 数值接近，但存在重复 owner（125 unique / 627 entries），且 helper 是通用错误构造入口，不能据此认定它们就是谓词集合；其余两批需继续检查。证据：`b52_evidence/vtable_error_helper_batch_0000.json`；重放：`scripts/b52_vtable_error_helper_batch.py --batch-index 0 --selftest --json`。

**逐项负结果范围**：run B 已证明属于 CRT 初始化回调而非 validator；run A/C/D 的地址仍没有足够 RTTI、XREF、错误字符串或 rule identity 证明属于目标 640 个谓词。对后者记录“未能证明用途”，不臆造语义，也不把任何未归属 run 冒充 640 项。

## 5. 重放、安全与限制

```powershell
py -V:3.12 -I scripts/b52_vtable_predicates.py --selftest --json
py -V:3.12 -I scripts/b52_vtable_predicates.py --dump 0x141868cc8
$env:IDADIR = '<ida-root> Professional 9.4'
$env:PYTHONPATH = '<ida-root> Professional 9.4\idalib\python'
py -V:3.12 scripts/b52_vtable_ida.py --extra-va 0x14093ae60 --extra-va 0x143881de0 --extra-va 0x14093d3e0 --extra-va 0x140cc37e0 --extra-va 0x141758bc0 --extra-va 0x1447e7910 --selftest --json
py -V:3.12 scripts/b52_vtable_array_batch.py --batch-index 0 --batch-size 50 --selftest --json
py -V:3.12 scripts/b52_debug_pointer_table.py --selftest --json
py -V:3.12 -I scripts/b52_debug_crt_initializer.py --selftest --json
py -V:3.12 -I scripts/b52_reloc_boundary_refs.py --selftest --json
```

IDA 批次对 43 个 vtable-derived unique targets 加 6 个引擎/排除分析 VA 共尝试 49 项；18 项 Hex-Rays 成功，31 项没有 PE unwind/function item，逐项保留原始 PE 转储与负理由，不猜函数边界。PE SHA-256=`b82ebe8e032f20171e813c02f53084dc0ac2c43bc8346beb742418efaadadab4`。IDB 只在本 worktree 的 `tmp_b52/editor_merge_v2.i64` 打开并保存；共享 `ida/editor_merge_v2.i64` junction 始终只读，哈希未变。无游戏/编辑器启动或进程附加。所有结论 L3，L4=0。
