# W12-W2 状态

已完成真实 L3 增量：在隔离 IDA 副本上用 idalib/Hex-Rays 反编译 6 个目标函数；从 `editor.exe 0x140adcea0` 的属性分派/直接写入路径中提取并核对 18 个 NTC 属性码→对象偏移→官方字段名/类型映射。另在 `0x140a6c150` 中确认 table_extra_9 的多态元素构造/虚调用路径，但未闭合子类字段布局。产物见 `out/ida/`、`ntc_direct_handler_cases.json` 与主 JSON。

对已授权的 editor PID 27880 完成只读 Frida 扫描，捕获 32 个 NTC 与 32 个 NATION vtable 匹配对象快照并卸载脚本/detach；离线统计 51 个 NTC 内存偏移并与 18 个 L3 handler 映射交叉核对。另通过 IDA xref 扩展反编译 14 个 caller，并查询 game_plugin RTTI/vtable atlas。L4 快照未完成目标国家的 wire 字段闭合；进程后续退出时未重启或终止。受限子进程注入失败记录保留。NTC/NATION 仍有 261 个 held 字段，`table_extra_9` 未完成逐字段闭合；详见 `REPORT.md`。
