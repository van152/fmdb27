# W6-05 验收清单

- [x] 899 条（含新增 679 条），精确磁盘 4CC、频次和登记/使用点证据。
- [x] 22 个 `details.aom` 样本及已证实的写端 handler / 迁移分支。
- [x] 3 个 fixture 字段追踪；68 块 16,724 条逐字节闭合。
- [x] 未闭合项按 `unknown` / `partial` / 停止 VA 单独保留；L4=0。

```text
py -V:3.12 -B scripts/w6_05_comps_full_codes.py --build
py -V:3.12 -B scripts/w6_05_comps_full_codes.py --selftest
```

验收条件：上述两命令均返回 0。已知边界见同目录 `REPORT.md`。
