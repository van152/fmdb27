# b65 PROGRESS — 静态定位 DAT 行序列化器

工作树：`<work-root>\fm24_worktree\b65`（只写本树）
任务：在 `editor.exe` 中定位一行 DAT 记录的读/写序列化函数，反推字段字节偏移。

## 时间线（真实 shell 时间戳）

| 时间 (UTC) | 事件 |
|---|---|
| 2026-11-17T13:23:40Z | 开工。读协调基线（INDEX/ALL_TABLE/CLIENT_ROW/STRIDE/FAMILY/FINAL）。 |

## 已完成

- 建立目录 `scratch/b65/`、`reports/b65_serializer/`
- 确认环境：py 3.12.10、D: 剩余 315G、editor.exe 74,807,296 B 在位、共享 IDB 524,608,012 B 在位

## 当前子任务

S1：复用既有 PE 工具，明确 `.rdata` 即代码段假设，做 IAT xref（CreateFileW/WriteFile/MoveFileExW）到代码的调用点枚举。

## 下一步

见下方"计划"。

## 计划

1. S1 PE 基线：段表、IAT 调用点枚举（`--selftest` 可跑）
2. S2 追 `not on record boundary` 字符串 xref
3. S3 追 stride 常量上下文（imul/lea）
4. S4 IDA 反编译候选，导出反汇编 + 候选字段偏移表
5. S5 t21 client 38B 交叉验证（Scti@3, Slat@17 float, Slon@21 float, rdui@25, duni@29）

## 真实阻塞

（暂无）
