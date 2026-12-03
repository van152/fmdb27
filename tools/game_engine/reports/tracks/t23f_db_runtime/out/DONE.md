# T23F DONE

- 目标：2700_fm 数据库在 fm.exe 运行时内存中的真实布局（俱乐部/人员），只读现场分析，未附调试器，未写入。
- 主要结论：俱乐部名字驻留 48 字节字符串表记录，内联 SSO @ 表内 +0x10，步长 48，非指针引用（find_pointers 0 命中）；人员名字驻留 32 字节记录，+0x14 常量 0x82，步长 32；uid 作为 u64 @ 实体记录 +0x20（Arsenal 680 已读出），原始 person_uid 701095 不内联于对象，仅在索引表 @ 0x82D99E4378 slot0 可见。
- 文件层 vs 运行时：uid 从文件 u32 @ +0 变为运行时 u64 @ +0x20；名字从 lang_db ordinal 间接查表变为字符串表内联索引，两者不同。
- 交付：scripts/t23f_db_runtime.py（--selftest）、tracks/t23f_db_runtime/out/db_runtime_layout.json、REPORT.md、本文件。
- 所有偏移/值已在活进程现场读取，并用 runtime/dump_fm 离线快照逐字节复核；未定位处标注 ⚠推测，未编造。
