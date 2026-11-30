# W3-08 — `server/table_extra_3`（43,356,551 B，100,432 行）L3 精确闭合与 `Cyfn` 成立年验证

> **目标**：接力 `W3-05`（已闭合 `client/table_extra_3`、`client/table_extra_9`、`server/table_extra_24`、`client/simple_vars`）与并行的 `W3-07`（正在闭合 `server/simple_vars` 与 `server/table_extra_9`），单独攻克 FM27 30 个特殊成员中**最后一个**未闭合的大块头——`server/table_extra_3`（43,356,551 B，100,432 行，`editor.exe 0x1408CCDC0`），实现逐字段 `diff == 0` 解码、SHA-256 位级一致重编码，并提取验证知名俱乐部成立年 `Cyfn`！

## 0. 严格纪律与隔离边界

1. **禁止修改任何外部只读目录**（`<game root>/...`、`<fm27 worktree>/fm27main`、`<fm24 worktree>`）。
2. **禁止启动 `editor.exe` / `fm.exe`**（纯静态 IDA + 离线数据验证，L4=0）。
3. **禁止修改其他任务的文件**（不得修改 `scripts/w3_05_extra_l3.py`、`scripts/w3_07_*.py` 或 `scratch/w3_05_extra_l3/`；可只读读取 `scratch/w3_05_extra_l3/ida/` 中已反编译的 83 份 `.c` 文件！）。
4. **IDA 数据库隔离**：如需调用 `idalib` 补反编译新函数，必须从 `<fm27 worktree>/fm27main\ida\fm27_editor.i64` 复制到任务私有目录 `scratch/w3_08_server_extra3/fm27_editor_work.i64`。
5. **诚实原则**：严禁任何猜测或跳过字节。每一条分支都必须有精确 `editor.exe` VA 依据；若确有极个别多态 tag 无法在预算内穷尽，必须诚实标注 `held`、打印精确行号 + 偏移 + tag 值 + 读取器 VA，但本任务只聚焦 `server/table_extra_3` 这一个成员，全力追求 100,432/100,432 行真闭合！

---

## 1. 已有断点（来自 `W3-05` 报告与 `scratch/w3_05_extra_l3/ida/`）

- 成员：`server_db.dat` 内 `table_extra_3`，解压大小 **`43,356,551` 字节**，SHA-256 **`221e7895834e439cc3031c06950a46af27dc909943382c60325681b6abc77a44`**，共 **100,432 行**（与 `server/table_3` CLUB 100,432 行 1:1 对应）。
- `client/table_extra_3`（17,205,714 B，100,432 行）已由 `W3-05` 完全闭合：
  - `ordinal u32` + `CLUB_PREFIX(u16 + u32 @ CLUB+216/204)` + `scalar u16` + `second_str` + `kit_count u8` + `kit_count * KIT` + `flags 8B`。
- `server/table_extra_3` 在每行 client 部分之后紧跟 server 扩展：
  - 入口读取器：`editor.exe 0x1408CCDC0`（`scratch/w3_05_extra_l3/ida/1408ccdc0.c` 已存在！请先读取它和其调用的所有子函数）。
  - 已知线索：大多数行的扩展以重复 `6c 07 01 00`（`u16=1900, u16=1`）开头；少数豪门俱乐部（如行 16 / 行 17 / 行 19）扩展体量巨大（53 B / 171,247 B / 1,104,242 B），行 16 扩展中可见 `"Job"` 字符串，对应 CLUB 的 server 子对象（含历史/合同/球衣/财务/设施/多态属性等）。
  - `Cyfn`（俱乐部成立年）：`0x1408ED8B0` 转交 `0x1408C3710` 定位到 CLUB 子对象成员 `+216`（同时注意 `CLUB_PREFIX` 已在 client/server 前缀读到 `u16 @ CLUB+216`，需核实它就是成立年还是被 server 扩展覆写/补充！）。

---

## 2. 逆向与实现步骤

1. **完整读透 `0x1408CCDC0` 及其 server 分支调用链**：
   - 先列出并阅读 `scratch/w3_05_extra_l3/ida/` 下已有的相关 `.c` 文件；
   - 对缺失的子函数（尤其是大行 16 / 17 / 19 触发的子读取器与多态分支），用私有 IDB 副本批量反编译到 `scratch/w3_08_server_extra3/ida/`；
   - 善用“数据驱动 + C 代码对照”策略：先跑通前 16 行（小行），再逐一攻克第 16、17、19 等超大行触发的子对象分支，直到覆盖全量 100,432 行的全部实际出现分支！
2. **实现纯 Python 解码器与无损重编码器**：
   - 写 `scripts/w3_08_server_extra3.py`，提供干净 API：
     - `decode_server_table_extra_3(raw: bytes) -> dict`
     - `encode_server_table_extra_3(obj: dict) -> bytes`
     - `extract_club_founded_years(...) -> list[dict]`
   - 注意性能：100,432 行 / 43.35 MB 用 `memoryview` + `struct.unpack_from` + `bytearray`，力争全量解码 + 重编码在 **15 秒以内**完成！
3. **逐字段验证 + 知名俱乐部 `Cyfn` 成立年核对**：
   - 全量 100,432 行 `diff == 0`，重编码 `SHA-256 == 221e7895834e439cc3031c06950a46af27dc909943382c60325681b6abc77a44`。
   - 对照 `server/3`（CLUB）UID 与中英名称，抽样核对至少 10 家知名俱乐部成立年（如 Arsenal 1886、Manchester United 1878、Liverpool 1892、Chelsea 1905、Barcelona 1899、Real Madrid 1902、Bayern Munich 1900、Juventus 1897、AC Milan 1899、Inter 1908），写入 `scratch/w3_08_server_extra3/out/club_founded_years_sample.json`！
   - Stage 2 内存级变长修改回写自检：修改某俱乐部的成立年或扩展内字符串 → 重编码 → 独立回读验证仅该字段改变且 `diff == 0`。

---

## 3. 交付物与 CLI 规范

1. **主脚本**：`scripts/w3_08_server_extra3.py`
   - 支持 `--help`、`--build`、`--selftest`（全部路径经 `fm27_config` 派生，严禁硬编码绝对路径）。
   - 退出码 `0` 仅当 100,432/100,432 行 `diff == 0` 且 SHA-256 精确一致且 Stage 2 回写验证通过；若有任何 held 分支，诚实返回非 0 并在 `DONE.md` 标 `status=partial_honest`。
2. **输出产物目录**：`scratch/w3_08_server_extra3/out/`
   - `closure_summary.json`（含原始/重编码 SHA-256、`diff`、总行数、耗时、各子分支命中统计、超大行 Top 10 解构、Stage 2 验证结果）
   - `club_founded_years_sample.json`（知名俱乐部 `Cyfn` 成立年实测核对样本）
   - `REPORT.md`（中文完整逆向报告，附全部函数 VA、C 字节文法、超大行结构剖析、成立年对照表）
   - `DONE.md`（机器可读总结：`DONE type=w3_08_server_extra3`、`status=complete` 或 `partial_honest`、关键指标）
3. **验证命令**：
   ```powershell
   py -V:3.12 -B scripts/w3_08_server_extra3.py --build
   py -V:3.12 -B scripts/w3_08_server_extra3.py --selftest
   ```
