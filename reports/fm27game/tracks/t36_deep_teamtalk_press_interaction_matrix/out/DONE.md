# T36-05 更新状态：已直接执行 vtable/disasm，行为矩阵仍未闭合

本轮已直接运行 `scripts/t25_re_toolkit.py vtable` 对三个管理器解析 vtable，并定点反汇编 `0x2B58450`、`0x2956500`、`0x2131CC0`、`0x2511CF0`、`0x1254810`、`0x11C7C40`、`0x12A70C0` 及 shout reset 子函数。工具输出保存在本目录。

关键新增发现：单球员 dispatch 检查到 `kind <= 20` 和位图 `0x1001F0`（数值种类 4–8、20）；动作语义仍未确认。`0x4C154D0` 的五个子函数是 cleanup/destruction，不是静态 shout 收益表 consumer；此前报告中的相反描述已在 REPORT.md 更正。日期 gate 已实现，但不等同反应公式。

`verify_result.json`: 本地证据/实现检查全部通过；`all_pass=false`，因为请求的完整训话/手势标签、人格/比分/主客/赛季阈值、精确士气/自信/压力 delta、扔水瓶/批评阈值、press tone 映射与 `.rdata` 收益字段语义仍没有被这条静态调用链证明。未将 `.rdata` 字节按错误类型解释成 float 表，也未声称完成实机行为验证。
