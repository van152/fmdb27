# O5 深度扫描状态

已直接对 DLL 运行静态解码：3×64 跳表、候选完整汇编、runtime-function 全局 caller/RIP-xref 扫描，并新增 O4 SQLite 图谱三跳调用/字符串 refs 审计与训练窗口 4 个字符串锚点函数反汇编。审计未定位每日/每周成长核心或完整成长公式；`0x01407A80` 的训练成长归属仍 held。两个脚本 `--selftest` 均通过。详见 `REPORT.md`。
