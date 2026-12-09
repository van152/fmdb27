# W5 产物完成（部分范围）

已生成 `people_full_semantics.json`、`REPORT.md` 与 `schemas/` 字段底稿整合。包括 basic people schema、people reader 闭合与 L3 schema、属性映射/验证、历史字段布局与闭合、语言档案闭合。

既有验证：basic 701,095 行 diff=0；people 701,095 行 EOF diff=0、5,000 行 oracle 0 mismatch；历史两表 closure diff=0；语言成员 800/800 重编码及两档容器回写一致。

本轮另行完成 task-local IDA 数据库副本上的 Hex-Rays 分析：26 个函数导出至 `hexrays/`，含新增 L3 结论 `PPlS` enum 映射、`PLag` signed-byte accessor 与 69B player-block reader 交叉确认（详见 `w5_l3_findings.json`）。

Frida 对隔离启动的自有 editor.exe attach 失败（0xC0000142），进程已由 Job 清理；既有用户 editor.exe 未触碰，故无 L4 动态实测。

**全变长子段语义尚未全部闭合。** opaque 字段、部分历史标记、非球员 SET 缺项及剩余未知语义均如实保留。详见 `REPORT.md` 与 `l4_probe_capture.json`。