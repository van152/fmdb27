# W6 — Summary reader、RTTI、动态探测与 30,598 B 口径核对

## 新增结论

1. **30,598 B 差值已精确调和。** W2 与 O2 两份 JSON 的 32 个 body 逐项 `offset / length / typed_bytes / opaque_bytes` 全部完全一致。差异不是 body 数据：O2 汇总 32 个 body 区间；W2 coverage 汇总整个文件，额外包含 header、body delimiters 和 tail。
2. **静态 RTTI 证实 `DATABASE_SUMMARY` 只有一个虚表槽。** `editor_atlas.sqlite` 中主类 vftable `0x141D25918` 的 slot 0 指向 `0x140C86880`；Hex-Rays 显示它是删除析构函数/释放 helper，不是读取函数。真正的 summary 文件 reader 是非虚函数 `0x140C82870`，被 `0x140711870` 在 callsite `0x140711C84` 直接调用。
3. **L4 动态栈仍未捕获。** 独立进程的 hook 已安装但目标 ReadFile 为 0。用户先前指定 PID 27880 在 attach 检查时已不存在；随后观察到不同的 editor PID 33188，未 attach 或干预该进程。没有通过改写 mutex 名或绕过 `ExitProcess` 强行并发运行，因为这会更改编辑器的单实例/退出控制，可能违反只读环境边界。

## 1. RTTI、虚表及调用关系（静态 L3）

只读查询 `scratch/w9_marathon/m8_editor_exe_full_re/out/editor_atlas.sqlite`：按 `SUMMARY | DATABASE_SUMMARY | SIMPLE_VARS | EXTRA` 匹配到 **26 个 RTTI type、29 个 vftable**（完整列表在 `atlas_summary_audit.json`）。其中：

- `.?AVDATABASE_SUMMARY@db@@`：vftable `0x141D25918`，只有 slot 0 → `0x140C86880`。本次 Hex-Rays 结果确认该 slot 是 deleting destructor/helper：调用 `sub_140091610()`，按条件 `free(Block)`。
- `MANUAL_SINGLETON<DATABASE_SUMMARY>` 和 `AUTOMATIC_SINGLETON<DATABASE_SUMMARY>` 也有 RTTI；singleton wrapper 虚表各 1 槽。
- 匹配的 RTTI 中 **没有 `SIMPLE_VARS` 类**。`simple_vars` 目前依旧由既有 `0x1406E40F0` 静态读取器描述，不存在可供反编译的同名 RTTI/vtable。
- 新增反编译了 27 个函数，详情在 `idalib_manifest.json` 和 `hexrays/`。包括 `load_database 0x1401DBC80`、其 caller `0x1401DB990`，summary loader callers `0x140711870`、`0x14071F820`、`0x140083280`，summary reader 及相关字段读取器，以及 simple_vars/table_extra readers。
- `0x1401DBC80` 的静态直接调用图经 atlas 遍历 627 个函数节点，没有直接到达 `0x140C82870` 的路径；该图不包含所有间接调用，故不能据此断言两者无运行关系。直接的 summary 路径可证据化为 `0x140711870 → 0x140C82870`（callsite `0x140711C84`）。`0x1401DBC80` 是通用 database-load 路径，不是 `DATABASE_SUMMARY` 的虚函数入口。

**精确语义界限：** `summary.dat` 的实际 L3 parser 和 32 个旧 probe body 的存储区间可以对应；但 `DATABASE_SUMMARY` 没有“32 个虚函数/32 个 body reader”。本次扩展静态调用链并反编译 loader 与嵌套 readers；业务字段仍以既有 schema 中明确标记的 `held` 为准，不把 RTTI 名称臆断成字段名。

## 2. 30,598 B 逐项调和（L1 数据核算）

比较源文件：

- `scratch/w2_05_summary_equiv/out/summary_l3_schema.json`
- `scratch/w8_deep_overnight/o2_held_columns_ida_closure/out/fm27_o2_held_closure.json` 的 `summary`

逐 body 比较 32 项，**32/32 offset、长度、typed bytes、opaque bytes 完全相等**。两者 body 合计：5,684,211 B，其中 typed 479,234 B、opaque 5,204,977 B。故 O2 的 **5,204,977 B 是 body-only opaque**。

W2 的 whole-file coverage 为 5,717,172 B，其中 typed 481,597 B、opaque 5,235,575 B。额外范围为：

```
header                         36 B
32 个 body terminator × 5 B   160 B
tail                         32,765 B
合计                         32,961 B = 5,717,172 - 5,684,211
```

typed 差额：`481,597 - 479,234 = 2,363 B`，恰等于 W2 tail facts 的 2,363 typed bytes。

opaque 差额：`5,235,575 - 5,204,977 = 30,598 B`，精确分解为：

```
tail facts opaque            30,386 B
tail 16-byte prefix (facts 未分类) 16 B
header                       36 B
32 个 terminator             160 B
合计                         30,598 B
```

因此 **两个 opaque 数值没有 body 内容冲突**：一个只统计 32 个 bodies，另一个统计整文件并将 body 外未归类 framing/tail 字节纳入 opaque coverage。逐项计算、32-row 比较表见 `summary_body_accounting_reconciliation.json`。

## 3. Frida 与进程边界

`frida_summary_special.py` 使用隔离 `runtime_profile`、Frida attach 到本任务创建的 PID，并先放入 KILL_ON_JOB_CLOSE Job Object；钩住 `CreateFileW` 和 `ReadFile`，目标 ReadFile 时同时采集 ACCURATE/FUZZY backtrace。最终 PID 31760 的 agent hooks-ready 成功，基址 `0x140000000`，但该进程没有目标 archive open/read，故 `frida_readfile_stacks.json` 中目标栈数为 0。

对用户提出的只读 PID 27880 attach 方案进行了进程存在性检查：PID 已不存在，因此脚本 `frida_readonly_snapshot.py` **没有 attach**，记录见 `frida_readonly_snapshot.json`。之后看到 PID 33188 为另一个 editor.exe，未 attach/发信号/停止。也未通过重命名 mutex 或拦截 ExitProcess 绕过单实例逻辑。之前所有本任务创建的 editor PID 均由本任务清理；用户进程未触碰。

## 4. 未闭合语义

字段业务含义不因本轮 RTTI 查询或函数反编译自动闭合。summary schema 中既有 `held` 项仍 held；特殊成员中 server `simple_vars`、`table_extra_3`、`table_extra_9` 的复杂尾部仍未字节级复现。动态调用栈未捕获，所以没有新增 L4 reader VA；静态已知 summary reader VA `0x140C82870` 不应标注为动态命中。

## 产物

- 汇总 JSON：`summary_and_special_semantics.json`
- RTTI/vtable/call graph：`atlas_summary_audit.json`
- 逐项会计调和：`summary_body_accounting_reconciliation.json`
- 私有 IDB/27 个 Hex-Rays 目标：`fm27_editor_work.i64`、`idalib_manifest.json`、`hexrays/*.c`
- 动态捕获状态 / attach 检查：`frida_readfile_stacks.json`、`frida_readonly_snapshot.json`
- 独立脚本：`frida_summary_special.py`、`frida_readonly_snapshot.py`、`decompile_targets.py`、`atlas_summary_audit.py`
