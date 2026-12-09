# DONE — 新增 L3 静态关联；总体目标未闭合

- 反编译并分析枚举映射构造/注册函数；对 `mdbj`、`mdjz`、`mj+c` 得到 `0..90` 的部分值域，但本地化标签未还原，其余七枚举未闭合。
- 对 38 个未具名 4CC 提取 176 条 class/property-handler 记录；对 73 张表 1,238 个未解析字段实例关联出 854 条精确 handler 证据，另有 384 条缺少精确 join。
- PID 27880 不存在且无其他 editor.exe，未 attach 任何进程；无 L4 数据。

字段业务语义、38 个 4CC 的完整英中命名及 10 个枚举的完整键值表尚未完成。详情见 `REPORT.md`、`other73_and_enums_full_semantics.json` 和 `field_handler_deep_join.json`。
