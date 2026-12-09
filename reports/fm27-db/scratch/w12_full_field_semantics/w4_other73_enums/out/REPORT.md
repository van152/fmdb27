# W4 其余表与运行时枚举语义

## 状态：部分 L3 进展；完整语义与 L4 仍未闭合

本轮继续使用专属 IDA 副本做了针对性 Hex-Rays 反编译，并把全量 L3 class/4CC handler 索引与 73 张表中的未解析 wire 字段逐项关联。动态读取 PID 27880 未进行：该 PID 当前不存在，系统进程枚举也没有发现任何 `editor.exe`，因此没有附加其他进程。

## 新增静态结果

- `0x1405F6E00` 的反编译确认其按整数代码在 16-byte 条目表中查找/替换映射，不存在时走 `sub_140003440` 的添加路径。
- `0x1401BDBC0` 调用 `sub_1401C1A50` 注册 `mdbj`、`mdjz`、`mj+c`。该函数按索引 0..90 构造条目，并调用 `0x1410C6430`、`0x140892F60` 生成本地化标签。故已得到这三个码的 L3 部分整数域 `0..90`，但标签依赖运行时语言资源，英中显示名尚未还原；其余七枚举值域亦未闭合。
- `field_handler_deep_join.json` 包含 38 个未具名 4CC 的全部 class/property-handler 证据，共 176 条 handler 记录，带 class、精确 VA、访问角色、成员偏移、宽度/类型及委派信息。
- 73 张表的 1,238 个未解析字段实例中，854 项已通过 row-class + 4CC 与 L3 property handler 直接关联；384 项仍没有同类精确 handler join。该关联提供布局/类型证据，不自动等于业务字段名或中文语义。
- 指定重点表中，server/31、35、36、46、50、51、59、64 的字段 handler join 分别为 36/36、36/36、24/24、42/42、60/60、48/48、24/24、48/48；server/29、32、33、45、47、48、60 分别为 60/60、36/36、48/60、48/60、12/24、48/60、24/24。`client/35` 为 36/36。其他被提及的 client ID 在当前 79-table dictionary 中不存在。

## 动态检查结果与边界

之前的隔离启动/Frida 注入尝试失败于 `VirtualAllocEx` 访问被拒，且子进程已清理。本轮确认 PID 27880 不存在、无其他 editor.exe，因此没有尝试 attach，也没有对其他进程操作。不存在可声称的 L4 枚举内存 dump。

## 尚未完成

1. 38 个 4CC 已有逐类 handler、存储偏移与类型证据，但没有为每个 code/每张表全部确定可靠英文/中文业务名称；不能从代码缩写猜名称。
2. 1,238 个字段中仍有 384 个没有精确 class-handler join，854 个有结构证据的也不意味着语义说明已完全闭合。
3. 10 个 runtime enum 中只有 `mdbj`、`mdjz`、`mj+c` 得到 `0..90` 的 L3 部分域；显示标签和另外七枚举的完整键值表未得出。
4. 没有实库 FK/值域验证或运行时读回证据支撑完整业务语义。

## 产物与证据等级

- `other73_and_enums_full_semantics.json`：汇总未知字段、动态状态与当前静态结论。
- `field_handler_deep_join.json`：逐字段 handler 与逐 4CC class 映射细节。
- `fourcc_registry_static.json`、`decompiled/`、`decompile_manifest.json`：前轮标识符注册静态提取与反编译证据。
- 新增结论均为 L3 静态 Hex-Rays/报告结构关联；L4 未取得。所有未证明的业务含义仍标记为 unknown/held。
